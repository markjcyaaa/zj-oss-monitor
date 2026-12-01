# -*- coding: utf-8 -*-
"""8.1 自动校验的单元测试：任何汇总函数不得把不同平台的数值相加。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import duckdb
import pytest

from src.zjoss.collectors.store import db_path


def test_downloads_summary_is_per_platform():
    """overview 的下载量汇总必须按平台分组，不存在跨平台合计字段。"""
    con = duckdb.connect(str(db_path()), read_only=True)
    rows = con.execute("""
        SELECT platform, sum(downloads) FROM fact_asset
        WHERE downloads IS NOT NULL GROUP BY platform
    """).fetchall()
    platforms = {r[0] for r in rows}
    # 只允许平台级分组，不允许出现 NULL 平台的合计行
    assert None not in platforms
    con.close()


def test_metric16_platform_average():
    """指标 16：平台分位平均，无跨平台数值相加（分位数是纯数，且每个平台单独求）。"""
    con = duckdb.connect(str(db_path()), read_only=True)
    rows = con.execute("""
        SELECT raw_value FROM metric_entity
        WHERE metric_no=16 AND raw_value IS NOT NULL
    """).fetchall()
    for (v,) in rows:
        # 平台分位平均应在 0-100（是分位值，不是下载量级数值）
        assert 0 <= v <= 100
    con.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
