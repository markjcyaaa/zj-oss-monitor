# -*- coding: utf-8 -*-
"""补充采集：OpenCompass 公开榜单。

优先使用本轮已落盘的补充数据（data/supplement_2026-11-25/）；
缺失时用统一 HttpClient 重新抓官方 JSON，断点续跑：已有文件不重复下载。
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..common.http import HttpClient
from .store import ROOT, raw_dir

SUPP = ROOT / "data" / "supplement_2026-11-25"
SOURCES = {
    "official_full.json": "https://cdn.opencompass.org.cn/assets/lm/data-lm-ability_official_full.json",
    "benchmark.json": "https://cdn.opencompass.org.cn/assets/lm/data-lm-ability_benchmark.json",
    "arena_rankings.json": "https://opencompass.org.cn/gw/opencompass-be/api/v1/rank/listArenaRankings",
}


def fetch_official(snapshot_id: str, scoring: dict) -> dict:
    out = raw_dir("supplement", snapshot_id) / "benchmarks"
    out.mkdir(parents=True, exist_ok=True)
    client = HttpClient(timeout=scoring["rate_limits"].get("http_timeout_s", 20),
                        max_retries=scoring["rate_limits"].get("max_retries", 4),
                        qps=1.0)
    stats = {"ok": 0, "skip": 0, "fail": 0}
    try:
        for name, url in SOURCES.items():
            target = out / name
            if target.exists() and target.stat().st_size > 0:
                stats["skip"] += 1
                continue
            try:
                r = client.get(url)
                r.raise_for_status()
                target.write_bytes(r.content)
                # 校验 JSON 可解析，避免把错误页当成成功
                json.loads(target.read_text(encoding="utf-8"))
                stats["ok"] += 1
                print(f"  [benchmarks] {name} 下载完成")
            except Exception as e:
                stats["fail"] += 1
                print(f"  [benchmarks] {name} 失败：{e}")
    finally:
        client.close()
    return stats


def main(snapshot_id: str, scoring: dict):
    out = raw_dir("supplement", snapshot_id) / "benchmarks"
    out.mkdir(parents=True, exist_ok=True)
    # 已整理的浙江主体长表是权威输入；采集只负责刷新原始 JSON
    for name in ("benchmarks_zj.csv", "benchmarks_raw.json"):
        src = SUPP / name
        if src.exists():
            dst = out / name
            if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                shutil.copy2(src, dst)
            print(f"  [benchmarks] 使用已整理数据 {name}")
    stats = fetch_official(snapshot_id, scoring)
    print(f"  [benchmarks] 原始 JSON：新下载 {stats['ok']}，已存在 {stats['skip']}，失败 {stats['fail']}")
