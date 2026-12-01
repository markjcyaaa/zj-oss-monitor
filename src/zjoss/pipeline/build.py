# -*- coding: utf-8 -*-
"""build 串联：normalize → resolve → classify → repo_health/metrics → aggregate。
写 build 库后原子替换（R8/10.2）。
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import duckdb

from ..collectors.store import ROOT
from .config_import import load_scoring


def load_fetch_logs(db_path: Path):
    """把采集期 JSONL fetch_log 并入库（先清空本断面，避免重复导入）。"""
    raw = ROOT / "data" / "raw"
    con = duckdb.connect(str(db_path))
    import json
    rows = []
    for p in raw.glob("*/**/fetch_log.jsonl"):
        for line in open(p, encoding="utf-8"):
            try:
                r = json.loads(line)
                rows.append([r["snapshot_id"], r["platform"], r["url"], r["method"],
                             r["http_status"], r["attempts"], r["error"], r["ts"], r["raw_path"]])
            except Exception:
                continue
    if rows:
        snap = rows[0][0]
        con.execute("DELETE FROM fetch_log WHERE snapshot_id=?", [snap])
        con.executemany("INSERT INTO fetch_log VALUES (?,?,?,?,?,?,?,?,?)", rows)
    con.close()
    print(f"fetch_log 并入 {len(rows)} 条")


def main(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]

    src = ROOT / "data" / "zj_oss.duckdb"
    build_db = ROOT / "data" / "zj_oss.build.duckdb"
    for p in (build_db, Path(str(build_db) + ".wal")):
        if p.exists():
            p.unlink()
    shutil.copy(src, build_db)  # 配置维表已就绪，在此副本上跑管线

    os.environ["ZJOSS_DB"] = str(build_db)
    from . import normalize, resolve, classify, metrics, aggregate, supplement, schema_migrate
    con = duckdb.connect(str(build_db))
    schema_migrate.migrate(con)
    schema_migrate.backfill_layers(con, scoring)
    con.close()
    normalize.main(snap)
    resolve.resolve(snap)
    con = duckdb.connect(str(build_db))
    supplement.run_all(con, snap)
    con.close()
    classify.classify(snap)
    aggregate.build_repo_health(snap)
    metrics.calc(snap)
    aggregate.score_entities(snap)
    aggregate.stat_sector(snap)
    load_fetch_logs(build_db)

    # 更新 snapshot_meta
    con = duckdb.connect(str(build_db))
    con.execute(f"UPDATE snapshot_meta SET crawl_start=crawl_start WHERE snapshot_id='{snap}'")
    con.close()

    # 原子替换
    target = ROOT / "data" / "zj_oss.duckdb.tmp"
    if target.exists():
        target.unlink()
    shutil.move(str(build_db), str(target))
    os.replace(str(target), str(src))
    os.environ.pop("ZJOSS_DB", None)
    print("build 完成（已原子替换 zj_oss.duckdb）")


if __name__ == "__main__":
    main()
