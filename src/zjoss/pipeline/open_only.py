# -*- coding: utf-8 -*-
"""收口为纯开源生态监测版本：移除闭源对比池主体与无效账号，统一一位小数口径。

用法：python -m src.zjoss.pipeline.open_only
幂等：可重复执行。
"""
from __future__ import annotations

import duckdb

from ..collectors.store import ROOT, db_path
from .config_import import load_scoring

# 6 家以闭源为主、列入对比池的主体
CLOSED_POOL = ["hikvision", "dahua", "geely", "supcon", "roban", "peacebird"]


def apply_scope(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    con = duckdb.connect(str(db_path()))

    ph = ",".join("?" * len(CLOSED_POOL))
    for table in ["fact_asset", "fact_repo_health", "fact_gov", "metric_entity", "score_entity"]:
        con.execute(f"DELETE FROM {table} WHERE snapshot_id=? AND entity_id IN ({ph})", [snap] + CLOSED_POOL)

    # 闭源主体名下若有资产，其赛道标注一并清除
    con.execute(f"""DELETE FROM fact_asset_sector
        WHERE snapshot_id=? AND canonical_id NOT IN (
          SELECT DISTINCT canonical_id FROM fact_asset WHERE snapshot_id=?)""", [snap, snap])

    # 删除无效账号（无法证实为企业官方）
    con.execute("DELETE FROM dim_account WHERE status='invalid'")
    # 删除闭源主体维表记录
    con.execute(f"DELETE FROM dim_entity WHERE entity_id IN ({ph})", CLOSED_POOL)

    # 统一一位小数：得分与占比类原始值
    con.execute("""UPDATE score_entity SET score = round(score, 1)
        WHERE snapshot_id=? AND score IS NOT NULL""", [snap])
    con.execute("""UPDATE metric_entity SET score = round(score, 1)
        WHERE snapshot_id=? AND score IS NOT NULL""", [snap])
    con.execute("""UPDATE metric_entity SET raw_value = round(raw_value, 1)
        WHERE snapshot_id=? AND raw_value IS NOT NULL""", [snap])
    con.execute("""UPDATE stat_sector SET
        supply_density = round(supply_density, 4),
        permissive_share = round(permissive_share, 1),
        chip_share = round(chip_share, 1),
        safetensors_share = round(safetensors_share, 1)
        WHERE snapshot_id=?""", [snap])

    n_ent = con.execute("SELECT count(*) FROM dim_entity").fetchone()[0]
    n_acct = con.execute("SELECT count(*) FROM dim_account").fetchone()[0]
    bad_acct = con.execute("SELECT count(*) FROM dim_account WHERE status<>'verified'").fetchone()[0]
    con.close()
    print(f"收口完成：主体 {n_ent} 家、账号 {n_acct} 个（非 verified {bad_acct} 个）、"
          f"得分统一为一位小数")


if __name__ == "__main__":
    apply_scope()
