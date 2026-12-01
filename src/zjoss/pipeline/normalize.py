# -*- coding: utf-8 -*-
"""normalize：读原始 JSONL → 写 fact_asset。
只读原始层；NULL 不当 0；created_at 晚于断面参照的资产不计入本断面（spec 1.3）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ..collectors.store import db_path, ROOT
from .config_import import load_scoring

RAW = ROOT / "data" / "raw"

PERMISSIVE = {"mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "bsd", "mpl-2.0", "isc", "0bsd"}
RESTRICTED_HINTS = ("cc-by-nc", "non-commercial", "community", "research", "agpl", "gpl", "other")


def dt_of(v) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        if v <= 0:
            return None
        return datetime.utcfromtimestamp(v)
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return None
    return None


def license_class_of(lic: str | None) -> str:
    if not lic or lic in ("null", "unknown"):
        return "undeclared"
    low = lic.lower()
    if low in PERMISSIVE:
        return "permissive"
    if any(h in low for h in RESTRICTED_HINTS):
        return "restricted"
    return "restricted"


def _term_hit(patterns: list[str], text: str) -> bool:
    """词表匹配。含中文的备选词不能加 \\b（中文与中文相邻时 \\b 不成立）。"""
    for p in patterns:
        if re.search(r"[\u4e00-\u9fff]", p):
            if re.search(p.replace("\\b", ""), text, re.I):
                return True
        else:
            if re.search(p, text, re.I):
                return True
    return False


def strip_variant_suffix(name: str, suffixes: list[str]) -> str | None:
    for suf in suffixes:
        m = re.search(rf"[-_.]{re.escape(suf)}\d*[a-zA-Z0-9]*$", name, re.I)
        if m and m.start() > 0:
            return name[:m.start()]
    return None


def read_jsonl(path: Path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


# ------------------------------------------------ 魔搭
def _ms_detail_row(d: dict) -> dict:
    bs = d.get("BackendSupport")
    b_struct = None
    if isinstance(bs, dict):
        info = bs.get("backend_info") or {}
        b_struct = sum(1 for v in info.values() if v)
    return {
        "downloads": d.get("Downloads") if isinstance(d.get("Downloads"), int) else None,
        "likes": d.get("Stars") if isinstance(d.get("Stars"), int) else None,
        "architectures": ",".join(d.get("Architectures") or []) or None,
        "readme": d.get("ReadMeContent") or None,
        "has_weights": bool(d.get("StorageSize") and d.get("StorageSize") > 0),
        "has_safetensors": "safetensors" in (d.get("Libraries") or []),
        "backends_structured": b_struct,
        "has_structured_eval": bool(d.get("Metrics")),
        "base_model": None, "is_derivative": False, "derivative_count": None,
        "params_b": None, "created_at": None, "updated_at": None,
        "license": None, "pipeline_tag": None, "tags": None,
    }


# ------------------------------------------------ HF
def _hf_detail_row(m: dict, deriv_counts: dict | None) -> dict:
    siblings = m.get("siblings") or []
    files = [s.get("rfilename", "") for s in siblings if isinstance(s, dict)]
    cd = m.get("cardData") if isinstance(m.get("cardData"), dict) else {}
    base = cd.get("base_model")
    if isinstance(base, list):
        base = ",".join(str(x) for x in base)
    total = ((m.get("safetensors") or {}).get("total") or 0)
    lic = m.get("license")
    if isinstance(lic, list):
        lic = ",".join(lic)
    return {
        "downloads": m.get("downloads"),
        "likes": m.get("likes"),
        "license": lic or (cd.get("license") if isinstance(cd.get("license"), str) else None),
        "readme": None,
        "has_weights": bool(files),
        "has_safetensors": any(f.endswith(".safetensors") for f in files),
        "backends_structured": None,
        "has_structured_eval": bool(m.get("model-index") or cd.get("model-index")
                                    or cd.get("eval_results")),
        "base_model": base or None,
        "is_derivative": bool(base),
        "derivative_count": (sum(v or 0 for v in (deriv_counts or {}).values()) or None),
        "params_b": round(total / 1e9, 2) if total else None,
        "created_at": None, "updated_at": None, "pipeline_tag": None, "tags": None,
        "architectures": None,
    }


def normalize_platform(snapshot_id: str, platform: str, scoring: dict, con: duckdb.DuckDBPyConnection):
    ref_ts = datetime.fromisoformat(scoring["snapshot"]["ref_ts"]).replace(tzinfo=None)
    suffixes = scoring.get("variant_suffixes", [])
    llm_tasks = set(scoring.get("is_llm_tasks", []))
    modality_map = scoring.get("modality_mapping", {})
    backend_words = scoring.get("backend_words", {})
    chip_words = scoring.get("chip_words", [])
    tool_words = scoring.get("tool_calling_words", [])
    readme_window = scoring.get("sector_rules", {}).get("readme_window_chars", 3000)

    rawdir = RAW / platform / snapshot_id
    if not rawdir.exists():
        print(f"  [{platform}] 无原始数据，跳过")
        return 0

    entity_accounts = {acct: eid for eid, plat, acct in
                       con.execute("SELECT entity_id, platform, account_id FROM dim_account").fetchall()
                       if plat == platform}
    verified_orgs = {acct.lower() for _, plat, acct in con.execute(
        "SELECT entity_id, platform, account_id FROM dim_account WHERE platform='github'").fetchall()}

    total = 0
    readme_dir = RAW.parent / "readme" / snapshot_id
    # 独立采集的 README 文件（HF 用 /raw/main/README.md 抓取）
    readme_map: dict[str, str] = {}
    for rf in sorted(rawdir.glob("*_readmes.jsonl")):
        for rec in read_jsonl(rf):
            if rec.get("kind") == "readme" and rec.get("text"):
                readme_map[rec["id"]] = rec["text"]
    for f in sorted(rawdir.glob("*.jsonl")):
        if f.name.endswith("_readmes.jsonl") or f.name == "fetch_log.jsonl":
            continue
        owner = f.stem.split("_")[0]
        entity_id = entity_accounts.get(owner)
        if not entity_id:
            continue

        if platform == "github":
            total += _normalize_github_file(snapshot_id, f, entity_id, ref_ts, con)
            continue

        asset_type = ("dataset" if "_datasets" in f.stem
                      else "space" if "_spaces" in f.stem else "model")

        details: dict[str, dict] = {}
        deriv_counts: dict[str, dict] = {}
        list_meta = []
        for rec in read_jsonl(f):
            if rec.get("kind") == "list":
                list_meta.append(rec)
            elif rec.get("kind") == "detail" and isinstance(rec.get("data"), dict):
                details[rec["id"]] = rec["data"]
            elif rec.get("kind") == "derivatives":
                deriv_counts[rec["id"]] = rec.get("counts") or {}

        for rec in list_meta:
            truncated = rec.get("truncated", False)
            for it in rec.get("items", []):
                iid = it.get("id") or it.get("modelId")
                if not iid:
                    continue
                row = {
                    "asset_type": asset_type,
                    "created_at": it.get("created_at") if platform == "modelscope" else it.get("createdAt"),
                    "updated_at": it.get("last_modified") if platform == "modelscope" else it.get("lastModified"),
                    "license": it.get("license"),
                    "downloads": it.get("downloads"),
                    "likes": it.get("likes"),
                    "params_b": (round(it["params"] / 1e9, 2)
                                 if platform == "modelscope" and isinstance(it.get("params"), (int, float))
                                 else None),
                    "architectures": None,
                    "pipeline_tag": (it.get("tasks") or [None])[0] if it.get("tasks") else it.get("pipeline_tag"),
                    "tags": ",".join(it.get("tags") or []),
                    "readme": None, "base_model": None, "is_derivative": False,
                    "has_weights": bool(it.get("file_size")) if platform == "modelscope" else False,
                    "has_safetensors": any("safetensors" in t for t in (it.get("tags") or [])),
                    "backends_structured": None,
                    "has_structured_eval": False,
                    "derivative_count": None,
                    "contributors_3m": None,
                    "forks": None,
                    "quality_flag": "list_truncated" if truncated else None,
                }
                det = details.get(iid)
                if det:
                    m = (_ms_detail_row(det) if platform == "modelscope"
                         else _hf_detail_row(det, deriv_counts.get(iid)))
                    for k, v in m.items():
                        if v is not None:
                            row[k] = v
                if platform == "huggingface" and iid in readme_map:
                    row["readme"] = readme_map[iid]
                total += _insert_asset(con, snapshot_id, platform, entity_id, iid, row,
                                       ref_ts, suffixes, llm_tasks, modality_map, backend_words,
                                       chip_words, tool_words, readme_window, verified_orgs,
                                       readme_dir, str(f))
    print(f"  [normalize] {platform}: {total} rows")
    return total


def _normalize_github_file(snapshot_id, f, entity_id, ref_ts, con) -> int:
    suffixes, llm_tasks = [], set()
    scoring_modality = {}
    n = 0
    for rec in read_jsonl(f):
        if rec.get("kind") != "list":
            continue
        details = {}
        for r2 in read_jsonl(f):
            if r2.get("kind") == "detail":
                details[r2["full_name"]] = r2
        for it in rec.get("items", []):
            fn = it.get("full_name")
            if not fn:
                continue
            lic = None
            if isinstance(it.get("license"), dict):
                lic = it["license"].get("spdx_id")
                if lic == "other":
                    lic = None
            det = details.get(fn, {})
            row = {
                "asset_type": "repo",
                "created_at": it.get("created_at"),
                "updated_at": it.get("pushed_at"),
                "license": lic,
                "downloads": None,
                "likes": it.get("stargazers_count"),
                "forks": it.get("forks_count"),
                "params_b": None, "architectures": None,
                "pipeline_tag": None,
                "tags": ",".join(it.get("topics") or []),
                "readme": det.get("readme"),
                "base_model": None, "is_derivative": False,
                "has_weights": None, "has_safetensors": None,
                "backends_structured": None,
                "has_structured_eval": None,
                "derivative_count": None,
                "contributors_3m": det.get("contributors_3m"),
                "quality_flag": None,
            }
            n += _insert_asset(con, snapshot_id, "github", entity_id, fn, row,
                               ref_ts, suffixes, llm_tasks, scoring_modality,
                               [], [], [], 3000, set(), None, str(f))
    return n


def _insert_asset(con, snapshot_id, platform, entity_id, iid, row, ref_ts, suffixes,
                  llm_tasks, modality_map, backend_words, chip_words, tool_words,
                  readme_window, verified_orgs, readme_dir, raw_file) -> int:
    created = dt_of(row.get("created_at"))
    if created and created > ref_ts:
        return 0  # 晚于断面不计入（spec 1.3）
    updated = dt_of(row.get("updated_at"))

    name = iid.split("/", 1)[-1]
    variant_of = None
    stripped = strip_variant_suffix(name, suffixes)
    if stripped and stripped != name:
        variant_of = f"{iid.split('/')[0]}/{stripped}"

    asset_type = row.get("asset_type") or "model"
    pipeline_tag = row.get("pipeline_tag")
    is_model_like = asset_type in ("model", "space")
    # is_llm_type 只对模型适用，其他资产 NULL（spec 7.1）
    is_llm = (pipeline_tag in llm_tasks) if is_model_like else None
    # has_safetensors 只对"有权重的模型"适用，其余 NULL（spec 7.1/R2）
    has_w = row.get("has_weights")
    has_st = row.get("has_safetensors") if (is_model_like and has_w) else None
    modality = None
    if asset_type in ("model", "space"):
        tags_set = set((row.get("tags") or "").split(","))
        for mod, tags in modality_map.items():
            if pipeline_tag in tags or (tags_set & set(tags)):
                modality = mod
                break

    readme = row.get("readme") or ""
    head = readme[:readme_window].lower()
    b_struct = row.get("backends_structured")
    b_readme = (sum(1 for pat in backend_words.values() if _term_hit([pat], head))
                if is_llm else None)
    b_final = (min(3, max(b_struct or 0, b_readme or 0)) if is_llm else None)
    chip_hit = (_term_hit(chip_words, head) if is_llm else None)
    tool_hit = (_term_hit(tool_words, head) if is_llm else None)
    code_hit = None
    if readme and asset_type in ("model", "dataset", "space"):
        gh_links = re.findall(r"github\.com/([A-Za-z0-9_.-]+)", readme.lower())
        code_hit = any(g in verified_orgs for g in gh_links)

    rp = None
    if readme and readme_dir:
        readme_dir.mkdir(parents=True, exist_ok=True)
        safe = iid.replace("/", "__")[:120]  # 控制文件名长度，避免超 Windows 路径限制
        rp = str((readme_dir / f"{platform}__{safe}.md").relative_to(ROOT))
        p = ROOT / rp
        if not p.exists():
            p.write_text(readme[:20000], encoding="utf-8")

    con.execute("""INSERT OR REPLACE INTO fact_asset (
        snapshot_id, platform, asset_type, asset_id, entity_id, canonical_id, variant_of,
        created_at, updated_at, license, license_class, downloads, downloads_window,
        likes, forks, pct_downloads, pct_likes, params_b, architectures, pipeline_tag, tags,
        modality, is_llm_type, has_weights, has_safetensors,
        backends_structured, backends_readme, backends_final,
        chip_hit, tool_calling_hit, code_link_hit, has_structured_eval,
        base_model, is_derivative, derivative_count, readme_len, readme_path,
        quality_flag, raw_path
      ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [snapshot_id, platform, asset_type, iid, entity_id,
                 None, variant_of,          # canonical_id 在 resolve 阶段
                 created, updated,
                 row.get("license"), license_class_of(row.get("license")),
                 row.get("downloads"), downloads_window(platform),
                 row.get("likes"), row.get("forks"),
                 None, None,                # pct_* 后算
                 row.get("params_b"), row.get("architectures"),
                 pipeline_tag, row.get("tags"),
                 modality, is_llm,
                 has_w, has_st,
                 b_struct, b_readme, b_final,
                 chip_hit, tool_hit, code_hit,
                 row.get("has_structured_eval"),
                 row.get("base_model"), row.get("is_derivative"),
                 row.get("derivative_count"),
                 len(readme) or None, rp,
                 row.get("quality_flag"), raw_file])
    return 1


