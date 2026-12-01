# -*- coding: utf-8 -*-
"""采集通用：原始层落盘（JSONL，只增不改）、fetch_log、断点续跑。"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ..common.http import HttpClient

ROOT = Path(__file__).resolve().parents[3]


def db_path() -> Path:
    """build 阶段写副本（环境变量 ZJOSS_DB），其余阶段读写正式库。"""
    import os
    return Path(os.environ.get("ZJOSS_DB") or (ROOT / "data" / "zj_oss.duckdb"))


def raw_dir(platform: str, snapshot_id: str) -> Path:
    d = ROOT / "data" / "raw" / platform / snapshot_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def raw_path(platform: str, snapshot_id: str, name: str) -> Path:
    return raw_dir(platform, snapshot_id) / f"{name}.jsonl"


def done_marker(platform: str, snapshot_id: str, name: str) -> bool:
    """断点续跑：已写 .done 的跳过。"""
    return (raw_dir(platform, snapshot_id) / f"{name}.done").exists()


def mark_done(platform: str, snapshot_id: str, name: str):
    (raw_dir(platform, snapshot_id) / f"{name}.done").write_text(
        datetime.now(timezone.utc).isoformat(), encoding="utf-8")


def append_jsonl(path: Path, records):
    """原始层只增不改：追加写入。"""
    with open(path, "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")


def log_fetch(con, snapshot_id: str, platform: str,
              url: str, status: int, attempts: int, error: str, raw_p: str = ""):
    """采集日志写 JSONL sidecar（避免长时间占用 DuckDB 写锁），build 阶段入库。"""
    p = raw_dir(platform, snapshot_id) / "fetch_log.jsonl"
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "snapshot_id": snapshot_id, "platform": platform, "url": url,
            "method": "GET", "http_status": status, "attempts": attempts,
            "error": error, "ts": datetime.now(timezone.utc).isoformat(),
            "raw_path": raw_p}) + "\n")


def open_db():
    return duckdb.connect(str(ROOT / "data" / "zj_oss.duckdb"))


def make_client(platform: str, scoring: dict) -> HttpClient:
    base = {"modelscope": "https://modelscope.cn",
            "huggingface": "https://huggingface.co",
            "github": "https://api.github.com",
            "opendigger": "https://oss.open-digger.cn"}[platform]
    qps = scoring["rate_limits"].get(f"{platform}_qps", 1.0)
    headers = {}
    if platform == "github":
        token = _github_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
            qps = max(qps, scoring["rate_limits"].get("github_token_qps", 2.0))
        else:
            print("  [warn] 未配置 GitHub Token，匿名额度 60 次/小时")
    if platform == "huggingface":
        tok = _secret("HF_TOKEN")
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
    return HttpClient(base_url=base, qps=qps,
                      timeout=scoring["rate_limits"].get("http_timeout_s", 20),
                      max_retries=scoring["rate_limits"].get("max_retries", 4),
                      headers=headers)


def _secret(key: str) -> str | None:
    """从 config/secrets.yaml 或环境变量读密钥（secrets.yaml 不入版本库）。"""
    import os
    v = os.environ.get(key) or os.environ.get(f"ZJOSS_{key}")
    if v:
        return v.strip()
    p = ROOT / "config" / "secrets.yaml"
    if p.exists():
        import yaml
        try:
            d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            v = d.get(key)
            return str(v).strip() if v else None
        except Exception:
            return None
    return None


def _github_token() -> str | None:
    return _secret("GITHUB_TOKEN")
