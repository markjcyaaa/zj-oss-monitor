# -*- coding: utf-8 -*-
"""命令行入口。用法：
python -m src.zjoss.cli init
python -m src.zjoss.cli probe
python -m src.zjoss.cli collect --platform ms,hf,gh [--test]   # --test 只采 3 个基准主体
python -m src.zjoss.cli collect-supp [--task benchmarks,derivatives,domestic,gov]
python -m src.zjoss.cli build
python -m src.zjoss.cli export-static
python -m src.zjoss.cli review-export / review-import --file path
python -m src.zjoss.cli qa
python -m src.zjoss.cli archive / restore / serve
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime, timezone

from .common.http import HttpClient  # noqa: F401 确保依赖
from .pipeline import config_import

BENCHMARK_ENTITIES = ["alibaba_qwen", "deepseek", "antgroup"]


def get_verified_accounts(entity_ids=None):
    from .collectors.store import open_db
    con = open_db()
    q = """SELECT entity_id, platform, account_id FROM dim_account
           WHERE status='verified'"""
    args = []
    if entity_ids:
        q += f" AND entity_id IN ({','.join('?' * len(entity_ids))})"
        args = entity_ids
    rows = con.execute(q, args).fetchall()
    con.close()
    return rows


def cmd_collect(args):
    scoring = config_import.load_scoring()
    snap = scoring["snapshot"]["id"]
    platforms = set((args.platform or "ms,hf,gh,od").split(","))
    if args.test:
        entity_ids = BENCHMARK_ENTITIES
        print(f"== 测试模式：只采基准主体 {entity_ids} ==")
    else:
        entity_ids = None

    accounts = get_verified_accounts(entity_ids)
    if not accounts and not args.test:
        print("没有 status='verified' 的账号。请先人工确认 reports/account_evidence.csv，"
              "执行 review-import 后再采集。")
        sys.exit(1)
    if args.test and not accounts:
        # 测试模式：直接用基准主体的账号（状态未核验，仅用于 Phase 2 验收）
        from .collectors.store import open_db
        con = open_db()
        marks = ",".join("?" * len(entity_ids))
        accounts = con.execute(
            f"SELECT entity_id, platform, account_id FROM dim_account WHERE entity_id IN ({marks})",
            entity_ids).fetchall()
        con.close()

    by_platform = {}
    for eid, plat, acct in accounts:
        by_platform.setdefault(plat, set()).add(acct)
    # 收集 OpenDigger 目标仓库：GitHub star>=50 的仓库在 build 阶段才知道；
    # 这里先用已知种子仓库（scoring.yaml 可配），build 后补充采集。
    od_repos = scoring.get("collect", {}).get("seed_repos") or []
    if args.test:
        od_repos = ["QwenLM/Qwen2.5", "QwenLM/Qwen3", "deepseek-ai/DeepSeek-R1",
                    "deepseek-ai/DeepSeek-V3", "inclusionAI/Ling", "inclusionAI/AReaL"]

    start = datetime.now(timezone.utc)
    if "ms" in platforms:
        from .collectors import modelscope
        modelscope.main(snap, sorted(by_platform.get("modelscope", [])), scoring)
    if "hf" in platforms:
        from .collectors import huggingface
        huggingface.main(snap, sorted(by_platform.get("huggingface", [])), scoring)
    if "gh" in platforms:
        from .collectors import github
        github.main(snap, sorted(by_platform.get("github", [])), scoring)
    if "od" in platforms and od_repos:
        from .collectors import opendigger
        opendigger.main(snap, od_repos, scoring)
    print(f"采集完成 {start:%H:%M} -> {datetime.now(timezone.utc):%H:%M} UTC")


def cmd_collect_supp(args):
    scoring = config_import.load_scoring()
    snap = scoring["snapshot"]["id"]
    tasks = set((args.task or "benchmarks,derivatives,domestic,gov").split(","))
    if "benchmarks" in tasks:
        from .collectors import benchmarks
        benchmarks.main(snap, scoring)
    if "derivatives" in tasks:
        from .collectors import derivatives
        derivatives.main(snap, scoring)
    if "domestic" in tasks:
        from .collectors import domestic
        domestic.main(snap, scoring)
    if "gov" in tasks:
        # 备案公告是 playwright 长任务；已有原始件时只重建索引
        subprocess.run([sys.executable, "-m", "src.zjoss.collectors.gov_filings",
                        "--rebuild-index"], check=False)
    print("补充采集完成")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["init", "probe", "collect", "collect-supp", "build",
                                        "export-static", "qa",
                                        "archive", "restore", "serve",
                                        "review-export", "review-import", "gov-import",
                                        "verify-accounts"])
    ap.add_argument("--platform", default="")
    ap.add_argument("--task", default="")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--file", default="")
    ns = ap.parse_args()
    if ns.command == "init":
        config_import.main()
    elif ns.command == "probe":
        from . import probe
        probe.main()
    elif ns.command == "collect":
        cmd_collect(ns)
    elif ns.command == "collect-supp":
        cmd_collect_supp(ns)
    elif ns.command == "build":
        from .pipeline.build import main as build_main
        build_main()
    elif ns.command == "export-static":
        from .export_static import main as export_main
        export_main()
    elif ns.command == "review-export":
        from .pipeline.classify import export_review
        export_review()
    elif ns.command == "review-import":
        from .pipeline.classify import import_review
        import_review(ns.file)
    elif ns.command == "qa":
        from .pipeline.qa import run_qa
        run_qa()
    elif ns.command == "archive":
        from .pipeline.archive import archive
        archive()
    elif ns.command == "restore":
        from .pipeline.archive import restore as restore_main
        restore_main()
    elif ns.command == "serve":
        import uvicorn
        uvicorn.run("src.zjoss.api.main:app", host="127.0.0.1", port=8000)
    elif ns.command == "gov-import":
        from .collectors.gov_loader import load_gov, load_manual
        load_gov()
        load_manual()
    elif ns.command == "verify-accounts":
        from .pipeline.account_verify import import_verification
        import_verification()


if __name__ == "__main__":
    main()
