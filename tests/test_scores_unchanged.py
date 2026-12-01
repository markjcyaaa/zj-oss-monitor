# -*- coding: utf-8 -*-
"""整合补充数据后，三维度得分必须与整合前完全一致。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import duckdb

from src.zjoss.collectors.store import db_path

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "scores_before_2026-11-25.json"


def test_dimension_scores_unchanged():
    baseline = json.loads(FIXTURE.read_text(encoding="utf-8"))
    before = {
        (r["entity_id"], r["dim1"]): (r["score"], r["n_used"], r["n_total"])
        for r in baseline["scores"]
    }
    con = duckdb.connect(str(db_path()), read_only=True)
    rows = con.execute(
        "SELECT entity_id, dim1, score, n_used, n_total FROM score_entity"
    ).fetchall()
    con.close()
    after = {(r[0], r[1]): (r[2], r[3], r[4]) for r in rows}
    assert after == before


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