def downloads_window(platform: str) -> str:
    # P0-7：HF downloads = 近 30 天；魔搭为累计；GitHub 无下载量
    return "30d" if platform == "huggingface" else "total"


def compute_percentiles(con, snapshot_id: str):
    """平台内、同资产类型分位（R4：任何地方不跨平台相加）。"""
    con.execute(f"""
        UPDATE fact_asset AS f SET
          pct_downloads = t.pd, pct_likes = t.pl
        FROM (
          SELECT platform, asset_type, asset_id,
            100.0 * percent_rank() OVER (PARTITION BY platform, asset_type ORDER BY downloads) AS pd,
            100.0 * percent_rank() OVER (PARTITION BY platform, asset_type ORDER BY likes) AS pl
          FROM fact_asset
          WHERE snapshot_id = '{snapshot_id}' AND (downloads IS NOT NULL OR likes IS NOT NULL)
        ) AS t
        WHERE f.snapshot_id='{snapshot_id}' AND f.platform=t.platform
          AND f.asset_type=t.asset_type AND f.asset_id=t.asset_id
    """)


def main(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    con = duckdb.connect(str(db_path()))
    con.execute("DELETE FROM fact_asset WHERE snapshot_id = ?", [snap])
    for platform in ["modelscope", "huggingface", "github"]:
        normalize_platform(snap, platform, scoring, con)
    compute_percentiles(con, snap)
    con.close()
    print("normalize 完成")


if __name__ == "__main__":
    main()
