# -*- coding: utf-8 -*-
"""政务外挂导入（spec 5.5）：config/gov_external/*.csv → fact_gov。
来源链接与截至日期必填，缺则拒绝入库。
"""
from __future__ import annotations

import csv
from pathlib import Path

import duckdb

from ..collectors.store import ROOT, db_path
from ..pipeline.config_import import load_scoring

REQUIRED = {"metric_no", "entity_id", "sector_id", "value", "unit",
            "source_name", "source_url", "as_of"}


def load_gov(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    gov_dir = ROOT / "config" / "gov_external"
    con = duckdb.connect(str(db_path()))
    n_total = 0
    for f in sorted(gov_dir.glob("*.csv")):
        reader = csv.DictReader(open(f, encoding="utf-8-sig"))
        missing_cols = REQUIRED - set(reader.fieldnames or [])
        if missing_cols:
            raise ValueError(f"{f.name} 缺列: {missing_cols}")
        rows = []
        for i, r in enumerate(reader, 2):
            if not r.get("source_url") or not r.get("as_of"):
                raise ValueError(f"{f.name} 第{i}行：source_url 与 as_of 必填（缺则拒绝入库）")
            rows.append([snap, int(r["metric_no"]), r["entity_id"], r["sector_id"] or None,
                         float(r["value"] or 0), r["unit"] or None, r["source_name"],
                         r["source_url"], r["as_of"]])
        con.execute(f"DELETE FROM fact_gov WHERE snapshot_id='{snap}' AND metric_no IN "
                    f"({','.join(str(int(x[1])) for x in rows)})")
        con.executemany("INSERT INTO fact_gov VALUES (?,?,?,?,?,?,?,?,?)", rows)
        print(f"  {f.name}: {len(rows)} 条")
        n_total += len(rows)
    con.close()
    print(f"政务外挂数据导入完成：{n_total} 条")


def load_manual(snapshot_id: str | None = None):
    """人工填报：config/manual_metrics.csv → manual_metrics。basis 必填。"""
    snap = (snapshot_id or load_scoring()["snapshot"]["id"])
    p = ROOT / "config" / "manual_metrics.csv"
    con = duckdb.connect(str(db_path()))
    con.execute("DELETE FROM manual_metrics")
    if p.exists():
        for i, r in enumerate(csv.DictReader(open(p, encoding="utf-8-sig")), 2):
            mno = (r.get("metric_no") or "").strip()
            if not mno or not mno.isdigit():
                continue  # 跳过 # 注释行与空行
            if not (r.get("basis") or "").strip():
                raise ValueError(f"manual_metrics.csv 第{i}行：basis 必填")
            con.execute("INSERT INTO manual_metrics VALUES (?,?,?,?,?,?)",
                        [int(mno), r["entity_id"], float(r["value"]),
                         r["basis"], r.get("filled_by", ""), r.get("filled_at", "")])
    con.close()
    print("人工填报导入完成")


if __name__ == "__main__":
    load_gov()
    load_manual()
