# -*- coding: utf-8 -*-
"""补充采集：HF 衍生模型（经 hf-mirror 代理，断点续跑）。

已有整理好的 data/supplement_2026-11-25/derivatives_sample.jsonl 时直接复用；
否则按 config/derivative_bases.csv 的基座清单逐基座抓取前 200 条。
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

from ..common.http import HttpClient
from .store import ROOT, raw_dir

SUPP = ROOT / "data" / "supplement_2026-11-25"
BASE_CSV = ROOT / "config" / "derivative_bases.csv"


def load_bases() -> list[dict]:
    if not BASE_CSV.exists():
        return []
    return list(csv.DictReader(open(BASE_CSV, encoding="utf-8-sig")))


def fetch_one(client: HttpClient, base_model: str) -> list[dict]:
    r = client.get("/api/models", params={
        "filter": f"base_model:{base_model}",
        "sort": "downloads", "direction": -1, "limit": 200,
    })
    r.raise_for_status()
    data = r.json()
    return data if isinstance(data, list) else []


def main(snapshot_id: str, scoring: dict):
    out = raw_dir("supplement", snapshot_id) / "derivatives"
    out.mkdir(parents=True, exist_ok=True)

    sample = SUPP / "derivatives_sample.jsonl"
    if sample.exists():
        dst = out / "derivatives_sample.jsonl"
        if not dst.exists() or dst.stat().st_size != sample.stat().st_size:
            shutil.copy2(sample, dst)
        n = sum(1 for _ in open(dst, encoding="utf-8"))
        print(f"  [derivatives] 复用已整理样本 {n} 条")
        return

    bases = [b for b in load_bases() if (b.get("is_quantized_base") or "").lower() != "true"]
    client = HttpClient(base_url="https://hf-mirror.com",
                        timeout=scoring["rate_limits"].get("http_timeout_s", 20),
                        max_retries=scoring["rate_limits"].get("max_retries", 4), qps=1.0)
    ok = skip = fail = 0
    try:
        for b in bases:
            base = b["base_model"]
            target = out / (base.replace("/", "__") + ".json")
            if target.exists() and target.stat().st_size > 0:
                skip += 1
                continue
            try:
                items = fetch_one(client, base)
                target.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
                ok += 1
                print(f"  [derivatives] {base}: {len(items)} 条")
            except Exception as e:
                fail += 1
                print(f"  [derivatives] {base} 失败：{e}")
    finally:
        client.close()
    print(f"  [derivatives] 基座抓取：成功 {ok}，已存在 {skip}，失败 {fail}")
