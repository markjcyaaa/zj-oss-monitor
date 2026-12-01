# -*- coding: utf-8 -*-
"""FastAPI 只读接口（spec 第 9 节）。所有返回带 snapshot_id 与 data_note。
以只读方式打开 DuckDB（R8），托管 web/dist 静态文件。
"""
from __future__ import annotations

import csv
import io
from pathlib import Path

import duckdb
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from ..collectors.store import ROOT, db_path
from ..pipeline.config_import import load_scoring
from ..pipeline.metrics_def import DATA_NOTE

app = FastAPI(title="浙江省大模型开源生态监测")


def q(query: str, params=None):
    con = duckdb.connect(str(db_path()), read_only=True)
    try:
        rows = con.execute(query, params or []).fetchall()
        cols = [d[0] for d in con.description]
        return [dict(zip(cols, r)) for r in rows]
    finally:
        con.close()


def wrap(data, snapshot_id=None):
    return {"snapshot_id": snapshot_id, "data_note": DATA_NOTE, "data": data}


@app.get("/api/snapshots")
def snapshots():
    rows = q("""SELECT s.*, (SELECT count(*) FROM fact_asset_sector WHERE snapshot_id=s.snapshot_id
                 AND review_status='pending') AS n_pending_sectors
               FROM snapshot_meta s ORDER BY snapshot_id""")
    return wrap(rows, rows[0]["snapshot_id"] if rows else None)


