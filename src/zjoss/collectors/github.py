# -*- coding: utf-8 -*-
"""GitHub 采集器：
- 组织公开仓库（分页100）；Star≥阈值(默认50)的仓库取 README
- 仓库基础：stars/forks/last_push/license/topics/description
- 贡献者数（近3月近似：commits since + contributors 接口）
- GitHub 网络有间歇性干扰，依赖 HttpClient 重试（指数退避 + 连接重建）。
"""
from __future__ import annotations

import base64
import re
from datetime import datetime, timedelta, timezone

import httpx

from .store import (append_jsonl, done_marker, log_fetch, make_client,
                    mark_done, raw_path)


def _list_org_repos(client, org: str, snapshot_id: str):
    repos = []
    page = 1
    while True:
        r = client.get(f"/orgs/{org}/repos", params={"per_page": 100, "page": page})
        log_fetch(None, snapshot_id, "github", f"/orgs/{org}/repos page={page}",
                  r.status_code, 1, "" if r.status_code == 200 else f"status={r.status_code}", "")
        if r.status_code == 404:
            # 可能是 user 而非 org
            r2 = client.get(f"/users/{org}/repos", params={"per_page": 100, "page": page, "type": "owner"})
            log_fetch(None, snapshot_id, "github", f"/users/{org}/repos page={page}", r2.status_code, 1, "", "")
            if r2.status_code != 200:
                return repos, r2.status_code
            r = r2
        elif r.status_code != 200:
            return repos, r.status_code
        batch = r.json()
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos, 200


def _repo_detail(client, full_name: str, snapshot_id: str, since_iso: str):
    """README + 近3月提交贡献者。"""
    out = {}
    r = client.get(f"/repos/{full_name}/readme",
                   headers={"Accept": "application/vnd.github.raw+json"})
    log_fetch(None, snapshot_id, "github", f"/repos/{full_name}/readme", r.status_code, 1, "", "")
    if r.status_code == 200:
        out["readme"] = r.text[:20000]
    contributors = None
    try:
        r = client.get(f"/repos/{full_name}/commits",
                       params={"since": since_iso, "per_page": 100, "page": 1})
        log_fetch(None, snapshot_id, "github", f"/repos/{full_name}/commits?since", r.status_code, 1, "", "")
        if r.status_code == 200:
            logins = set()
            for c in r.json():
                a = ((c.get("author") or {}).get("login"))
                if a:
                    logins.add(a)
                else:
                    nm = ((c.get("commit") or {}).get("author") or {}).get("email")
                    if nm:
                        logins.add("email:" + nm)
            contributors = len(logins)
    except httpx.TransportError:
        pass
    out["contributors_3m"] = contributors
    return out


def collect_account(org: str, snapshot_id: str, scoring: dict):
    client = make_client("github", scoring)
    ts = datetime.now(timezone.utc).isoformat()
    star_min = scoring.get("collect", {}).get("repo_star_min", 50)

    ref = datetime.fromisoformat(scoring["snapshot"]["ref_ts"])
    since_iso = (ref - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")

    name = f"{org}_repos"
    if done_marker("github", snapshot_id, name):
        print(f"  [gh] {name} 已完成，跳过")
        client.close()
        return
    p = raw_path("github", snapshot_id, name)
    repos, status = _list_org_repos(client, org, snapshot_id)
    if status != 200:
        print(f"  [gh] {org}: HTTP {status}")
        mark_done("github", snapshot_id, name)  # 标记避免死循环重试；质量页可见 fetch_log
        append_jsonl(p, [{"kind": "error", "org": org, "status": status, "ts": ts}])
        client.close()
        return

    recs = [{"kind": "list", "org": org, "ts": ts, "items": [
        {k: r_.get(k) for k in ["full_name", "stargazers_count", "forks_count", "pushed_at",
                                "created_at", "updated_at", "license", "topics", "description",
                                "language", "archived"]} for r_ in repos]}]
    for r_ in repos:
        if (r_.get("stargazers_count") or 0) >= star_min:
            d = _repo_detail(client, r_["full_name"], snapshot_id, since_iso)
            recs.append({"kind": "detail", "full_name": r_["full_name"], "ts": ts, **d})
            print(f"  [gh] detail {r_['full_name']} (stars={r_.get('stargazers_count')}, c3m={d.get('contributors_3m')})")
    append_jsonl(p, recs)
    mark_done("github", snapshot_id, name)
    print(f"  [gh] {org}: {len(repos)} repos")
    client.close()


def main(snapshot_id: str, accounts: list[str], scoring: dict):
    for org in accounts:
        print(f"[github] {org}")
        collect_account(org, snapshot_id, scoring)
