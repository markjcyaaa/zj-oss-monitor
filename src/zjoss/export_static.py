# -*- coding: utf-8 -*-
"""导出静态 JSON（纯静态部署版）。

输出：
  web/public/data/snapshots.json         断面列表
  web/public/data/index.json             最新断面
  web/public/data/<snapshot>/manifest.json   本断面有哪些模块
  web/public/data/<snapshot>/*.json          各模块数据
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import duckdb

from .collectors.store import ROOT, db_path
from .pipeline.config_import import load_scoring

OUT_ROOT = ROOT / "web" / "public" / "data"

DATA_NOTE = ("本看板监测公开开源社区（魔搭、Hugging Face、GitHub）。"
             "榜单成绩、备案公告、衍生模型抽样为公开来源的补充参照，不计入得分。")

# 研究边界外、但已进入参考项的主表：8/9/11 榜单、14 备案
REFERENCE = (8, 9, 11, 14)
# 仍留在页底折叠区的指标
OUT_OF_SCOPE = (1, 2, 4, 6, 20)

MODULES = ["overview", "entities", "sectors", "sectors_matrix", "assets", "metrics24",
           "provenance", "quality", "benchmarks", "derivatives", "mirrors", "filings"]


def dump(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str),
                    encoding="utf-8")
    print(f"  {path.relative_to(OUT_ROOT)}  {path.stat().st_size/1024:.1f} KB")


def scrub_rows(rows):
    """仍属页底折叠区的指标抹掉数值，避免非公开数据外泄；参考项保留。"""
    for r in rows:
        if r.get("metric_no") in OUT_OF_SCOPE:
            r["raw_value"] = None
            r["score"] = None
            r["note"] = None
    return rows


def _jsonable(obj):
    return json.loads(json.dumps(obj, default=str))


def export_benchmarks(con, snap):
    rows = con.execute(f"""
        SELECT entity_id, model_name, canonical_id, leaderboard, metric_no, submetric,
               score, scale, is_primary, eval_date, source_url, open_source, note
        FROM fact_benchmark WHERE snapshot_id='{snap}'
        ORDER BY entity_id, metric_no, score DESC""").fetchall()
    cols = [d[0] for d in con.description]
    all_rows = [dict(zip(cols, r)) for r in rows]
    by_entity = {}
    for r in all_rows:
        if not r["is_primary"]:
            continue
        e = by_entity.setdefault(r["entity_id"], {})
        cur = e.get(str(r["metric_no"]))
        if cur is None or (r["score"] or 0) > (cur.get("score") or 0):
            e[str(r["metric_no"])] = {
                "score": r["score"], "model": r["model_name"],
                "eval_date": r["eval_date"], "source_url": r["source_url"],
                "leaderboard": r["leaderboard"],
            }
    return {"snapshot_id": snap, "data_note": DATA_NOTE,
            "data": {"by_entity": by_entity, "rows": all_rows}}


def export_derivatives(con, snap):
    total = con.execute(f"SELECT count(*) FROM fact_derivative WHERE snapshot_id='{snap}'").fetchone()[0]
    quant = con.execute(f"""SELECT count(*) FROM fact_derivative
                            WHERE snapshot_id='{snap}' AND derivative_type='quantized'""").fetchone()[0]
    bases = con.execute(f"""
        SELECT base_model, entity_id, count(*) n,
               sum(CASE WHEN derivative_type='quantized' THEN 1 ELSE 0 END) n_quantized,
               max(sample_capped) capped
        FROM fact_derivative WHERE snapshot_id='{snap}'
        GROUP BY base_model, entity_id ORDER BY n DESC""").fetchall()
    base_cols = ["base_model", "entity_id", "n", "n_quantized", "capped"]
    base_rows = [dict(zip(base_cols, r)) for r in bases]
    dist = con.execute(f"""
        SELECT sector, count(*) n FROM fact_derivative
        WHERE snapshot_id='{snap}' AND derivative_type<>'quantized'
        GROUP BY sector ORDER BY n DESC""").fetchall()
    review = con.execute(f"""
        SELECT sector, count(*) n FROM fact_derivative
        WHERE snapshot_id='{snap}' AND sector IN ('医疗','工业/制造','金融','法律','教育','代码')
        GROUP BY sector ORDER BY n DESC""").fetchall()
    top = con.execute(f"""
        SELECT base_model, derivative_id, author, name, downloads, likes,
               derivative_type, sector, source_url
        FROM fact_derivative WHERE snapshot_id='{snap}'
        ORDER BY downloads DESC NULLS LAST LIMIT 100""").fetchall()
    top_cols = [d[0] for d in con.description]
    top_rows = [dict(zip(top_cols, r)) for r in top]
    return {"snapshot_id": snap, "data_note": DATA_NOTE, "data": {
        "total": total, "quantized": quant,
        "quantized_share": round(quant / total, 4) if total else None,
        "bases": base_rows,
        "capped_bases": [b["base_model"] for b in base_rows if b["capped"]],
        "sector_dist": [{"sector": s, "count": n} for s, n in dist],
        "review_sectors": [{"sector": s, "count": n} for s, n in review],
        "top_rows": top_rows,
    }}


def export_mirrors(con, snap):
    rows = con.execute(f"""
        SELECT entity_id, org, repo, is_github_mirror, is_ai_related, evidence_url,
               stars, forks, org_role, attribution_status, note
        FROM fact_mirror WHERE snapshot_id='{snap}'
        ORDER BY attribution_status, entity_id, stars DESC NULLS LAST""").fetchall()
    cols = [d[0] for d in con.description]
    all_rows = [dict(zip(cols, r)) for r in rows]
    by_entity = {}
    for r in all_rows:
        if r["attribution_status"] != "confirmed":
            continue
        e = by_entity.setdefault(r["entity_id"], {"n": 0, "n_ai": 0, "n_mirror": 0})
        e["n"] += 1
        e["n_ai"] += 1 if r["is_ai_related"] else 0
        e["n_mirror"] += 1 if r["is_github_mirror"] else 0
    pending = [r for r in all_rows if r["attribution_status"] == "pending"]
    return {"snapshot_id": snap, "data_note": DATA_NOTE, "data": {
        "total": len(all_rows), "by_entity": by_entity,
        "pending_alibaba": len(pending),
        "pending_note": "alibaba 组织为集团级组织、清单截断于 400，是否归入阿里云主体待确认，暂不计入任何主体统计。",
        "rows": all_rows,
    }}


def export_filings(con, snap):
    rows = con.execute(f"""
        SELECT entity_id, year, city, record_type, unit_name, record_name, record_no,
               announcement_url, as_of, match_status
        FROM fact_gov WHERE snapshot_id='{snap}' AND metric_no=14
        ORDER BY year, as_of""").fetchall()
    cols = [d[0] for d in con.description]
    all_rows = [dict(zip(cols, r)) for r in rows]
    by_year = {}
    by_city = {}
    by_entity = {}
    for r in all_rows:
        by_year[r["year"]] = by_year.get(r["year"], 0) + 1
        by_city[r["city"]] = by_city.get(r["city"], 0) + 1
        eid = r["entity_id"]
        if eid:
            by_entity[eid] = by_entity.get(eid, 0) + 1
    return {"snapshot_id": snap, "data_note": DATA_NOTE, "data": {
        "total": len(all_rows),
        "by_year": [{"year": y, "count": n} for y, n in sorted(by_year.items(), key=lambda x: (x[0] is None, x[0]))],
        "by_city": [{"city": c, "count": n} for c, n in sorted(by_city.items(), key=lambda x: -x[1])],
        "by_entity": [{"entity_id": e, "count": n} for e, n in sorted(by_entity.items(), key=lambda x: -x[1])],
        "group_other": [r for r in all_rows if r["entity_id"] == "alibaba_group_other"],
        "rows": all_rows,
    }}


def main(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    out = OUT_ROOT / snap
    out.mkdir(parents=True, exist_ok=True)

    from .api.main import (assets, entities, entity_detail, metrics24, overview,
                           provenance, quality, sector_matrix, sectors, snapshots)

    modules = {m: False for m in MODULES}
    con = duckdb.connect(str(db_path()), read_only=True)

    def safe(name, fn):
        try:
            payload = fn()
            dump(out / f"{name}.json", payload)
            modules[name] = True
        except Exception as e:
            print(f"  [warn] {name} 导出失败：{e}")

    # 断面列表（全局）
    snaps = _jsonable(snapshots())
    dump(OUT_ROOT / "snapshots.json", snaps)
    dump(OUT_ROOT / "index.json", {"snapshot_id": snap, "data_note": DATA_NOTE,
                                   "data": {"snapshot_id": snap, "generated_from": "zj-oss-monitor"}})

    safe("overview", lambda: {**_jsonable(overview(snap)), "data_note": DATA_NOTE})
    safe("entities", lambda: {**_jsonable(entities(snap)), "data_note": DATA_NOTE})
    safe("sectors", lambda: {**_jsonable(sectors(snap)), "data_note": DATA_NOTE})
    safe("sectors_matrix", lambda: {**_jsonable(sector_matrix(snap)), "data_note": DATA_NOTE})
    safe("benchmarks", lambda: export_benchmarks(con, snap))
    safe("derivatives", lambda: export_derivatives(con, snap))
    safe("mirrors", lambda: export_mirrors(con, snap))
    safe("filings", lambda: export_filings(con, snap))
    safe("quality", lambda: {**_jsonable(quality(snap)), "data_note": DATA_NOTE})

    # 主体详情
    ents = _jsonable(entities(snap))["data"]
    for e in ents:
        eid = e["entity_id"]
        try:
            detail = _jsonable(entity_detail(eid, snap))
            detail["data_note"] = DATA_NOTE
            scrub_rows(detail["data"]["metrics24"])
            dump(out / "entities" / f"{eid}.json", detail)
        except Exception as ex:
            print(f"  [warn] entities/{eid} 导出失败：{ex}")

    # 资产全量
    try:
        rows = con.execute(f"""
            WITH sec AS (
              SELECT sector_id, canonical_id, rule_hit, review_status,
                     row_number() OVER (
                       PARTITION BY canonical_id
                       ORDER BY CASE review_status WHEN 'confirmed' THEN 1 WHEN 'auto' THEN 2 ELSE 3 END,
                                confidence DESC
                     ) AS rn
              FROM fact_asset_sector
              WHERE snapshot_id='{snap}' AND is_primary
            )
            SELECT a.platform, a.asset_type, a.asset_id, a.entity_id, e.entity_name,
                   a.canonical_id, a.variant_of, a.license_class, a.downloads, a.downloads_window,
                   a.likes, a.pct_downloads, a.pct_likes, a.backends_final, a.chip_hit,
                   a.tool_calling_hit, a.has_safetensors, a.derivative_count,
                   CAST(a.updated_at AS VARCHAR) AS updated_at,
                   a.quality_flag, f.sector_id, f.rule_hit, f.review_status
            FROM fact_asset a
            JOIN dim_entity e USING (entity_id)
            LEFT JOIN sec f ON f.canonical_id=a.canonical_id AND f.rn=1
            WHERE a.snapshot_id='{snap}'
            ORDER BY a.downloads DESC NULLS LAST
        """).fetchall()
        cols = [d[0] for d in con.description]
        asset_rows = [dict(zip(cols, r)) for r in rows]
        dump(out / "assets.json", {"snapshot_id": snap, "data_note": DATA_NOTE,
                                   "data": {"total": len(asset_rows), "rows": asset_rows}})
        modules["assets"] = True
    except Exception as e:
        print(f"  [warn] assets 导出失败：{e}")

    # 24 项指标
    try:
        p = _jsonable(metrics24("all", snap))
        p["data_note"] = DATA_NOTE
        p["data"] = scrub_rows(p["data"])
        dump(out / "metrics24_all.json", p)
        for e in ents:
            eid = e["entity_id"]
            p = _jsonable(metrics24(eid, snap))
            p["data_note"] = DATA_NOTE
            p["data"] = scrub_rows(p["data"])
            dump(out / "metrics24" / f"{eid}.json", p)
        modules["metrics24"] = True
    except Exception as e:
        print(f"  [warn] metrics24 导出失败：{e}")

    # 得分依据
    try:
        prov = {}
        for e in ents:
            eid = e["entity_id"]
            for item in _jsonable(metrics24(eid, snap))["data"]:
                if item.get("metric_no") in OUT_OF_SCOPE:
                    continue
                try:
                    prov[f"{item['metric_no']}:{eid}"] = _jsonable(
                        provenance(item["metric_no"], eid, snap))["data"]
                except Exception:
                    continue
        dump(out / "provenance.json", {"snapshot_id": snap, "data_note": DATA_NOTE, "data": prov})
        modules["provenance"] = True
    except Exception as e:
        print(f"  [warn] provenance 导出失败：{e}")

    con.close()

    manifest = {
        "snapshot_id": snap,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_note": DATA_NOTE,
        "modules": modules,
    }
    dump(out / "manifest.json", manifest)
    print(f"静态数据已输出到 {out}")
    print(f"模块状态：{modules}")


if __name__ == "__main__":
    main()
