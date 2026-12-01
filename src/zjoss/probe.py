# -*- coding: utf-8 -*-
"""Phase 0 接口探测脚本：P0-1 ~ P0-12，产出 reports/probe_report.md 等结果。

用法：python -m src.zjoss.probe
原始响应落盘到 data/raw/probe/。
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "probe"
REPORTS = ROOT / "reports"
RAW.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

UA = "zj-oss-monitor-probe/0.1 (academic research on OSS ecosystems; pace <2qps)"

MS = "https://modelscope.cn"
HF = "https://huggingface.co"
GH = "https://api.github.com"
OD = "https://oss.open-digger.cn"

findings: dict[str, dict] = {}  # probe_id -> result dict
deviations: list[str] = []  # 与 spec 假设不符之处


def save_raw(name: str, data):
    p = RAW / name
    if isinstance(data, (dict, list)):
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        p.write_text(str(data), encoding="utf-8")
    return str(p.relative_to(ROOT))


def pace_sleep(seconds: float):
    time.sleep(seconds)


class ResilientClient:
    """对 ConnectError/SSL 抖动做连接重建重试（HF/GitHub 在本网络环境下有间歇性干扰）。"""

    def __init__(self):
        self.client = httpx.Client(timeout=30, headers={"User-Agent": UA}, follow_redirects=True)

    def get(self, url, **kw):
        last = None
        for i in range(5):
            try:
                return self.client.get(url, **kw)
            except (httpx.ConnectError, httpx.TransportError, httpx.ReadError) as e:
                last = e
                time.sleep(1.5 * (i + 1))
                try:
                    self.client.close()
                except Exception:
                    pass
                self.client = httpx.Client(timeout=30, headers={"User-Agent": UA}, follow_redirects=True)
        raise last

    def close(self):
        try:
            self.client.close()
        except Exception:
            pass


client: ResilientClient = None  # type: ignore


def rec(pid: str, **kw):
    findings.setdefault(pid, {}).update(kw)


# ---------------------------------------------------------------- P0-1 魔搭列表分页
def p0_1_ms_pagination():
    results = {}
    for owner in ["Qwen", "inclusionAI"]:
        total = None
        got = 0
        page = 1
        page_size = 50
        truncated = False
        sample = []
        while True:
            if page * page_size > 3000:  # 已知上限 page_number*page_size<=3000
                truncated = True
                break
            r = client.get(f"{MS}/openapi/v1/models",
                           params={"owner": owner, "page_number": page, "page_size": page_size})
            if r.status_code != 200:
                results[owner] = {"error": r.status_code, "body": r.text[:300]}
                break
            d = r.json()["data"]
            models = d.get("models", [])
            total = d.get("total_count", total)
            got += len(models)
            if page == 1:
                sample = [m["id"] for m in models[:5]]
            if len(models) < page_size:
                break
            page += 1
            pace_sleep(0.6)
        results[owner] = {"total_count": total, "fetched": got,
                          "equal": (total == got) if total is not None else None,
                          "truncated": truncated, "sample": sample,
                          "pages": page}
        pace_sleep(0.6)
    rec("P0-1", ms_list=results, ms_list_endpoint="GET /openapi/v1/models?owner=&page_number=&page_size=50")
    save_raw("p0_1_ms_list.json", results)
    for owner, r_ in results.items():
        if r_.get("equal") is False:
            deviations.append(f"P0-1 魔搭 {owner}: total_count={r_['total_count']} 与实际翻页 {r_['fetched']} 不一致")


# ---------------------------------------------------------------- P0-2 魔搭详情字段
def p0_2_ms_detail():
    ids = ["Qwen/Qwen2.5-7B-Instruct", "deepseek-ai/DeepSeek-R1",
           "inclusionAI/Ling-3.2-air", "Qwen/Qwen-Image-2.1-Turbo",
           "AI-ModelScope/SpatialLM"]
    out = {}
    for mid in ids:
        r = client.get(f"{MS}/api/v1/models/{mid}")
        if r.status_code == 200:
            d = r.json()
            data = d.get("Data") or {}
            out[mid] = {"status": 200, "top_keys": sorted(d.keys()),
                        "data_keys": sorted(data.keys())}
        else:
            out[mid] = {"status": r.status_code}
        pace_sleep(0.5)
    rec("P0-2", ms_detail=out, endpoint="GET /api/v1/models/{owner}/{name}")
    save_raw("ms_fields.json", out)


# ---------------------------------------------------------------- P0-3 魔挂数据集
def p0_3_ms_datasets():
    res = {}
    for url, label in [
        (f"{MS}/openapi/v1/datasets", "openapi datasets"),
        (f"{MS}/api/v1/datasets", "api datasets"),
    ]:
        try:
            r = client.get(url, params={"owner": "Qwen", "page_number": 1, "page_size": 10})
            res[label] = {"status": r.status_code, "body": r.text[:500]}
            if r.status_code == 200:
                break
        except Exception as e:
            res[label] = {"error": str(e)}
        pace_sleep(0.5)
    rec("P0-3", ms_datasets=res)
    save_raw("p0_3_ms_datasets.json", res)


# ---------------------------------------------------------------- P0-4 魔搭限流
def p0_4_ms_ratelimit():
    # 逐步提高频率：从 0.1s 间隔连续请求详情接口，记录首个 429/403
    interval = 0.5
    hit = None
    codes = []
    for i in range(40):
        r = client.get(f"{MS}/api/v1/models/Qwen/Qwen2.5-7B-Instruct")
        codes.append(r.status_code)
        if r.status_code in (429, 403):
            hit = {"interval_s": interval, "at_request": i, "status": r.status_code,
                   "body": r.text[:200]}
            break
        interval = max(0.05, interval - 0.012)  # 从 0.5s 递减到 ~0.05s
        pace_sleep(interval)
    rec("P0-4", ms_ratelimit=hit or {"interval_s": interval, "note": "未触发限流，最低测试间隔 %.3fs" % interval},
        codes_tail=codes[-10:])
    save_raw("p0_4_ms_ratelimit.json", {"hit": hit, "codes": codes})
    if hit:
        deviations.append(f"P0-4 魔搭在间隔 {hit['interval_s']}s 时返回 {hit['status']}，采集限速需高于此值")


# ---------------------------------------------------------------- HF 基础探测（P0-5/6/7/12/10）
def hf_list_all(params: dict, max_pages: int = 40):
    items = []
    url = f"{HF}/api/models"
    page = 0
    while url and page < max_pages:
        r = client.get(url, params=params if page == 0 else None)
        if r.status_code != 200:
            return items, r.status_code
        batch = r.json()
        items.extend(batch)
        link = r.headers.get("Link", "")
        m = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = m.group(1) if m else None
        page += 1
        pace_sleep(0.3)
    return items, 200


def p0_5_hf_author_list():
    res = {}
    for author in ["Qwen", "deepseek-ai", "inclusionAI"]:
        items, status = hf_list_all({"author": author, "full": "true", "limit": "1000"})
        res[author] = {"status": status, "count": len(items)}
        pace_sleep(0.5)
    rec("P0-5", hf_author_list=res, method="GET /api/models?author=&full=true&limit=1000，Link 头翻页")
    save_raw("p0_5_hf_author.json", res)


def p0_6_hf_derivatives():
    res = {}
    base = "Qwen/Qwen2.5-7B-Instruct"
    for f in ["base_model:finetune:" + base, "base_model:quantized:" + base,
              "base_model:adapter:" + base, "base_model:merge:" + base]:
        items, status = hf_list_all({"filter": f, "limit": "1000"})
        res[f] = {"status": status, "count": len(items)}
        pace_sleep(0.4)
    rec("P0-6", hf_derivative_filters=res)
    save_raw("p0_6_hf_derivatives.json", res)


def p0_7_hf_downloads_window():
    r = client.get(f"{HF}/api/models/Qwen/Qwen2.5-7B-Instruct",
                   params={"expand": ["downloads", "downloadsAllTime", "likes", "likesAllTime",
                                      "lastModified", "createdAt", "tags", "pipeline_tag",
                                      "safetensors", "cardData", "license"]})
    d = r.json() if r.status_code == 200 else {}
    rec("P0-7", hf_downloads_fields={k: d.get(k) for k in
        ["downloads", "downloadsAllTime", "likes", "likesAllTime", "createdAt", "lastModified"]},
        conclusion="downloads=近30天，downloadsAllTime=累计" if "downloadsAllTime" in d else "需进一步确认",
        status=r.status_code)
    save_raw("p0_7_hf_downloads.json", d)


def p0_12_hf_structured_eval():
    authors = ["Qwen", "deepseek-ai", "inclusionAI", "manycore-research", "westlake-repl"]
    checked = 0
    have = []
    keys_seen = set()
    for author in authors:
        r = client.get(f"{HF}/api/models", params={"author": author, "sort": "downloads",
                                                   "direction": -1, "limit": 5,
                                                   "full": "true", "config": "true"})
        if r.status_code != 200:
            continue
        for m in r.json():
            checked += 1
            cd = (m.get("cardData") or {})
            ks = set(cd.keys()) if isinstance(cd, dict) else set()
            keys_seen |= {k for k in ks if "eval" in k.lower() or "index" in k.lower() or "result" in k.lower()}
            if "model-index" in ks or "eval_results" in ks or "evals" in ks:
                have.append(m.get("modelId"))
        pace_sleep(0.4)
    rec("P0-12", hf_structured_eval={"checked": checked, "with_structured": len(have),
                                     "models": have[:10], "relevant_keys": sorted(keys_seen)},
        conclusion="可得比例=%.0f%%" % (100 * len(have) / max(checked, 1)))
    save_raw("p0_12_hf_eval.json", findings.get("P0-12"))


# ---------------------------------------------------------------- P0-8 GitHub 限额
def p0_8_github_ratelimit():
    r = client.get(f"{GH}/rate_limit")
    if r.status_code == 200:
        core = r.json()["resources"]["core"]
        rec("P0-8", github={"limit": core["limit"], "remaining": core["remaining"],
                            "reset_epoch": core["reset"],
                            "note": "匿名额度 %d/小时；带 Token 需人工提供（12 节未列，但 Secrets 属人工配置）" % core["limit"]})
    else:
        rec("P0-8", github={"status": r.status_code})
    save_raw("p0_8_gh_ratelimit.json", r.json() if r.status_code == 200 else {"status": r.status_code})


# ---------------------------------------------------------------- P0-9 OpenDigger
def p0_9_opendigger():
    repos = ["QwenLM/Qwen2.5", "QwenLM/Qwen3", "deepseek-ai/DeepSeek-R1", "deepseek-ai/DeepSeek-V3",
             "inclusionAI/Ling", "inclusionAI/AReaL", "manycore-research/SpatialLM",
             "unitreerobotics/unitree_rl_lab", "westlake-repl/SaProt", "zjunlp/OceanGPT"]
    files = ["openrank.json", "activity.json", "participants.json", "contributors.json",
             "activity_contributors.json", "developer_openrank.json"]
    hits = {}
    for repo in repos[:3]:
        for f in files:
            r = client.get(f"{OD}/github/{repo}/{f}")
            key = f
            hits.setdefault(key, {"ok": 0, "not_found": 0})
            if r.status_code == 200:
                hits[key]["ok"] += 1
                if f == "openrank.json" and repo == "QwenLM/Qwen2.5":
                    save_raw("p0_9_openrank_sample.json", r.json())
            else:
                hits[key]["not_found"] += 1
            pace_sleep(0.3)
    # 再对 10 个种子仓库取 openrank 命中率
    hit_rate = {}
    for repo in repos:
        r = client.get(f"{OD}/github/{repo}/openrank.json")
        hit_rate[repo] = r.status_code
        pace_sleep(0.3)
    rec("P0-9", opendigger_files=hits, openrank_hit_rate=hit_rate,
        base_pattern=f"{OD}/github/{{owner}}/{{repo}}/{{metric}}.json")
    save_raw("p0_9_opendigger.json", {"files": hits, "hit_rate": hit_rate})


# ---------------------------------------------------------------- P0-10 网络稳定性
def p0_10_stability():
    stats = {}
    for name, url in [("huggingface", f"{HF}/api/models?limit=1"),
                      ("github", f"{GH}/rate_limit")]:
        ok = 0
        errs = []
        t0 = time.time()
        for i in range(100):
            try:
                r = client.get(url)
                if r.status_code == 200:
                    ok += 1
                else:
                    errs.append(r.status_code)
            except Exception as e:
                errs.append(type(e).__name__)
            pace_sleep(0.25)
        stats[name] = {"success": ok, "fail": len(errs), "rate": ok / 100.0,
                       "elapsed_s": round(time.time() - t0, 1), "error_sample": errs[:5]}
    rec("P0-10", stability=stats, conclusion="成功率>=95%" if all(s["rate"] >= 0.95 for s in stats.values()) else "需代理配置")
    save_raw("p0_10_stability.json", stats)


# ---------------------------------------------------------------- P0-11 账号归属证据
def p0_11_account_evidence():
    seeds_path = ROOT / "config" / "zj_ai_entity_seeds.csv"
    rows = list(csv.DictReader(open(seeds_path, encoding="utf-8-sig")))
    evidence = []
    for row in rows:
        entity = row["主体名称"]
        for col, platform in [("ModelScope_ID", "modelscope"), ("HuggingFace_ID", "huggingface"), ("GitHub_ID", "github")]:
            raw = (row[col] or "").strip()
            if not raw:
                continue
            for acct in [a.strip() for a in raw.split(";") if a.strip()]:
                ev = {"entity_name": entity, "platform": platform, "account_id": acct,
                      "evidence_type": "", "evidence_url": "", "note": ""}
                try:
                    if platform == "github":
                        r = client.get(f"{GH}/users/{acct}")
                        if r.status_code == 200:
                            d = r.json()
                            ev["note"] = f"type={d.get('type')}; blog={d.get('blog')}; desc={(d.get('bio') or '')[:80]}"
                            if d.get("blog"):
                                ev["evidence_type"] = "official_link"
                                ev["evidence_url"] = d["blog"]
                    elif platform == "huggingface":
                        r = client.get(f"{HF}/{acct}", headers={"User-Agent": UA})
                        if r.status_code == 200:
                            links = sorted(set(re.findall(r'href="(https?://[^"]+)"', r.text)))
                            ext = [u for u in links if "huggingface.co" not in u and not any(
                                k in u for k in ("google", "twitter", "x.com", "discord", "github.com/huggingface",
                                                 "cohort", "font", "w3.org", "youtube"))][:8]
                            ev["note"] = "外链: " + "; ".join(ext[:5])
                    elif platform == "modelscope":
                        r = client.get(f"{MS}/organization/{acct}", headers={"User-Agent": UA})
                        if r.status_code == 200:
                            links = sorted(set(re.findall(r'href="(https?://[^"]+)"', r.text)))
                            ext = [u for u in links if "modelscope.cn" not in u][:8]
                            ev["note"] = "页面可达; 外链: " + "; ".join(ext[:5])
                        else:
                            # 组织页可能是 SPA，详情走 api
                            r2 = client.get(f"{MS}/api/v1/models/{acct}/Qwen2.5-0.5B-Instruct")
                            ev["note"] = f"org page status={r.status_code}"
                except Exception as e:
                    ev["note"] = f"error: {e}"
                evidence.append(ev)
                pace_sleep(0.4)
    out = REPORTS / "account_evidence.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["entity_name", "platform", "account_id",
                                          "evidence_type", "evidence_url", "note"])
        w.writeheader()
        w.writerows(evidence)
    rec("P0-11", account_evidence={"total_accounts": len(evidence),
                                   "with_official_link": sum(1 for e in evidence if e["evidence_type"]),
                                   "file": "reports/account_evidence.csv"},
        note="Agent 只填证据，verified 状态由人工确认")


# ---------------------------------------------------------------- P0-13 附加：GitHub org repos 可达性
def p0_extra_github_orgs():
    orgs = ["QwenLM", "deepseek-ai", "inclusionAI", "manycore-research", "unitreerobotics", "westlake-repl"]
    res = {}
    for org in orgs:
        r = client.get(f"{GH}/orgs/{org}/repos", params={"per_page": 100, "page": 1})
        if r.status_code == 200:
            repos = r.json()
            res[org] = {"n_repos_page1": len(repos), "sample": [x["full_name"] for x in repos[:3]]}
        else:
            res[org] = {"status": r.status_code}
        pace_sleep(0.4)
    rec("P0-13", github_orgs=res)
    save_raw("p0_13_gh_orgs.json", res)


def main():
    global client
    client = ResilientClient()
    steps = [
        ("P0-1", p0_1_ms_pagination),
        ("P0-2", p0_2_ms_detail),
        ("P0-3", p0_3_ms_datasets),
        ("P0-4", p0_4_ms_ratelimit),
        ("P0-5", p0_5_hf_author_list),
        ("P0-6", p0_6_hf_derivatives),
        ("P0-7", p0_7_hf_downloads_window),
        ("P0-12", p0_12_hf_structured_eval),
        ("P0-8", p0_8_github_ratelimit),
        ("P0-9", p0_9_opendigger),
        ("P0-13", p0_extra_github_orgs),
        ("P0-11", p0_11_account_evidence),
        ("P0-10", p0_10_stability),
    ]
    for pid, fn in steps:
        t0 = time.time()
        try:
            fn()
            status = "ok"
        except Exception as e:
            status = f"error: {type(e).__name__}: {e}"
        print(f"[{datetime.now():%H:%M:%S}] {pid} {status} ({time.time()-t0:.1f}s)", flush=True)
    client.close()

    write_report()


def write_report():
    lines = ["# Phase 0 探测报告", "",
             f"生成时间：{datetime.now(timezone.utc).astimezone().isoformat()}", ""]
    for pid in sorted(findings):
        lines.append(f"## {pid}")
        lines.append("```json")
        lines.append(json.dumps(findings[pid], ensure_ascii=False, indent=1, default=str))
        lines.append("```")
        lines.append("")
    if deviations:
        lines.append("## 与 spec 假设的偏差（登记到 11.2）")
        for d in deviations:
            lines.append(f"- {d}")
    (REPORTS / "probe_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("report ->", REPORTS / "probe_report.md")


if __name__ == "__main__":
    sys.exit(main())
