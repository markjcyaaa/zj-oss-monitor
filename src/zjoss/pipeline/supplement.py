# -*- coding: utf-8 -*-
"""把 2026-11-30 补充采集成果并入主库。

原则：取不到的值保持 NULL；不在任何地方跨平台相加下载量/点赞；
补充数据统一记录 collected_at=2026-11-30 与 source（是否经 hf-mirror）。
"""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

import duckdb

from ..collectors.store import ROOT

SUPP = ROOT / "data" / "supplement_2026-11-25"
REPORTS = ROOT / "reports"
COLLECTED_AT = "2026-11-30"

CITY_NAMES = ["杭州", "宁波", "温州", "嘉兴", "湖州", "绍兴", "金华", "衢州", "舟山", "台州", "丽水"]
REVIEW_SECTORS = {"医疗", "工业/制造", "金融", "法律", "教育", "代码"}


def _read_csv(name: str) -> list[dict]:
    p = SUPP / name
    if not p.exists():
        return []
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))


def _read_jsonl(name: str) -> list[dict]:
    p = SUPP / name
    if not p.exists():
        return []
    rows = []
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _write_csv(path: Path, headers: list[str], rows: list[list]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


# ------------------------------------------------ 榜单
def import_benchmarks(con: duckdb.DuckDBPyConnection, snap: str):
    con.execute("DELETE FROM fact_benchmark WHERE snapshot_id=?", [snap])
    rows = _read_csv("benchmarks_zj.csv")
    if not rows:
        print("  [supp] 无榜单数据，跳过")
        return
    unique = {}
    for r in rows:
        unique.setdefault((r["entity_id"], r["canonical_id"]), r)
    matched, unmatched = {}, []
    for (eid, cid), r in unique.items():
        hit = con.execute("""
            SELECT 1 FROM fact_asset a
            JOIN dim_account d ON d.entity_id=a.entity_id AND d.platform=a.platform
              AND lower(d.account_id)=lower(split_part(a.asset_id,'/',1))
            WHERE a.snapshot_id=? AND a.entity_id=? AND a.asset_type='model'
              AND a.canonical_id=? AND d.status='verified' LIMIT 1
        """, [snap, eid, cid]).fetchone()
        if hit:
            matched[(eid, cid)] = r["model_name"]
        else:
            unmatched.append([eid, cid, r.get("model_name", ""), r.get("model_key", ""),
                              r.get("open_source", ""), "同主体已核验账号下找不到对应仓库"])
    out = []
    for r in rows:
        key = (r["entity_id"], r["canonical_id"])
        if key not in matched:
            continue
        out.append([
            snap, r["entity_id"], r.get("model_key"), r.get("model_name"), r.get("canonical_id"),
            r.get("leaderboard"), int(r["metric_no"]), r.get("submetric"),
            float(r["score"]) if r.get("score") else None, r.get("scale"),
            (r.get("is_primary") or "").lower() in ("true", "1", "yes"),
            r.get("eval_date"), r.get("source_url"), r.get("open_source"),
            "matched", f"collected_at={COLLECTED_AT}; 单一来源 OpenCompass",
        ])
    if out:
        con.executemany("INSERT INTO fact_benchmark VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", out)
    _write_csv(REPORTS / f"benchmark_unmatched_{snap}.csv",
               ["entity_id", "canonical_id", "model_name", "model_key", "open_source", "reason"],
               unmatched)
    print(f"  [supp] 榜单：匹配 {len(matched)} 个模型 / {len(out)} 条记录，未匹配 {len(unmatched)} 个模型")


# ------------------------------------------------ 衍生模型
def import_derivatives(con: duckdb.DuckDBPyConnection, snap: str):
    con.execute("DELETE FROM fact_derivative WHERE snapshot_id=?", [snap])
    rows = _read_jsonl("derivatives_sample.jsonl")
    if not rows:
        print("  [supp] 无衍生模型样本，跳过")
        return
    bases = {}
    p = ROOT / "config" / "derivative_bases.csv"
    if p.exists():
        bases = {b["base_model"]: b for b in csv.DictReader(open(p, encoding="utf-8-sig"))}
    excluded = {k for k, v in bases.items() if (v.get("is_quantized_base") or "").lower() == "true"}

    out, kept = [], 0
    for r in rows:
        base = r.get("base_model")
        if base in excluded:
            continue
        cfg = bases.get(base, {})
        eid = cfg.get("entity_id") or _entity_of_base(con, snap, base)
        cid = cfg.get("base_canonical_id") or r.get("base_canonical_id")
        base_hit = con.execute("""
            SELECT 1 FROM fact_asset WHERE snapshot_id=? AND asset_type='model'
              AND (asset_id=? OR canonical_id=?) LIMIT 1""", [snap, base, cid]).fetchone()
        note = None if base_hit else "基座未在主库 fact_asset 中找到"
        out.append([
            snap, eid, base, cid, r.get("derivative_id"), r.get("author"), r.get("name"),
            r.get("downloads"), r.get("likes"), r.get("pipeline_tag"),
            ",".join(r.get("tags") or []), r.get("created_at"), r.get("is_external"),
            r.get("derivative_type"), r.get("sector"), r.get("source_url"),
            r.get("sample_capped"), r.get("rank"), note,
        ])
        kept += 1
    if out:
        con.executemany("INSERT INTO fact_derivative VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", out)

    # 行业分布：只在非量化衍生模型中统计，按基座分别给出
    dist = {}
    for r in out:
        if r[13] == "quantized":
            continue
        key = (r[2], r[14])
        dist.setdefault(key, 0)
        dist[key] += 1
    capped = {r[2]: bool(r[16]) for r in out}
    dist_rows = []
    for (base, sector), n in sorted(dist.items()):
        dist_rows.append([base, sector, n, "是" if capped.get(base) else "否"])
    _write_csv(REPORTS / f"derivatives_sector_by_base_{snap}.csv",
               ["base_model", "sector", "count_non_quantized", "hit_200_cap"], dist_rows)

    # 六个重点行业全部记录（含量化版），供人工复核
    review = [r for r in out if (r[14] or "") in REVIEW_SECTORS]
    _write_csv(REPORTS / f"derivatives_review_{snap}.csv",
               ["snapshot_id", "entity_id", "base_model", "base_canonical_id", "derivative_id",
                "author", "name", "downloads", "likes", "pipeline_tag", "tags", "created_at",
                "is_external", "derivative_type", "sector", "source_url", "sample_capped",
                "base_rank", "note"],
               [list(r) for r in review])
    n_quant = sum(1 for r in out if r[13] == "quantized")
    print(f"  [supp] 衍生模型：入库 {kept} 条（量化 {n_quant} 条，{n_quant/kept:.1%}）；"
          f"剔除量化基座 {len(excluded)} 个；重点行业复核 {len(review)} 条")


def _entity_of_base(con, snap: str, base: str) -> str | None:
    r = con.execute("SELECT entity_id FROM fact_asset WHERE snapshot_id=? AND asset_id=? LIMIT 1",
                    [snap, base]).fetchone()
    return r[0] if r else None


# ------------------------------------------------ 魔搭创空间
def import_spaces(con: duckdb.DuckDBPyConnection, snap: str):
    rows = _read_jsonl("ms_studios.jsonl")
    if not rows:
        print("  [supp] 无魔搭创空间数据，跳过")
        return
    con.execute("DELETE FROM fact_asset WHERE snapshot_id=? AND platform='modelscope' AND asset_type='space'",
                [snap])
    ent_by_name = {r[1]: r[0] for r in con.execute("SELECT entity_id, entity_name FROM dim_entity").fetchall()}
    out = []
    unknown = []
    for r in rows:
        eid = r.get("entity_id") or ent_by_name.get(r.get("entity_name") or "")
        if not eid:
            # 补充样本没有 entity_name 时，按账号回查
            got = con.execute("""SELECT entity_id FROM dim_account WHERE platform='modelscope'
                                 AND account_id=? LIMIT 1""", [r.get("account_id")]).fetchone()
            eid = got[0] if got else None
        if not eid:
            unknown.append(r.get("studio_id"))
            continue
        sid = r.get("studio_id")
        name = r.get("repo_name") or (sid.split("/")[-1] if sid else None)
        # 魔搭创空间和模型共用 /owner/name 命名空间，加前缀避免覆盖模型主键
        out.append([
            snap, "modelscope", "space", f"space:{sid}", eid, f"{eid}:space:{str(name).lower()}", None,
            r.get("created_at"), r.get("last_modified"), r.get("license"), _license_class(r.get("license")),
            None, None, r.get("likes"), None, None, None, None, None,
            r.get("sdk_type"), ",".join(r.get("tags") or []), None, None,
            None, None, None, None, None, None, None, None, None, None, None, None,
            None, None, "supplement_2026-11-30", str(SUPP / "ms_studios.jsonl"),
        ])
    if out:
        con.executemany("""INSERT OR REPLACE INTO fact_asset (
            snapshot_id, platform, asset_type, asset_id, entity_id, canonical_id, variant_of,
            created_at, updated_at, license, license_class, downloads, downloads_window,
            likes, forks, pct_downloads, pct_likes, params_b, architectures, pipeline_tag, tags,
            modality, is_llm_type, has_weights, has_safetensors, backends_structured,
            backends_readme, backends_final, chip_hit, tool_calling_hit, code_link_hit,
            has_structured_eval, base_model, is_derivative, derivative_count, readme_len,
            readme_path, quality_flag, raw_path) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          out)
    # 条数核对
    expected = {r["account_id"]: r.get("public_items") for r in _read_csv("domestic_platforms.csv")
                if r.get("platform") == "modelscope_studio" and (r.get("account_id") or "").strip()}
    actual = {}
    for r in rows:
        actual[r.get("account_id")] = actual.get(r.get("account_id"), 0) + 1
    checks = []
    for acct in sorted(expected):
        checks.append([acct, expected.get(acct), actual.get(acct, 0),
                       "一致" if str(expected.get(acct)) == str(actual.get(acct, 0)) else "不一致"])
    _write_csv(REPORTS / f"spaces_count_check_{snap}.csv",
               ["account_id", "api_total", "collected", "result"], checks)
    print(f"  [supp] 魔搭创空间：入库 {len(out)} 条，账号 {len(checks)} 个；"
          f"不一致 {sum(1 for c in checks if c[3] == '不一致')} 个；未映射账号 {len(unknown)} 条")


def _license_class(lic: str | None) -> str:
    if not lic:
        return "undeclared"
    low = lic.lower()
    if any(x in low for x in ("mit", "apache", "bsd", "mpl", "isc")):
        return "permissive"
    return "restricted"


# ------------------------------------------------ Gitee 镜像
def import_mirrors(con: duckdb.DuckDBPyConnection, snap: str):
    con.execute("DELETE FROM fact_mirror WHERE snapshot_id=?", [snap])
    rows = _read_jsonl("gitee_repos.jsonl")
    if not rows:
        print("  [supp] 无 Gitee 仓库数据，跳过")
        return
    ent_by_name = {r[1]: r[0] for r in con.execute("SELECT entity_id, entity_name FROM dim_entity").fetchall()}
    out = []
    for r in rows:
        owner = r.get("owner")
        eid = ent_by_name.get(r.get("entity_name") or "")
        status = "confirmed"
        note = None
        if owner == "alibaba":
            eid = "__pending_alibaba_group"
            status = "pending"
            note = "集团级组织、清单截断于 400；是否归入阿里云主体待确认"
        if not eid:
            status = "unmatched"
        evidence = (r.get("org_evidence") or "") + " " + (r.get("description") or "")
        is_mirror = ("镜像" in evidence) or ("mirror" in evidence.lower())
        out.append([snap, eid, owner, r.get("repo"), is_mirror, r.get("ai_related"),
                    r.get("repo_url"), r.get("stars"), r.get("forks"),
                    r.get("org_role"), status, note])
    if out:
        con.executemany("INSERT INTO fact_mirror VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", out)
    n_pending = sum(1 for r in out if r[10] == "pending")
    print(f"  [supp] Gitee 镜像：入库 {len(out)} 条（待确认归属 {n_pending} 条）；不计入仓库总数")


# ------------------------------------------------ 备案
def import_gov_filings(con: duckdb.DuckDBPyConnection, snap: str):
    con.execute("DELETE FROM fact_gov WHERE snapshot_id=? AND metric_no=14", [snap])
    rows = list(csv.DictReader(open(SUPP / "gov_filings" / "models.csv", encoding="utf-8-sig"))) \
        if (SUPP / "gov_filings" / "models.csv").exists() else []
    if not rows:
        print("  [supp] 无备案数据，跳过")
        return
    index = {}
    p = SUPP / "gov_filings" / "index.csv"
    if p.exists():
        for r in csv.DictReader(open(p, encoding="utf-8-sig")):
            index[(r.get("公告日期"), r.get("标题"))] = r.get("链接")
    # 单位名 → 主体
    unit_to_entity = {}
    for r in _read_csv("gov_filings/gov_filings_by_entity.csv"):
        for u in (r.get("matched_units") or "").split("；"):
            if u.strip():
                unit_to_entity[u.strip()] = r["entity_id"]
    out = []
    for r in rows:
        unit = (r.get("单位") or "").strip()
        eid = unit_to_entity.get(unit)
        status = "matched" if eid else "unmatched"
        if not eid:
            for kw, group in [("淘宝", "alibaba_group_other"), ("钉钉", "alibaba_group_other"),
                              ("菜鸟", "alibaba_group_other")]:
                if kw in unit:
                    eid, status = group, "group_other"
                    break
        city = next((c for c in CITY_NAMES if c in unit), "未识别")
        date = (r.get("公告日期") or "").strip()
        year = int(date[:4]) if len(date) >= 4 and date[:4].isdigit() else None
        url = index.get((date, r.get("公告标题"))) or None
        out.append([
            snap, 14, eid, None, 1.0, "条", "浙江省网信办生成式AI备案/登记公告",
            url, date or None, year, city, r.get("表类型") or r.get("公告类型"),
            unit, r.get("名称"), r.get("编号"), url, status,
        ])
    if out:
        con.executemany("INSERT INTO fact_gov VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", out)
    matched = sum(1 for r in out if r[2] and r[2] != "alibaba_group_other")
    print(f"  [supp] 备案：入库 {len(out)} 条，匹配到主体 {matched} 条，"
          f"阿里集团其他业务线 {sum(1 for r in out if r[2] == 'alibaba_group_other')} 条，"
          f"未匹配 {sum(1 for r in out if r[16] == 'unmatched')} 条")


def run_all(con: duckdb.DuckDBPyConnection, snap: str):
    print("补充数据并入：")
    import_benchmarks(con, snap)
    import_derivatives(con, snap)
    import_spaces(con, snap)
    import_mirrors(con, snap)
    import_gov_filings(con, snap)
