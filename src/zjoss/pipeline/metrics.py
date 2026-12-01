# -*- coding: utf-8 -*-
"""metrics：24 项指标（主体级，唯一评分来源，spec 7.2）。
- share：得分=占比×100（分母<3 记缺失）
- rank：开源直测池内分位×100（并列平均名次）；参比主体<5 照算但备注
- external/manual 不算分，仅入库
"""
from __future__ import annotations

import duckdb

from ..collectors.store import db_path, ROOT
from .config_import import load_scoring
from .metrics_def import METRICS


def _percentile_rank(values: dict[str, float], entity_id: str) -> tuple[float | None, int]:
    """并列取平均名次的分位（0-100）。"""
    items = sorted(values.items(), key=lambda kv: kv[1])
    n = len(items)
    ranks = []
    i = 0
    pos = {}
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][1] == items[i][1]:
            j += 1
        avg_rank = (i + j) / 2 + 1  # 1-based 平均名次
        for k in range(i, j + 1):
            pos[items[k][0]] = avg_rank
        i = j + 1
    if entity_id not in pos:
        return None, n
    return 100.0 * pos[entity_id] / n, n


def calc(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    sp = scoring.get("sample_protection", {})
    share_min = sp.get("share_min_denominator", 3)
    rank_min = sp.get("rank_min_entities", 5)
    top_n = scoring.get("collect", {}).get("derivative_top_n", 30)
    od_threshold = scoring.get("top_developer_openrank_threshold", 50)

    con = duckdb.connect(str(db_path()))
    con.execute("DELETE FROM metric_entity WHERE snapshot_id = ?", [snap])

    open_entities = [r[0] for r in con.execute(
        f"""SELECT DISTINCT a.entity_id FROM fact_asset a JOIN dim_entity e ON e.entity_id=a.entity_id
            WHERE a.snapshot_id='{snap}' AND e.pool_type LIKE '开源直测%'""").fetchall()]

    def asset_query(where_extra=""):
        return f"""
            FROM fact_asset
            WHERE snapshot_id='{snap}' AND variant_of IS NULL {where_extra}
        """

    def insert(metric_no, eid, raw, score, status, n_applicable, note=""):
        # 全站统一一位小数，保证看板与报告数值完全一致
        raw = round(raw, 1) if isinstance(raw, (int, float)) else raw
        score = round(score, 1) if isinstance(score, (int, float)) else score
        con.execute("INSERT INTO metric_entity VALUES (?,?,?,?,?,?,?,?)",
                    [snap, metric_no, eid, raw, score, status, n_applicable, note])

    def share_metric(no, ratio_fn, note=""):
        """ratio_fn(eid) -> (ratio 0-100 或 None, denominator)"""
        for eid in open_entities:
            ratio, denom = ratio_fn(eid)
            if ratio is None or denom < share_min:
                insert(no, eid, ratio, None, "missing", denom or 0,
                       note or "适用资产不足")
            else:
                insert(no, eid, ratio, ratio, "scored" if not note else "proxy", denom, note)

    # ---- 3 适配国产芯片（proxy, share）
    def m3(eid):
        num, den = con.execute(f"""
            SELECT sum(CASE WHEN chip_hit THEN 1 ELSE 0 END), count(*)
            {asset_query(f"AND entity_id='{eid}' AND is_llm_type")}""").fetchone()
        return (100.0 * num / den, den) if den else (None, 0)
    share_metric(3, m3, "proxy")

    # ---- 5 高质量数据集（scored, rank）：数据集数（跨平台同名去重）
    vals = {}
    for eid in open_entities:
        v = con.execute(f"""
            SELECT count(DISTINCT lower(regexp_extract(asset_id, '/([^/]+)$', 1)))
            {asset_query(f"AND entity_id='{eid}' AND asset_type='dataset'")}""").fetchone()[0]
        vals[eid] = float(v)
    _rank_insert(5, vals, "scored", rank_min)

    # ---- 6 尖端人才（proxy, rank）：OpenDigger 无 developer 级 → 缺失
    for eid in open_entities:
        insert(6, eid, None, None, "missing", 0, "OpenDigger 无开发者级数据（P0-9）")

    # ---- 7 大模型团队规模（proxy, rank）：近3月提交贡献者合计（fact_repo_health）
    vals = {}
    for eid in open_entities:
        v = con.execute(f"""
            SELECT sum(c) FROM (
              SELECT repo, max(contributors_3m) AS c FROM fact_repo_health
              WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND contributors_3m IS NOT NULL
              GROUP BY repo)""").fetchone()[0]
        vals[eid] = float(v) if v else None
    _rank_insert(7, vals, "proxy", rank_min)

    # ---- 10 模态覆盖度（proxy, share）
    def m10(eid):
        v = con.execute(f"""
            SELECT count(DISTINCT modality) {asset_query(f"AND entity_id='{eid}'")}""").fetchone()[0]
        return (100.0 * v / 8, 8)
    share_metric(10, m10, "proxy")

    # ---- 12 迭代活跃度（proxy, rank）：近90天新发布模型数
    vals = {}
    for eid in open_entities:
        v = con.execute(f"""
            SELECT count(*) FROM (
              SELECT DISTINCT canonical_id FROM fact_asset
              WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND asset_type='model'
                AND variant_of IS NULL AND created_at >= (
                  SELECT snapshot_ref_ts - INTERVAL 90 DAY FROM snapshot_meta WHERE snapshot_id='{snap}')
            )""").fetchone()[0]
        vals[eid] = float(v)
    _rank_insert(12, vals, "proxy", rank_min)

    # ---- 13 数据安全（proxy, share）：声明协议占比
    def m13(eid):
        num, den = con.execute(f"""
            SELECT sum(CASE WHEN license_class != 'undeclared' AND license IS NOT NULL THEN 1 ELSE 0 END), count(*)
            {asset_query(f"AND entity_id='{eid}' AND asset_type='model'")}""").fetchone()
        return (100.0 * num / den, den) if den else (None, 0)
    share_metric(13, m13, "proxy")

    # ---- 15 模型安全（proxy, share）：有权重模型中 safetensors 占比
    def m15(eid):
        num, den = con.execute(f"""
            SELECT sum(CASE WHEN has_safetensors THEN 1 ELSE 0 END), count(*)
            {asset_query(f"AND entity_id='{eid}' AND asset_type='model' AND has_weights")}""").fetchone()
        return (100.0 * num / den, den) if den else (None, 0)
    share_metric(15, m15, "proxy")

    # ---- 16 社区活跃度（scored, rank；R4 平台内分位再跨平台平均）
    vals = {}
    for eid in open_entities:
        platform_scores = []
        for plat, has_dl in [("modelscope", True), ("huggingface", True), ("github", False)]:
            likes = con.execute(f"""
                SELECT sum(likes) {asset_query(f"AND entity_id='{eid}' AND platform='{plat}'")}""").fetchone()[0]
            if likes is None:
                continue
            # 主体间分位：点赞
            all_likes = {e: (con.execute(f"""
                SELECT sum(likes) {asset_query(f"AND entity_id='{e}' AND platform='{plat}'")}""").fetchone()[0] or 0)
                for e in open_entities}
            pr_likes, _ = _percentile_rank(all_likes, eid)
            if has_dl:
                dls = {e: (con.execute(f"""
                    SELECT sum(downloads) {asset_query(f"AND entity_id='{e}' AND platform='{plat}'")}""").fetchone()[0] or 0)
                    for e in open_entities}
                pr_dl, _ = _percentile_rank(dls, eid)
                platform_scores.append((pr_likes + pr_dl) / 2 if pr_dl is not None and pr_likes is not None else None)
            else:
                platform_scores.append(pr_likes)
        ps = [p for p in platform_scores if p is not None]
        vals[eid] = sum(ps) / len(ps) if ps else None
    _rank_insert(16, vals, "scored", rank_min, raw_is_score=True)

    # ---- 17 模型代码开放（proxy, share）：前N基座 code_link_hit 占比
    # 前 N 基座：HF 上下载量前 N 且非衍生
    for eid in open_entities:
        bases = con.execute(f"""
            SELECT asset_id FROM fact_asset
            WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND platform='huggingface'
              AND asset_type='model' AND (is_derivative IS FALSE OR is_derivative IS NULL)
              AND NOT (variant_of IS NOT NULL)
            ORDER BY downloads DESC NULLS LAST LIMIT {top_n}
        """).fetchall()
        den = len(bases)
        if den:
            ids = ",".join("'" + b[0].replace("'", "''") + "'" for b in bases)
            num = con.execute(f"""
                SELECT count(DISTINCT asset_id) FILTER (WHERE code_link_hit)
                FROM fact_asset
                WHERE snapshot_id='{snap}' AND platform='huggingface' AND asset_id IN ({ids})""").fetchone()[0]
            ratio = 100.0 * num / den if den >= share_min else None
            insert(17, eid, ratio, ratio, "proxy" if ratio is not None else "missing", den,
                   "" if ratio is not None else "适用资产不足")
        else:
            insert(17, eid, None, None, "missing", 0, "无前N基座")

    # ---- 18 工具全链条（proxy, share）：入选仓库覆盖的工具类别数 ÷ 4
    def m18(eid):
        cats = con.execute(f"""
            SELECT count(DISTINCT trim(c)) FROM (
              SELECT unnest(string_split(tool_category, ',')) AS c
              FROM fact_repo_health
              WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND tool_category IS NOT NULL
            )""").fetchone()[0]
        return (100.0 * min(cats, 4) / 4, 4)
    share_metric(18, m18, "proxy")

    # ---- 19 模型开发者数量（scored, rank）：近3月参与 Issue/PR/提交的去重人数
    #     先用 OpenDigger participants（月度活跃，含 issue/PR）；缺失则用 GitHub 提交贡献者近似
    vals = {}
    status_19 = {}
    for eid in open_entities:
        p = con.execute(f"""
            SELECT sum(c) FROM (
              SELECT repo, max(participants_3m) AS c FROM fact_repo_health
              WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND participants_3m IS NOT NULL
              GROUP BY repo)""").fetchone()[0]
        if p:
            vals[eid] = float(p)
            status_19[eid] = "scored"
        else:
            c = con.execute(f"""
                SELECT sum(c) FROM (
                  SELECT repo, max(contributors_3m) AS c FROM fact_repo_health
                  WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND contributors_3m IS NOT NULL
                  GROUP BY repo)""").fetchone()[0]
            vals[eid] = float(c) if c else None
            status_19[eid] = "proxy"
    _rank_insert(19, vals, "scored", rank_min, status_override=status_19)

    # ---- 21 衍生行业模型数（scored, rank）：前N基座 derivative_count 之和
    vals = {}
    for eid in open_entities:
        v = con.execute(f"""
            SELECT sum(derivative_count) FROM (
              SELECT DISTINCT asset_id, derivative_count FROM fact_asset
              WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND platform='huggingface'
                AND asset_type='model' AND derivative_count IS NOT NULL
                AND (is_derivative IS FALSE OR is_derivative IS NULL)
                AND asset_id IN (
                  SELECT asset_id FROM fact_asset
                  WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND platform='huggingface'
                    AND (is_derivative IS FALSE OR is_derivative IS NULL)
                  ORDER BY downloads DESC NULLS LAST LIMIT {top_n}
                )
            )""").fetchone()[0]
        vals[eid] = float(v) if v else None
    _rank_insert(21, vals, "scored", rank_min)

    # ---- 22 模型使用成本（proxy, share）：前N基座有官方量化变体占比
    for eid in open_entities:
        bases = con.execute(f"""
            SELECT asset_id FROM fact_asset
            WHERE snapshot_id='{snap}' AND entity_id='{eid}' AND platform='huggingface'
              AND asset_type='model' AND (is_derivative IS FALSE OR is_derivative IS NULL)
              AND variant_of IS NULL
            ORDER BY downloads DESC NULLS LAST LIMIT {top_n}""").fetchall()
        den = len(bases)
        if den:
            ids = ",".join("'" + b[0].replace("'", "''") + "'" for b in bases)
            # 变体行的 variant_of 指向基座 asset_id
            num = con.execute(f"""
                SELECT count(DISTINCT variant_of) FROM fact_asset
                WHERE snapshot_id='{snap}' AND entity_id='{eid}'
                  AND variant_of IS NOT NULL AND variant_of IN ({ids})""").fetchone()[0]
            ratio = 100.0 * num / den if den >= share_min else None
            insert(22, eid, ratio, ratio, "proxy" if ratio is not None else "missing", den,
                   "" if ratio is not None else "适用资产不足")
        else:
            insert(22, eid, None, None, "missing", 0, "无前N基座")

    # ---- 23 模型平台能力（scored, share）：LLM 类 backends_final 均值 ÷ 3
    def m23(eid):
        avg, den = con.execute(f"""
            SELECT avg(backends_final), count(*)
            {asset_query(
                f"AND entity_id='{eid}' AND is_llm_type AND backends_final IS NOT NULL")}""").fetchone()
        if avg is None or not den:
            return (None, 0)
        return (100.0 * avg / 3, den)
    share_metric(23, m23, "")

    # ---- 24 模型插件增强（proxy, share）
    def m24(eid):
        num, den = con.execute(f"""
            SELECT sum(CASE WHEN tool_calling_hit THEN 1 ELSE 0 END), count(*)
            {asset_query(f"AND entity_id='{eid}' AND is_llm_type")}""").fetchone()
        return (100.0 * num / den, den) if den else (None, 0)
    share_metric(24, m24, "proxy")

    # ---- 1/2 manual（从 manual_metrics 带入 rank 分）
    for no in (1, 2):
        rows = con.execute(
            "SELECT entity_id, value FROM manual_metrics WHERE metric_no=?", [no]).fetchall()
        vals = {e: float(v) for e, v in rows if v is not None}
        _rank_insert(no, vals, "manual", rank_min, external_like=True)

    # ---- 8/9/11 manual：OpenCompass 公开榜单，单一来源，不计入维度得分
    bench = {}
    for no, eid, score, model in con.execute(f"""
        SELECT metric_no, entity_id, max(score), arg_max(model_name, score)
        FROM fact_benchmark
        WHERE snapshot_id='{snap}' AND is_primary AND metric_no IN (8,9,11)
        GROUP BY metric_no, entity_id""").fetchall():
        bench[(no, eid)] = (score, model)
    for no, label in [(8, "语言能力"), (9, "推理能力"), (11, "生成能力")]:
        for eid in open_entities:
            if (no, eid) in bench:
                score, model = bench[(no, eid)]
                note = f"{model}；OpenCompass 能力维度分；单一来源；参考项，不计入维度得分"
                if no == 11:
                    note += "；代理口径：代码生成"
                insert(no, eid, score, None, "manual", 1, note)
            else:
                insert(no, eid, None, None, "manual", 0, "榜单未收录；参考项，不计入维度得分")

    # ---- 4/20 external（fact_gov 带入）
    for no in (4, 20):
        rows = con.execute(f"""
            SELECT entity_id, sum(value) FROM fact_gov
            WHERE snapshot_id='{snap}' AND metric_no={no} AND entity_id IS NOT NULL
            GROUP BY entity_id""").fetchall()
        for eid, v in rows:
            insert(no, eid, float(v), None, "external", 0, "政务外挂数据，不计入维度得分")
        have = {e for e, _ in rows}
        for eid in open_entities:
            if eid not in have:
                insert(no, eid, None, None, "missing", 0, "暂无政务外挂数据")

    # ---- 14 内容安全：浙江省备案/登记清单，external，不计入维度得分
    rows = con.execute(f"""
        SELECT entity_id, count(*) FROM fact_gov
        WHERE snapshot_id='{snap}' AND metric_no=14 AND entity_id IS NOT NULL
          AND entity_id NOT IN ('alibaba_group_other')
        GROUP BY entity_id""").fetchall()
    have = {e for e, _ in rows}
    for eid, v in rows:
        insert(14, eid, float(v), None, "external", 0,
               "浙江省生成式AI备案/登记公告；参考项，不计入维度得分")
    for eid in open_entities:
        if eid not in have:
            insert(14, eid, None, None, "external", 0,
                   "未在浙江清单中匹配到；参考项，不计入维度得分")

    con.close()
    print("24 项指标测算完成")


def _rank_insert(no, vals: dict, status: str, rank_min: int, external_like=False,
                 raw_is_score=False, status_override: dict | None = None):
    """rank 标度：开源直测池内分位。external_like 时不算分。"""
    from ..collectors.store import ROOT
    con = duckdb.connect(str(db_path()))
    scoring = load_scoring()
    snap = scoring["snapshot"]["id"]
    for eid, raw in vals.items():
        if raw is None:
            con.execute("INSERT INTO metric_entity VALUES (?,?,?,?,?,?,?,?)",
                        [snap, no, eid, None, None, "missing", 0, "无数据"])
            continue
        known = {e: v for e, v in vals.items() if v is not None}
        pr, n = _percentile_rank(known, eid)
        if pr is not None:
            pr = round(pr, 1)
        note = "参比主体不足 5 个" if n < rank_min else ""
        if external_like:
            con.execute("INSERT INTO metric_entity VALUES (?,?,?,?,?,?,?,?)",
                        [snap, no, eid, round(raw, 1), None, "manual", n,
                         (note + " 人工填报，不计入维度得分").strip()])
        else:
            st = (status_override or {}).get(eid, status)
            if no == 19 and st == "proxy":
                note = (note + " 用 GitHub 提交贡献者近似").strip()
            con.execute("INSERT INTO metric_entity VALUES (?,?,?,?,?,?,?,?)",
                        [snap, no, eid, raw, pr, st, n, note])
    # 没有任何值的 open 主体记 missing
    open_entities = [r[0] for r in con.execute(f"""
        SELECT DISTINCT a.entity_id FROM fact_asset a JOIN dim_entity e ON e.entity_id=a.entity_id
        WHERE a.snapshot_id='{snap}' AND e.pool_type LIKE '开源直测%'""").fetchall()]
    for eid in open_entities:
        if eid not in vals:
            con.execute("INSERT INTO metric_entity VALUES (?,?,?,?,?,?,?,?)",
                        [snap, no, eid, None, None, "missing", 0, "无数据"])
    con.close()


if __name__ == "__main__":
    calc()
