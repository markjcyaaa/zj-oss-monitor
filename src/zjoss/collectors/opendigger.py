# -*- coding: utf-8 -*-
"""OpenDigger 采集器（探测结论）：
- 地址模式 https://oss.open-digger.cn/github/{owner}/{repo}/{metric}.json
- 可用文件：openrank.json、activity.json、participants.json、contributors.json
- 键为月份（2026-10）与季度（2026Q4）混合；无 developer 级文件（指标 6 记缺失依据）
"""
from __future__ import annotations

from datetime import datetime, timezone

from .store import (append_jsonl, done_marker, log_fetch, make_client,
                    mark_done, raw_path)

METRICS = ["openrank.json", "activity.json", "participants.json", "contributors.json"]


def collect_repos(repos: list[str], snapshot_id: str, scoring: dict):
    client = make_client("opendigger", scoring)
    ts = datetime.now(timezone.utc).isoformat()
    name = "opendigger_batch"
    p = raw_path("opendigger", snapshot_id, name)
    # 增量：跳过已采过的仓库
    done_repos = set()
    if p.exists():
        import json
        for line in open(p, encoding="utf-8"):
            try:
                done_repos.add(json.loads(line)["repo"])
            except Exception:
                continue
    todo = [r for r in repos if r not in done_repos]
    if not todo:
        print("  [od] 全部已采，跳过")
        client.close()
        return
    print(f"  [od] 待采 {len(todo)} 个仓库（已完成 {len(done_repos)}）", flush=True)
    recs = []
    for i, repo in enumerate(todo, 1):
        entry = {"repo": repo, "ts": ts, "metrics": {}}
        for metric in METRICS:
            r = client.get(f"/github/{repo}/{metric}")
            log_fetch(None, snapshot_id, "opendigger", f"/github/{repo}/{metric}",
                      r.status_code, 1, "" if r.status_code == 200 else "not_found", str(p))
            entry["metrics"][metric] = r.json() if r.status_code == 200 else None
        recs.append(entry)
        if i % 10 == 0:
            append_jsonl(p, recs)
            recs.clear()
            print(f"  [od] {i}/{len(todo)}", flush=True)
    if recs:
        append_jsonl(p, recs)
    mark_done("opendigger", snapshot_id, name)
    client.close()


def main(snapshot_id: str, repos: list[str], scoring: dict):
    collect_repos(repos, snapshot_id, scoring)
