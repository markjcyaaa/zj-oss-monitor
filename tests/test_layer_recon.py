# -*- coding: utf-8 -*-
"""赛道分层与对账：1883 个去重模型，每个模型恰好一个主赛道。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import duckdb

from src.zjoss.collectors.store import db_path
from src.zjoss.pipeline.config_import import load_scoring


def test_layer_counts_reconcile():
    snap = load_scoring()["snapshot"]["id"]
    con = duckdb.connect(str(db_path()), read_only=True)
    n_models = con.execute(
        """SELECT count(DISTINCT canonical_id) FROM fact_asset
           WHERE snapshot_id=? AND asset_type='model' AND variant_of IS NULL""",
        [snap],
    ).fetchone()[0]
    n_primary = con.execute(
        """SELECT count(*) FROM fact_asset_sector
           WHERE snapshot_id=? AND is_primary""",
        [snap],
    ).fetchone()[0]
    n_dup = con.execute(
        """SELECT count(*) FROM (
             SELECT canonical_id FROM fact_asset_sector
             WHERE snapshot_id=? AND is_primary GROUP BY canonical_id HAVING count(*)>1
           )""",
        [snap],
    ).fetchone()[0]
    layer_sum = con.execute(
        """SELECT sum(n_primary) FROM stat_sector WHERE snapshot_id=?""", [snap]
    ).fetchone()[0]
    layers = {
        r[0]
        for r in con.execute(
            "SELECT DISTINCT layer FROM fact_asset_sector WHERE snapshot_id=?", [snap]
        ).fetchall()
    }
    con.close()
    assert n_models == 1883
    assert n_primary == n_models
    assert n_dup == 0
    assert layer_sum == n_models
    assert layers <= {"foundation", "midstream", "vertical", "unclassified"}


def test_benchmark_and_reference_metrics():
    snap = load_scoring()["snapshot"]["id"]
    con = duckdb.connect(str(db_path()), read_only=True)
    bad = con.execute(
        """SELECT count(*) FROM fact_benchmark
           WHERE snapshot_id=? AND (score IS NULL OR entity_id IS NULL OR canonical_id IS NULL)""",
        [snap],
    ).fetchone()[0]
    statuses = dict(con.execute(
        """SELECT metric_no, status FROM metric_entity
           WHERE snapshot_id=? AND metric_no IN (8,9,11,14) AND entity_id='deepseek'""",
        [snap],
    ).fetchall())
    con.close()
    assert bad == 0
    assert statuses.get(8) == "manual"
    assert statuses.get(9) == "manual"
    assert statuses.get(11) == "manual"
    assert statuses.get(14) == "external"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
