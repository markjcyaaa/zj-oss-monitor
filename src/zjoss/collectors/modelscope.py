# -*- coding: utf-8 -*-
"""魔搭采集器（探测结论）：
- 列模型/数据集：GET /openapi/v1/models|datasets?owner=&page_number=&page_size=50（上限 page*50≤3000）
- 详情：GET /api/v1/models/{owner}/{name}，含 ReadMeContent/BackendSupport/ModelInfos 等
- 探测未触发限流（0.05s 间隔），仍保守限速。
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from .store import (append_jsonl, done_marker, log_fetch, make_client,
                    mark_done, raw_path)

PAGE_SIZE = 50
MAX_PAGE = 60  # page*page_size<=3000


def _list_all(client, kind: str, owner: str):
    """kind: models | datasets。返回 (items, total, truncated)。"""
    items, total, page = [], 0, 1
    truncated = False
    while True:
        if page > MAX_PAGE:
            truncated = True
            break
        r = client.get(f"/openapi/v1/{kind}",
                       params={"owner": owner, "page_number": page, "page_size": PAGE_SIZE})
        if r.status_code != 200:
            return items, total, truncated, r.status_code
        d = r.json().get("data") or {}
        batch = d.get(kind, [])
        total = d.get("total_count", total)
        items.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        page += 1
    return items, total, truncated, 200


def collect_account(owner: str, snapshot_id: str, scoring: dict):
    """采集一个魔搭账号：列表 + 逐个详情。原始响应落盘。"""
    client = make_client("modelscope", scoring)
    ts = datetime.now(timezone.utc).isoformat()

    for kind in ["models", "datasets"]:
        name = f"{owner}_{kind}"
        if done_marker("modelscope", snapshot_id, name):
            print(f"  [ms] {name} 已完成，跳过")
            continue
        p = raw_path("modelscope", snapshot_id, name)
        items, total, truncated, status = _list_all(client, kind, owner)
        log_fetch(None, snapshot_id, "modelscope",
                  f"/openapi/v1/{kind}?owner={owner}", status, 1,
                  "" if status == 200 else f"status={status}", str(p))
        if status != 200:
            continue
        recs = [{"kind": "list", "owner": owner, "total_count": total,
                 "truncated": truncated, "ts": ts, "items": items}]
        # 详情
        for it in items:
            iid = it.get("id", "")
            r = client.get(f"/api/v1/models/{iid}")
            detail = None
            if r.status_code == 200:
                detail = r.json().get("Data")
            log_fetch(None, snapshot_id, "modelscope", f"/api/v1/models/{iid}",
                      r.status_code, 1, "" if r.status_code == 200 else f"status={r.status_code}",
                      str(p))
            recs.append({"kind": "detail", "id": iid, "ts": ts,
                         "status": r.status_code, "data": detail})
        append_jsonl(p, recs)
        mark_done("modelscope", snapshot_id, name)
        flag = " (truncated!)" if truncated else ""
        print(f"  [ms] {name}: {len(items)}/{total}{flag}")
    client.close()


def main(snapshot_id: str, accounts: list[str], scoring: dict):
    for owner in accounts:
        print(f"[modelscope] {owner}")
        collect_account(owner, snapshot_id, scoring)
