# -*- coding: utf-8 -*-
"""补充采集：魔搭创空间与 Gitee 组织仓库。

魔搭：/openapi/v1/studios?owner=&page_number=&page_size=50，逐账号抓完并核对总数。
Gitee：组织页有 400 条展示上限，本轮沿用已落盘的 gitee_repos.jsonl（含证据链接）；
      没有本地文件时不伪造数据，只提示需要人工补采。
"""
from __future__ import annotations

import csv
import json
import shutil

import duckdb

from ..common.http import HttpClient
from .store import ROOT, raw_dir

SUPP = ROOT / "data" / "supplement_2026-11-25"


def _copy_if_needed(src, dst):
    if src.exists() and (not dst.exists() or dst.stat().st_size != src.stat().st_size):
        shutil.copy2(src, dst)


def fetch_studios(snapshot_id: str, scoring: dict) -> list[dict]:
    con = duckdb.connect(str(ROOT / "data" / "zj_oss.duckdb"), read_only=True)
    accounts = con.execute("""
        SELECT entity_id, account_id, account_id FROM dim_account
        WHERE platform='modelscope' AND status='verified' ORDER BY account_id""").fetchall()
    con.close()
    out = raw_dir("supplement", snapshot_id) / "domestic"
    out.mkdir(parents=True, exist_ok=True)
    client = HttpClient(base_url="https://modelscope.cn",
                        timeout=scoring["rate_limits"].get("http_timeout_s", 20),
                        max_retries=scoring["rate_limits"].get("max_retries", 4),
                        qps=scoring["rate_limits"].get("modelscope_qps", 1.0))
    records, stats = [], {}
    try:
        for _, account, _ in accounts:
            items, page, total = [], 1, 0
            while page <= 60:
                r = client.get("/openapi/v1/studios", params={
                    "owner": account, "page_number": page, "page_size": 50})
                if r.status_code != 200:
                    break
                d = r.json().get("data") or {}
                batch = d.get("studios") or []
                total = d.get("total_count", total)
                items.extend(batch)
                if len(batch) < 50:
                    break
                page += 1
            stats[account] = {"collected": len(items), "total": total}
            for it in items:
                sid = it.get("id") or it.get("studioId")
                records.append({
                    "snapshot_date": "2026-11-30", "account_id": account,
                    "studio_id": sid, "repo_name": sid.split("/")[-1] if sid else None,
                    "display_name": it.get("name") or it.get("displayName"),
                    "owner": account, "likes": it.get("stars") or it.get("likes"),
                    "view_count": it.get("viewCount"), "tags": it.get("tags") or [],
                    "category": it.get("category"), "sdk_type": it.get("sdkType"),
                    "status": it.get("status"), "visibility": it.get("visibility"),
                    "created_at": it.get("createdAt"), "last_modified": it.get("lastModified"),
                    "license": it.get("license"),
                    "source_url": f"https://modelscope.cn/studios/{sid}" if sid else None,
                })
    finally:
        client.close()
    with open(out / "ms_studios.jsonl", "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"  [domestic] 魔搭创空间 {len(records)} 条；账号核对：{stats}")
    return records


def main(snapshot_id: str, scoring: dict):
    out = raw_dir("supplement", snapshot_id) / "domestic"
    out.mkdir(parents=True, exist_ok=True)
    ms = SUPP / "ms_studios.jsonl"
    gi = SUPP / "gitee_repos.jsonl"
    if ms.exists():
        _copy_if_needed(ms, out / "ms_studios.jsonl")
        n = sum(1 for _ in open(out / "ms_studios.jsonl", encoding="utf-8"))
        print(f"  [domestic] 复用魔搭创空间样本 {n} 条")
    else:
        fetch_studios(snapshot_id, scoring)
    if gi.exists():
        _copy_if_needed(gi, out / "gitee_repos.jsonl")
        n = sum(1 for _ in open(out / "gitee_repos.jsonl", encoding="utf-8"))
        print(f"  [domestic] 复用 Gitee 仓库样本 {n} 条")
    else:
        print("  [domestic] 缺少 gitee_repos.jsonl，Gitee 侧保持未采集（不补零）")
    # 覆盖汇总表（若存在）
    _copy_if_needed(SUPP / "domestic_platforms.csv", out / "domestic_platforms.csv")