@app.get("/api/overview")
def overview(snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    n_entities = q(f"SELECT count(DISTINCT entity_id) AS c FROM fact_asset WHERE snapshot_id='{snap}'")[0]["c"]
    n_models = q(f"""SELECT count(DISTINCT canonical_id) AS c FROM fact_asset
                    WHERE snapshot_id='{snap}' AND asset_type='model' AND variant_of IS NULL""")[0]["c"]
    n_datasets = q(f"""SELECT count(DISTINCT canonical_id) AS c FROM fact_asset
                      WHERE snapshot_id='{snap}' AND asset_type='dataset' AND variant_of IS NULL""")[0]["c"]
    n_spaces = q(f"""SELECT count(DISTINCT asset_id) AS c FROM fact_asset
                    WHERE snapshot_id='{snap}' AND asset_type='space'""")[0]["c"]
    n_spaces_ms = q(f"""SELECT count(DISTINCT asset_id) AS c FROM fact_asset
                       WHERE snapshot_id='{snap}' AND asset_type='space' AND platform='modelscope'""")[0]["c"]
    n_spaces_ms_records = q(f"""SELECT count(*) AS c FROM fact_asset
                               WHERE snapshot_id='{snap}' AND asset_type='space' AND platform='modelscope'""")[0]["c"]
    downloads = q(f"""SELECT platform, sum(downloads) AS value,
                      first(downloads_window) AS window
                      FROM fact_asset WHERE snapshot_id='{snap}' AND downloads IS NOT NULL
                      GROUP BY platform ORDER BY platform""")
    likes = q(f"""SELECT platform, sum(likes) AS value FROM fact_asset
                 WHERE snapshot_id='{snap}' AND likes IS NOT NULL GROUP BY platform ORDER BY platform""")
    metric_status = q(f"""SELECT status, count(*) AS n FROM metric_entity
                         WHERE snapshot_id='{snap}' GROUP BY status""")
    pending = q(f"""SELECT count(*) AS c FROM fact_asset_sector
                   WHERE snapshot_id='{snap}' AND review_status='pending'""")[0]["c"]
    return wrap({"n_entities": n_entities, "n_models": n_models, "n_datasets": n_datasets,
                 "n_spaces": n_spaces, "n_spaces_ms": n_spaces_ms,
                 "n_spaces_ms_records": n_spaces_ms_records,
                 "downloads_by_platform": downloads, "likes_by_platform": likes,
                 "metric_status_counts": {m["status"]: m["n"] for m in metric_status},
                 "n_pending_sectors": pending}, snap)


@app.get("/api/entities")
def entities(snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    rows = q(f"""
        WITH models AS (
          SELECT entity_id, count(DISTINCT canonical_id) AS n_models FROM fact_asset
          WHERE snapshot_id='{snap}' AND asset_type='model' AND variant_of IS NULL GROUP BY entity_id),
        datasets AS (
          SELECT entity_id, count(DISTINCT canonical_id) AS n_datasets FROM fact_asset
          WHERE snapshot_id='{snap}' AND asset_type='dataset' AND variant_of IS NULL GROUP BY entity_id),
        recent AS (
          SELECT entity_id, count(DISTINCT canonical_id) AS n_recent FROM fact_asset
          WHERE snapshot_id='{snap}' AND asset_type='model' AND variant_of IS NULL
            AND created_at >= (SELECT snapshot_ref_ts - INTERVAL 90 DAY FROM snapshot_meta WHERE snapshot_id='{snap}')
          GROUP BY entity_id),
        repos AS (
          SELECT entity_id, count(DISTINCT asset_id) AS n_repos FROM fact_asset
          WHERE snapshot_id='{snap}' AND asset_type='repo' GROUP BY entity_id),
        scores AS (
          SELECT entity_id, dim1, score, n_used, n_total FROM score_entity WHERE snapshot_id='{snap}')
        SELECT e.entity_id, e.entity_name, e.pool_type, e.cluster_4,
               m.n_models, d.n_datasets, rp.n_repos, r.n_recent, s.dim1, s.score, s.n_used, s.n_total
        FROM dim_entity e
        LEFT JOIN models m USING (entity_id)
        LEFT JOIN datasets d USING (entity_id)
        LEFT JOIN repos rp USING (entity_id)
        LEFT JOIN recent r USING (entity_id)
        LEFT JOIN scores s USING (entity_id)
        WHERE m.entity_id IS NOT NULL OR d.entity_id IS NOT NULL OR rp.entity_id IS NOT NULL
        ORDER BY e.rowid
    """)
    grouped = {}
    for r in rows:
        eid = r["entity_id"]
        g = grouped.setdefault(eid, {
            "entity_id": eid, "entity_name": r["entity_name"], "pool_type": r["pool_type"],
            "cluster_4": r["cluster_4"], "n_models": r["n_models"], "n_datasets": r["n_datasets"],
            "n_repos": r["n_repos"], "n_recent_90d": r["n_recent"], "scores": {}})
        if r["dim1"]:
            g["scores"][r["dim1"]] = {"score": r["score"], "n_used": r["n_used"], "n_total": r["n_total"]}
    return wrap(list(grouped.values()), snap)


@app.get("/api/entities/{entity_id}")
def entity_detail(entity_id: str, snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    base = q("SELECT * FROM dim_entity WHERE entity_id=?", [entity_id])
    if not base:
        raise HTTPException(404, "entity not found")
    accounts = q("SELECT * FROM dim_account WHERE entity_id=?", [entity_id])
    metrics = q(f"""SELECT m.*, d.name, d.dim1, d.attr, d.scale, d.definition, d.fill_hint
                   FROM metric_entity m JOIN dim_metric24 d USING (metric_no)
                   WHERE m.snapshot_id='{snap}' AND m.entity_id=? ORDER BY d.metric_no""", [entity_id])
    assets = q(f"""SELECT platform, asset_type, asset_id, canonical_id, variant_of, downloads,
                   downloads_window, likes, license_class, pct_downloads, pct_likes,
                   backends_final, chip_hit, tool_calling_hit, has_safetensors,
                   derivative_count, quality_flag, updated_at
                   FROM fact_asset WHERE snapshot_id='{snap}' AND entity_id=?
                   ORDER BY downloads DESC NULLS LAST""", [entity_id])
    repos = q(f"SELECT * FROM fact_repo_health WHERE snapshot_id='{snap}' AND entity_id=? ORDER BY repo", [entity_id])
    gov = q(f"SELECT * FROM fact_gov WHERE snapshot_id='{snap}' AND entity_id=?", [entity_id])
    scores = q(f"SELECT * FROM score_entity WHERE snapshot_id='{snap}' AND entity_id=?", [entity_id])
    benchmarks = q(f"""SELECT * FROM fact_benchmark WHERE snapshot_id='{snap}' AND entity_id=?
                       ORDER BY metric_no, score DESC""", [entity_id])
    derivatives = q(f"""SELECT base_model, count(*) AS n, max(sample_capped) AS capped,
                               sum(CASE WHEN derivative_type='quantized' THEN 1 ELSE 0 END) AS n_quantized
                        FROM fact_derivative WHERE snapshot_id='{snap}' AND entity_id=?
                        GROUP BY base_model ORDER BY n DESC""", [entity_id])
    derivative_rows = q(f"""SELECT base_model, derivative_id, author, name, downloads, likes,
                                   derivative_type, sector, source_url
                            FROM fact_derivative WHERE snapshot_id='{snap}' AND entity_id=?
                            ORDER BY downloads DESC NULLS LAST LIMIT 100""", [entity_id])
    mirrors = q(f"""SELECT * FROM fact_mirror WHERE snapshot_id='{snap}' AND entity_id=?
                    AND attribution_status='confirmed' ORDER BY stars DESC NULLS LAST""", [entity_id])
    filings = q(f"""SELECT * FROM fact_gov WHERE snapshot_id='{snap}' AND metric_no=14
                    AND entity_id=? ORDER BY year, as_of""", [entity_id])
    return wrap({"entity": base[0], "accounts": accounts, "metrics24": metrics,
                 "assets": assets, "repo_health": repos, "gov": gov, "scores": scores,
                 "benchmarks": benchmarks, "derivatives": derivatives,
                 "derivative_rows": derivative_rows, "mirrors": mirrors,
                 "filings": filings}, snap)


@app.get("/api/sectors")
def sectors(snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    rows = q(f"""SELECT st.*, d.display_name, d.cluster_4, d.cluster_15, d.layer
                FROM stat_sector st JOIN dim_sector d USING (sector_id)
                WHERE st.snapshot_id='{snap}' ORDER BY d.layer, d.cluster_4, st.n_primary DESC""")
    return wrap(rows, snap)


@app.get("/api/sectors/matrix")
def sector_matrix(snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    rows = q(f"""
        SELECT f.sector_id, a.entity_id, count(DISTINCT f.canonical_id) AS n_primary
        FROM fact_asset_sector f JOIN fact_asset a
          ON a.snapshot_id=f.snapshot_id AND a.canonical_id=f.canonical_id
        WHERE f.snapshot_id='{snap}' AND f.is_primary
          AND f.review_status IN ('auto','confirmed')
        GROUP BY f.sector_id, a.entity_id ORDER BY f.sector_id""")
    return wrap(rows, snap)


@app.get("/api/assets")
def assets(snapshot: str | None = None, entity: str | None = None, sector: str | None = None,
           platform: str | None = None, type: str | None = None, q_kw: str | None = Query(None, alias="q"),
           review: str | None = None, page: int = 1, page_size: int = 50):
    snap = snapshot or _latest_snap()
    where = [f"a.snapshot_id='{snap}'"]
    if entity:
        where.append(f"a.entity_id='{entity}'")
    if platform:
        where.append(f"a.platform='{platform}'")
    if type:
        where.append(f"a.asset_type='{type}'")
    if q_kw:
        where.append(f"(lower(a.asset_id) LIKE '%{q_kw.lower()}%')")
    where_s = []
    if sector:
        where_s.append(f"f.sector_id='{sector}'")
    if review:
        where_s.append(f"f.review_status='{review}'")
    join = ("LEFT JOIN fact_asset_sector f ON f.snapshot_id=a.snapshot_id "
            "AND f.canonical_id=a.canonical_id AND f.is_primary")
    where += where_s
    w = " AND ".join(where)
    total = q(f"SELECT count(*) AS c FROM fact_asset a {join} WHERE {w}")[0]["c"]
    rows = q(f"""SELECT a.platform, a.asset_type, a.asset_id, a.entity_id, e.entity_name,
                a.canonical_id, a.variant_of, a.license_class, a.downloads, a.downloads_window,
                a.likes, a.pct_downloads, a.pct_likes, a.backends_final, a.chip_hit,
                a.tool_calling_hit, a.has_safetensors, a.derivative_count, a.updated_at,
                a.quality_flag, f.sector_id, f.rule_hit, f.review_status
                FROM fact_asset a JOIN dim_entity e USING (entity_id) {join}
                WHERE {w}
                ORDER BY a.downloads DESC NULLS LAST
                LIMIT {page_size} OFFSET {(page-1)*page_size}""")
    return wrap({"total": total, "page": page, "rows": rows}, snap)


@app.get("/api/metrics24")
def metrics24(entity: str = "all", snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    if entity == "all":
        rows = q(f"""
            SELECT d.metric_no, d.name, d.dim1, d.dim2, d.scale, d.source_mode,
                   coalesce(t.status_counts, []) AS status_counts
            FROM dim_metric24 d
            LEFT JOIN (
              SELECT metric_no, list({{'status': status, 'n': n}}) AS status_counts
              FROM (
                SELECT metric_no, status, count(*) AS n FROM metric_entity
                WHERE snapshot_id='{snap}' GROUP BY metric_no, status
              ) GROUP BY metric_no
            ) t USING (metric_no)
            ORDER BY d.metric_no""")
    else:
        rows = q(f"""
            SELECT m.*, d.name, d.dim1, d.attr, d.scale, d.definition, d.fill_hint, d.source_mode
            FROM dim_metric24 d LEFT JOIN metric_entity m
              ON m.metric_no=d.metric_no AND m.snapshot_id='{snap}' AND m.entity_id=?
            ORDER BY d.metric_no""", [entity])
    return wrap(rows, snap)


@app.get("/api/provenance")
def provenance(metric_no: int, entity_id: str, snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    m = q(f"""SELECT m.*, d.name, d.definition, d.scale, d.fill_hint
             FROM metric_entity m JOIN dim_metric24 d USING (metric_no)
             WHERE m.snapshot_id='{snap}' AND m.metric_no=? AND m.entity_id=?""",
          [metric_no, entity_id])
    if not m:
        raise HTTPException(404, "not found")
    return wrap(m[0], snap)


@app.get("/api/quality")
def quality(snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    meta = q(f"SELECT * FROM snapshot_meta WHERE snapshot_id='{snap}'")
    fetch_stats = q(f"""SELECT platform,
                       sum(CASE WHEN http_status=200 THEN 1 ELSE 0 END) AS ok,
                       sum(CASE WHEN http_status>=400 OR http_status=0 THEN 1 ELSE 0 END) AS fail,
                       sum(attempts) AS attempts
                       FROM fetch_log WHERE snapshot_id='{snap}' GROUP BY platform
                       ORDER BY platform""")
    failures = q(f"""SELECT platform, url, http_status, error FROM fetch_log
                    WHERE snapshot_id='{snap}' AND (http_status>=400 OR http_status IS NULL)
                    LIMIT 100""")
    accounts = q("SELECT status, count(*) AS n FROM dim_account GROUP BY status")
    pending_sector = q(f"""SELECT count(*) AS c FROM fact_asset_sector
                          WHERE snapshot_id='{snap}' AND review_status='pending'""")[0]["c"]
    truncated = q(f"""SELECT DISTINCT entity_id, platform FROM fact_asset
                     WHERE snapshot_id='{snap}' AND quality_flag LIKE '%truncated%'""")
    manual = q(f"""SELECT a.entity_id, a.status, a.evidence_type, a.evidence_url FROM dim_account a""")
    return wrap({"meta": meta[0] if meta else None, "fetch_stats": fetch_stats,
                 "failures": failures, "account_status": accounts,
                 "n_pending_sectors": pending_sector, "truncated_accounts": truncated,
                 "accounts": manual}, snap)


@app.get("/api/export")
def export(table: str, snapshot: str | None = None):
    snap = snapshot or _latest_snap()
    allowed = {"fact_asset", "fact_repo_health", "fact_asset_sector", "fact_gov",
               "metric_entity", "score_entity", "stat_sector", "fetch_log",
               "dim_entity", "dim_account", "dim_sector", "dim_metric24"}
    if table not in allowed:
        raise HTTPException(400, "table not allowed")
    if table.startswith("fact_") or table in ("metric_entity", "score_entity", "stat_sector"):
        rows = q(f"SELECT * FROM {table} WHERE snapshot_id='{snap}'")
    else:
        rows = q(f"SELECT * FROM {table}")
    if not rows:
        return PlainTextResponse("")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename={table}_{snap}.csv"})


def _latest_snap() -> str:
    rows = q("SELECT snapshot_id FROM snapshot_meta ORDER BY snapshot_id DESC LIMIT 1")
    if not rows:
        raise HTTPException(404, "no snapshot")
    return rows[0]["snapshot_id"]


# 前端静态文件（构建产物）+ SPA fallback
DIST = ROOT / "web" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(DIST / "assets")), name="assets")

    @app.get("/{full_path:path}", response_class=HTMLResponse)
    def spa(full_path: str):
        """非 /api 的路径一律返回 index.html，交给 React Router。"""
        if full_path.startswith("api/"):
            raise HTTPException(404, "not found")
        f = DIST / full_path
        if full_path and f.is_file():
            from fastapi.responses import FileResponse
            return FileResponse(str(f))
        return HTMLResponse((DIST / "index.html").read_text(encoding="utf-8"))
else:
    @app.get("/", response_class=HTMLResponse)
    def index():
        return "<h3>前端未构建：请先在 web/ 下 npm run build</h3>"
