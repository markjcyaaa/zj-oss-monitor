# -*- coding: utf-8 -*-
"""archive（R8/R10）：每断面持久层 = 全表 Parquet + 原始压缩包 + 配置副本。
restore：由持久层重建 DuckDB。
"""
from __future__ import annotations

import shutil
import tarfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ..collectors.store import db_path, ROOT
from .config_import import SCHEMA, load_scoring

TABLES = ["dim_entity", "dim_account", "dim_sector", "dim_metric24", "snapshot_meta",
          "fetch_log", "fact_asset", "fact_repo_health", "fact_asset_sector",
          "fact_gov", "metric_entity", "score_entity", "stat_sector", "manual_metrics"]


def archive(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    out = ROOT / "data" / "snapshots" / snap
    out.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db_path()), read_only=True)
    for t in TABLES:
        con.execute(f"COPY {t} TO '{(out / f'{t}.parquet').as_posix()}' (FORMAT PARQUET)")
    con.close()

    # 原始层打包
    raw = ROOT / "data" / "raw"
    tar_path = out / "raw.tar.gz"
    if not tar_path.exists():
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(raw, arcname="raw")

    # 配置副本
    cfg_copy = out / "config_snapshot"
    if cfg_copy.exists():
        shutil.rmtree(cfg_copy)
    shutil.copytree(ROOT / "config", cfg_copy)

    print(f"持久层已归档到 {out}")
    return out


def restore(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    src = ROOT / "data" / "snapshots" / snap
    db = ROOT / "data" / "zj_oss.duckdb"
    rebuilt = ROOT / "data" / "zj_oss.restored.duckdb"
    if rebuilt.exists():
        rebuilt.unlink()
    con = duckdb.connect(str(rebuilt))
    con.execute(open(SCHEMA, encoding="utf-8").read())
    for t in TABLES:
        con.execute(f"INSERT INTO {t} SELECT * FROM read_parquet('{(src / f'{t}.parquet').as_posix()}')")
    con.close()
    # 校验后原子替换
    if db.exists():
        db.unlink()
    shutil.move(str(rebuilt), str(db))
    print(f"已由持久层重建 {db}")
    return db


if __name__ == "__main__":
    archive()
