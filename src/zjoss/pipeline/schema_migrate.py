# -*- coding: utf-8 -*-
"""对既有库做增量结构升级，保证不重建库也能跑新管线。"""
from __future__ import annotations

import duckdb

DDL = [
    "ALTER TABLE dim_sector ADD COLUMN IF NOT EXISTS layer VARCHAR",
    "ALTER TABLE fact_asset_sector ADD COLUMN IF NOT EXISTS layer VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS year INT",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS city VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS record_type VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS unit_name VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS record_name VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS record_no VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS announcement_url VARCHAR",
    "ALTER TABLE fact_gov ADD COLUMN IF NOT EXISTS match_status VARCHAR",
    """CREATE TABLE IF NOT EXISTS fact_benchmark (
      snapshot_id VARCHAR, entity_id VARCHAR, model_key VARCHAR, model_name VARCHAR,
      canonical_id VARCHAR, leaderboard VARCHAR, metric_no INT, submetric VARCHAR,
      score DOUBLE, scale VARCHAR, is_primary BOOLEAN, eval_date DATE,
      source_url VARCHAR, open_source VARCHAR, match_status VARCHAR, note VARCHAR
    )""",
    """CREATE TABLE IF NOT EXISTS fact_derivative (
      snapshot_id VARCHAR, entity_id VARCHAR, base_model VARCHAR, base_canonical_id VARCHAR,
      derivative_id VARCHAR, author VARCHAR, name VARCHAR, downloads BIGINT, likes BIGINT,
      pipeline_tag VARCHAR, tags VARCHAR, created_at TIMESTAMP, is_external BOOLEAN,
      derivative_type VARCHAR, sector VARCHAR, source_url VARCHAR, sample_capped BOOLEAN,
      base_rank INT, note VARCHAR
    )""",
    """CREATE TABLE IF NOT EXISTS fact_mirror (
      snapshot_id VARCHAR, entity_id VARCHAR, org VARCHAR, repo VARCHAR,
      is_github_mirror BOOLEAN, is_ai_related BOOLEAN, evidence_url VARCHAR,
      stars BIGINT, forks BIGINT, org_role VARCHAR, attribution_status VARCHAR, note VARCHAR
    )""",
]


def migrate(con: duckdb.DuckDBPyConnection):
    for sql in DDL:
        con.execute(sql)


def backfill_layers(con: duckdb.DuckDBPyConnection, scoring: dict):
    """旧库没有 layer，也没有 midstream/未细分维表行；在 build 时补齐。"""
    layers = scoring.get("sector_layers", {})
    midstream = layers.get("midstream", {})
    for sid, meta in midstream.items():
        con.execute("""INSERT OR IGNORE INTO dim_sector VALUES (?,?,?,?,?,?,?,?,?)""",
                    [sid, meta.get("display_name") or sid, "通用能力组件", "开源中游能力",
                     "", "", "", "", "midstream"])
    con.execute("""INSERT OR IGNORE INTO dim_sector VALUES (?,?,?,?,?,?,?,?,?)""",
                ["unclassified", "未细分", "未归类", "未归类", "", "", "", "", "unclassified"])
    con.execute("UPDATE dim_sector SET layer='vertical' WHERE layer IS NULL OR layer=''")
    for sid in layers.get("foundation") or []:
        con.execute("UPDATE dim_sector SET layer='foundation' WHERE sector_id=?", [sid])
    for sid in layers.get("unclassified") or []:
        con.execute("UPDATE dim_sector SET layer='unclassified' WHERE sector_id=?", [sid])
    for sid in midstream:
        con.execute("UPDATE dim_sector SET layer='midstream' WHERE sector_id=?", [sid])
