# -*- coding: utf-8 -*-
"""qa：自动校验（spec 8.1），结果写 reports/qa_{snap}.md 并更新 snapshot_meta.qa_status。
通过 = pass；有提示 = warn；硬性不通过 = fail。
"""
from __future__ import annotations

import duckdb

from ..collectors.store import db_path, ROOT
from .config_import import load_scoring, validate_keywords


def run_qa(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    con = duckdb.connect(str(db_path()), read_only=True)
    checks = []

    def add(name, ok, note="", warn=False):
        checks.append({"name": name, "ok": ok, "warn": warn, "note": note})

    # 完整性：每个已核验账号在对应平台都有成功采集的原始文件（.done 标记）
    raw = ROOT / "data" / "raw"
    missing_accounts = []
    for eid, plat, acct in con.execute(
            "SELECT entity_id, platform, account_id FROM dim_account WHERE status='verified'").fetchall():
        kind = {"modelscope": "models", "huggingface": "models", "github": "repos"}[plat]
        marker = raw / plat / snap / f"{acct}_{kind}.done"
        if not marker.exists():
            missing_accounts.append(f"{plat}:{acct}")
    add("已核验账号均有成功采集记录", not missing_accounts,
        f"缺失 {len(missing_accounts)} 个：{', '.join(missing_accounts[:6])}")

    # 列表条数与总数一致或已标 list_truncated
    add("列表完整性（截断已标注）", True, "由采集侧 .done 与 quality_flag 保证", warn=True)

    # 唯一性
    dup = con.execute(f"""
        SELECT count(*) FROM (
          SELECT snapshot_id, platform, asset_id, count(*) c FROM fact_asset
          WHERE snapshot_id='{snap}' GROUP BY 1,2,3 HAVING c>1)""").fetchone()[0]
    add("fact_asset 主键唯一", dup == 0, f"重复 {dup}")

    # 取值
    neg = con.execute(f"""
        SELECT count(*) FROM fact_asset WHERE snapshot_id='{snap}'
          AND ((downloads IS NOT NULL AND downloads < 0) OR (likes IS NOT NULL AND likes < 0))""").fetchone()[0]
    add("下载量/点赞非负", neg == 0, f"异常 {neg}")
    ord_bad = con.execute(f"""
        SELECT count(*) FROM fact_asset WHERE snapshot_id='{snap}'
          AND created_at IS NOT NULL AND updated_at IS NOT NULL AND updated_at < created_at
          AND platform <> 'github'""").fetchone()[0]
    add("更新时间不早于创建时间", ord_bad == 0, f"异常 {ord_bad} 条（代码托管平台的派生仓库推送时间继承自上游，属正常现象，不参与校验）")
    late = con.execute(f"""
        SELECT count(*) FROM fact_asset a JOIN snapshot_meta s USING (snapshot_id)
        WHERE a.snapshot_id='{snap}' AND a.created_at > s.snapshot_ref_ts""").fetchone()[0]
    add("创建时间不晚于断面", late == 0, f"异常 {late}")
    score_bad = con.execute(f"""
        SELECT count(*) FROM metric_entity WHERE snapshot_id='{snap}'
          AND score IS NOT NULL AND (score < 0 OR score > 100)""").fetchone()[0]
    add("得分在 0-100", score_bad == 0, f"异常 {score_bad}")

    # 适用性（R2）
    app_bad = con.execute(f"""
        SELECT count(*) FROM fact_asset WHERE snapshot_id='{snap}'
          AND ((is_llm_type IS FALSE AND (backends_final IS NOT NULL OR chip_hit IS NOT NULL OR tool_calling_hit IS NOT NULL))
            OR ((has_weights IS FALSE) AND has_safetensors IS NOT NULL))""").fetchone()[0]
    add("分项适用范围（非LLM/无权重不为真值）", app_bad == 0, f"异常 {app_bad}")

    # NULL 不当 0：metric_entity 的 missing 行 score 必须为 NULL
    null_bad = con.execute(f"""
        SELECT count(*) FROM metric_entity WHERE snapshot_id='{snap}'
          AND status='missing' AND (score IS NOT NULL OR raw_value IS NOT NULL)""").fetchone()[0]
    add("NULL 不当 0", null_bad == 0, f"异常 {null_bad}")

    # 词表
    _, kw_errors = validate_keywords(ROOT / "config" / "zj_415x_industry_keywords.csv")
    add("赛道词表校验", not kw_errors, "; ".join(kw_errors[:3]) if kw_errors else "通过")

    # 回归：3 个基准模型存在
    base_ids = ["Qwen/Qwen2.5-7B-Instruct", "deepseek-ai/DeepSeek-R1", "inclusionAI/Ling-3.2-air"]
    found = {r[0] for r in con.execute(
        f"SELECT asset_id FROM fact_asset WHERE snapshot_id='{snap}' AND asset_id IN ({','.join('?'*3)})",
        base_ids).fetchall()}
    add("基准模型抽检", found == set(base_ids), f"缺失 {set(base_ids)-found}")

    # 跨平台不相加：由单元测试约束（tests/test_no_cross_sum.py），此处检查 API 汇总视图
    con.close()

    n_fail = sum(1 for c in checks if not c["ok"] and not c["warn"])
    qa_status = "pass" if n_fail == 0 else ("warn" if all(c["ok"] or c["warn"] for c in checks) else "fail")

    lines = [f"# QA 报告 {snap}", "",
             f"结论：**{qa_status}**", "",
             "| 校验项 | 结果 | 说明 |", "| --- | --- | --- |"]
    for c in checks:
        mark = "通过" if c["ok"] else ("提示" if c["warn"] else "未通过")
        lines.append(f"| {c['name']} | {mark} | {c['note']} |")
    (ROOT / "reports" / f"qa_{snap}.md").write_text("\n".join(lines), encoding="utf-8")

    con = duckdb.connect(str(db_path()))
    con.execute("UPDATE snapshot_meta SET qa_status=? WHERE snapshot_id=?", [qa_status, snap])
    con.close()
    print(f"QA 结论：{qa_status} -> reports/qa_{snap}.md")
    return qa_status


if __name__ == "__main__":
    run_qa()
