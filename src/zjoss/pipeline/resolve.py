# -*- coding: utf-8 -*-
"""resolve：跨平台归并（R7）——只归并同一主体下、仓库名完全相同（忽略大小写）的条目。
canonical_id = {entity_id}:{小写名}；模型数按 canonical 去重且不含变体。
"""
from __future__ import annotations

import duckdb

from ..collectors.store import db_path, ROOT
from .config_import import load_scoring


def resolve(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    con = duckdb.connect(str(db_path()))

    # 1) 名字去后缀（变体探测）：同一主体内，name(小写) 去后缀后能找到原模型 → variant_of 已在 normalize 指向
    #    校验 variant_of 指向的目标存在（同主体、同平台），否则置 NULL（spec 6.2 第2条）
    con.execute(f"""
        UPDATE fact_asset AS f SET variant_of = NULL
        WHERE f.snapshot_id = '{snap}' AND f.variant_of IS NOT NULL
          AND NOT EXISTS (
            SELECT 1 FROM fact_asset g
            WHERE g.snapshot_id='{snap}' AND g.platform=f.platform
              AND g.asset_id = f.variant_of
          )
    """)

    # 2) canonical_id：同主体 + 名字小写相同（同主体同名跨平台合并，不同主体即使同名也不合并）
    con.execute(f"""
        UPDATE fact_asset AS f SET canonical_id = entity_id || ':' || lower(regexp_extract(asset_id, '/([^/]+)$', 1))
        WHERE f.snapshot_id='{snap}'
    """)

    n_canon = con.execute(
        f"SELECT count(DISTINCT canonical_id) FROM fact_asset WHERE snapshot_id='{snap}' AND variant_of IS NULL"
    ).fetchone()[0]
    n_var = con.execute(
        f"SELECT count(*) FROM fact_asset WHERE snapshot_id='{snap}' AND variant_of IS NOT NULL"
    ).fetchone()[0]
    print(f"resolve 完成：canonical {n_canon} 个（不含变体），变体 {n_var} 个")
    con.close()


if __name__ == "__main__":
    resolve()
