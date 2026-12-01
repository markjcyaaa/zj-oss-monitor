# -*- coding: utf-8 -*-
"""账号核验导入（spec 6.1）：读 config/account_verification.csv（人工结论）→ dim_account。
只有 status=verified 的账号才参与采集。
"""
from __future__ import annotations

import csv
from datetime import datetime

import duckdb

from ..collectors.store import ROOT, db_path


def import_verification():
    p = ROOT / "config" / "account_verification.csv"
    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    con = duckdb.connect(str(db_path()))
    n_v = n_i = 0
    for r in rows:
        status = (r.get("status") or "").strip()
        if status not in ("verified", "invalid", "unverified"):
            continue
        verified_at = r.get("verified_at") or datetime.now().strftime("%Y-%m-%d")
        con.execute("""UPDATE dim_account SET status=?, evidence_type=?, evidence_url=?,
                       verified_by=?, verified_at=?
                       WHERE platform=? AND account_id=?""",
                    [status, "official_release", (r.get("verdict_reason") or "")[:200],
                     r.get("verified_by") or "人工确认",
                     datetime.fromisoformat(verified_at),
                     r["platform"], r["account_id"]])
        if status == "verified":
            n_v += 1
        elif status == "invalid":
            n_i += 1
    # 未出现在确认表里的账号保持 unverified
    con.close()
    print(f"账号核验导入完成：verified {n_v} 个，invalid {n_i} 个")


if __name__ == "__main__":
    import_verification()
