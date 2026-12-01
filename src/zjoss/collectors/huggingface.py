# -*- coding: utf-8 -*-
"""Hugging Face 采集器（探测结论）：
- 列表：GET /api/models?author=&full=true&limit=1000，Link 头翻页（含 datasets/spaces 同理）
- 详情：GET /api/models/{id}?expand=[...]；downloads=近30天，downloadsAllTime=累计（P0-7）
- 衍生：filter=base_model:finetune:{id} 等（P0-6）
- 结构化评测：cardData.model-index（P0-12）
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .store import (append_jsonl, done_marker, log_fetch, make_client,
                    mark_done, raw_path)

HF_EXPAND: list | None = None  # P0-7：/api/models/{id} 默认即返回全部字段（downloads/cardData/model-index/siblings）


def _list_all(client, path: str, params: dict, snapshot_id: str, rawname: str):
    items = []
    url = path
    page = 0
    while url and page < 100:
        r = client.get(url, params=params if page == 0 else None)
        log_fetch(None, snapshot_id, "huggingface", url, r.status_code, 1,
                  "" if r.status_code == 200 else f"status={r.status_code}",
                  str(raw_path("huggingface", snapshot_id, rawname)))
        if r.status_code != 200:
            return items, r.status_code
        items.extend(r.json())
        m = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link", ""))
        url = m.group(1) if m else None
        page += 1
    return items, 200


def _derivative_count(client, model_id: str, snapshot_id: str, rel: str) -> int | None:
    items, status = _list_all(client, "/api/models",
                              {"filter": f"base_model:{rel}:{model_id}", "limit": "1000"},
                              snapshot_id, f"deriv_{model_id.replace('/', '__')}_{rel}")
    return len(items) if status == 200 else None


def collect_account(author: str, snapshot_id: str, scoring: dict, derivative_top_n: int = 30):
    client = make_client("huggingface", scoring)
    ts = datetime.now(timezone.utc).isoformat()

    for kind, path in [("models", "/api/models"), ("datasets", "/api/datasets"), ("spaces", "/api/spaces")]:
        name = f"{author}_{kind}"
        if done_marker("huggingface", snapshot_id, name):
            print(f"  [hf] {name} 已完成，跳过")
            continue
        p = raw_path("huggingface", snapshot_id, name)
        params = {"author": author, "limit": "1000"}
        if kind == "models":
            params["full"] = "true"
        items, status = _list_all(client, path, params, snapshot_id, name)
        if status != 200:
            print(f"  [hf] {name}: HTTP {status}")
            continue
        # 列表先落盘（即使后续详情失败也不丢清单）
        append_jsonl(p, [{"kind": "list", "author": author, "ts": ts, "items": items}])

        # 已落盘的详情 id（支持续跑）
        have = set()
        for rec in _read_records(p):
            if rec.get("kind") in ("detail", "derivatives") and rec.get("id"):
                have.add(rec["id"] + ("#d" if rec["kind"] == "derivatives" else ""))

        # models：逐个详情，分块追加
        if kind == "models":
            buf = []
            for i, it in enumerate(items, 1):
                mid = it.get("modelId") or it.get("id")
                if mid in have:
                    continue
                try:
                    r = client.get(f"/api/models/{mid}")
                    info = r.json() if r.status_code == 200 else {"status": r.status_code}
                    log_fetch(None, snapshot_id, "huggingface", f"/api/models/{mid}",
                              r.status_code, 1, "", str(p))
                except RuntimeError as e:
                    # 单条失败不中断整体（spec 4：写入 fetch_log，不静默跳过）
                    info = {"status": "error"}
                    log_fetch(None, snapshot_id, "huggingface", f"/api/models/{mid}",
                              0, 5, str(e)[:300], str(p))
                buf.append({"kind": "detail", "id": mid, "ts": ts, "data": info})
                if len(buf) >= 20:
                    append_jsonl(p, buf)
                    buf.clear()
                    print(f"  [hf] {author} detail {i}/{len(items)}", flush=True)
            if buf:
                append_jsonl(p, buf)

            # README 正文：详情接口不含，需单独抓 /{id}/raw/main/README.md
            # 只抓 LLM 类 + 下载量前 N 的基座，控制请求量
            llm_tasks = set(scoring.get("is_llm_tasks", []))
            need = [m.get("modelId") or m.get("id") for m in items
                    if m.get("pipeline_tag") in llm_tasks]
            top = [m.get("modelId") or m.get("id") for m in sorted(
                items, key=lambda x: x.get("downloads") or 0, reverse=True)[:derivative_top_n]]
            seen = set()
            rname = f"{author}_readmes"
            have_r = set()
            if done_marker("huggingface", snapshot_id, rname):
                for rec in _read_records(raw_path("huggingface", snapshot_id, rname)):
                    if rec.get("kind") == "readme" and rec.get("text"):
                        have_r.add(rec["id"])
            rp = raw_path("huggingface", snapshot_id, rname)
            buf = []
            todo = [mid for mid in need + top if not (mid in seen or seen.add(mid))]
            for i, mid in enumerate(todo, 1):
                if mid in have_r:
                    continue
                try:
                    r = client.get(f"/{mid}/raw/main/README.md")
                    text = r.text if r.status_code == 200 else None
                    log_fetch(None, snapshot_id, "huggingface", f"/{mid}/raw/main/README.md",
                              r.status_code, 1, "" if r.status_code == 200 else "no readme", str(rp))
                except RuntimeError as e:
                    text = None
                    log_fetch(None, snapshot_id, "huggingface", f"/{mid}/raw/main/README.md",
                              0, 5, str(e)[:200], str(rp))
                buf.append({"kind": "readme", "id": mid, "text": text})
                if len(buf) >= 20:
                    append_jsonl(rp, buf)
                    buf.clear()
                    print(f"  [hf] {author} readme {i}/{len(todo)}", flush=True)
            if buf:
                append_jsonl(rp, buf)
            if todo:
                mark_done("huggingface", snapshot_id, rname)
                print(f"  [hf] {rname}: {len(todo)}")

            # 衍生模型数：下载量前 N 的基座
            def dl(m):
                return (m.get("downloads") or 0)
            models_sorted = sorted(items, key=dl, reverse=True)[:derivative_top_n]
            buf = []
            for m in models_sorted:
                mid = m.get("modelId") or m.get("id")
                if mid + "#d" in have:
                    continue
                try:
                    counts = {rel: _derivative_count(client, mid, snapshot_id, rel)
                              for rel in ["finetune", "quantized", "adapter", "merge"]}
                except RuntimeError as e:
                    counts = {}
                    log_fetch(None, snapshot_id, "huggingface",
                              f"/api/models?filter=base_model:*:{mid}", 0, 5, str(e)[:300], str(p))
                buf.append({"kind": "derivatives", "id": mid, "ts": ts, "counts": counts})
                print(f"  [hf] derivatives {mid}: {counts}", flush=True)
            if buf:
                append_jsonl(p, buf)

        mark_done("huggingface", snapshot_id, name)
        print(f"  [hf] {name}: {len(items)}")
    client.close()


def _read_records(path):
    import json
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def main(snapshot_id: str, accounts: list[str], scoring: dict):
    n = scoring.get("collect", {}).get("derivative_top_n", 30)
    for author in accounts:
        print(f"[huggingface] {author}")
        collect_account(author, snapshot_id, scoring, derivative_top_n=n)
