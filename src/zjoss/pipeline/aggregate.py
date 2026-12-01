# -*- coding: utf-8 -*-
"""aggregate：
1. fact_repo_health：OpenDigger(openrank/activity/participants/contributors) + GitHub 基础 + 工具类别
2. score_entity：三维度得分（只取 scored/proxy，等权；可测<3 记 NULL）（spec 7.3）
3. stat_sector：赛道统计事实（spec 7.4）
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import duckdb

from ..collectors.store import ROOT, db_path

RAW = ROOT / "data" / "raw"
from .config_import import load_scoring


def _od_latest(d: dict, ref: datetime, months: int = 3):
    """取窗口内（近3月）最新值；键为 YYYY-MM 或 YYYYQn。返回 (value, period)。"""
    if not d:
        return None, None
    def parse(k):
        m = re.fullmatch(r"(\d{4})-(\d{2})", k)
        if m:
            return (int(m.group(1)), int(m.group(2)), None)
        m = re.fullmatch(r"(\d{4})Q(\d)", k)
        if m:
            return (int(m.group(1)), None, int(m.group(2)))
        return None
    window_start = ref.replace(tzinfo=None)
    import calendar
    best = (None, None, None)  # (date_tuple, period_str, value)
    for k, v in d.items():
        if not isinstance(v, (int, float)):
            continue
        t = parse(k)
        if not t:
            continue
        # 转成可比 (year, end_month)
        if t[1] is None:  # quarter
            end_month = t[2] * 3
        else:
            end_month = t[1]
        date_key = (t[0], end_month)
        if best[0] is None or date_key > best[0]:
            best = (date_key, k, v)
    return best[2], best[1]


def build_repo_health(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    ref = datetime.fromisoformat(scoring["snapshot"]["ref_ts"])
    tc_kw = scoring.get("tool_category_keywords", {})

    con = duckdb.connect(str(db_path()))
    con.execute("DELETE FROM fact_repo_health WHERE snapshot_id = ?", [snap])

    # GitHub 基础
    gh_rows = {}
    for eid, plat, acct in con.execute(
            "SELECT entity_id, platform, account_id FROM dim_account WHERE platform='github'").fetchall():
        p = RAW / "github" / snap / f"{acct}_repos.jsonl"
        if not p.exists():
            continue
        for line in open(p, encoding="utf-8"):
            rec = json.loads(line)
            if rec.get("kind") == "list":
                for it in rec["items"]:
                    lic = None
                    if isinstance(it.get("license"), dict):
                        lic = it["license"].get("spdx_id")
                        if lic == "other":
                            lic = None
                    gh_rows[it["full_name"]] = {
                        "entity_id": eid, "stars": it.get("stargazers_count"),
                        "forks": it.get("forks_count"),
                        "last_push": it.get("pushed_at"), "license": lic,
                        "topics": ",".join(it.get("topics") or []),
                        "desc": it.get("description") or "",
                        "contributors_3m": None,
                    }
            elif rec.get("kind") == "detail" and rec.get("full_name") in gh_rows:
                gh_rows[rec["full_name"]]["contributors_3m"] = rec.get("contributors_3m")

    # 工具类别：仓库名+topics+描述
    for repo, r in gh_rows.items():
        blob = f"{repo.split('/')[-1]} | {r['topics']} | {r['desc']}"
        cats = [c for c, kws in tc_kw.items() if any(re.search(k, blob, re.I) for k in kws)]
        r["tool_category"] = ",".join(cats) or None

    # OpenDigger
    od = {}
    p = RAW / "opendigger" / snap / "opendigger_batch.jsonl"
    if p.exists():
        for line in open(p, encoding="utf-8"):
            rec = json.loads(line)
            od[rec["repo"]] = rec.get("metrics") or {}

    rows = []
    repos = set(gh_rows) | set(od)
    for repo in repos:
        gh = gh_rows.get(repo, {})
        m = od.get(repo, {})
        ork, period = _od_latest(m.get("openrank.json"), ref)
        act, _ = _od_latest(m.get("activity.json"), ref)
        part, _ = _od_latest(m.get("participants.json"), ref)
        contrib, _ = _od_latest(m.get("contributors.json"), ref)
        od_status = "ok" if m else ("not_found" if repo in od else "no_od_file")
        # 贡献者（指标 7）：优先 GitHub 提交去重数，其次 OpenDigger contributors
        # 参与者（指标 19）：优先 OpenDigger participants（月度活跃，含 issue/PR）
        if gh.get("contributors_3m") is not None:
            c_src = "github_api"
            c3m = int(gh["contributors_3m"])
        elif contrib is not None:
            c_src = "opendigger"
            c3m = int(contrib)
        else:
            c_src = None
            c3m = None
        p3m = int(part) if part is not None else None
        last_push = gh.get("last_push")
        if isinstance(last_push, str):
            last_push = last_push.replace("Z", "").split(".")[0]
        rows.append((snap, repo, gh.get("entity_id"),
                     ork, period, act,
                     c3m, p3m, c_src,
                     gh.get("stars"), gh.get("forks"), last_push,
                     gh.get("tool_category"), od_status))
    con.executemany("INSERT OR REPLACE INTO fact_repo_health VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    print(f"repo_health: {len(rows)} repos")
    con.close()


def score_entities(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    weights = scoring.get("dimension_weights", {})
    min_n = scoring.get("min_metrics_per_dim", 3)

    con = duckdb.connect(str(db_path()))
    con.execute("DELETE FROM score_entity WHERE snapshot_id = ?", [snap])

    dims = [(r[0], r[1], r[2]) for r in con.execute(
        "SELECT metric_no, dim1, name FROM dim_metric24").fetchall()]
    dim_metrics = {}
    for no, dim1, name in dims:
        dim_metrics.setdefault(dim1, []).append(no)

    open_entities = [r[0] for r in con.execute(f"""
        SELECT DISTINCT a.entity_id FROM fact_asset a JOIN dim_entity e ON e.entity_id=a.entity_id
        WHERE a.snapshot_id='{snap}' AND e.pool_type LIKE '开源直测%'""").fetchall()]

    for eid in open_entities:
        for dim1, nos in dim_metrics.items():
            usable = con.execute(f"""
                SELECT m.metric_no, m.score, m.status
                FROM metric_entity m JOIN dim_metric24 d ON d.metric_no=m.metric_no
                WHERE m.snapshot_id='{snap}' AND m.entity_id='{eid}' AND d.dim1='{dim1}'
            """).fetchall()
            usable = [(no, sc, st) for no, sc, st in usable if st in ("scored", "proxy") and sc is not None]
            n_total = len(nos)
            if len(usable) < min_n:
                con.execute("INSERT OR REPLACE INTO score_entity VALUES (?,?,?,?,?,?)",
                            [snap, eid, dim1, None, len(usable), n_total])
            else:
                w = weights.get(dim1, 1.0)
                score = round(sum(sc for _, sc, _ in usable) / len(usable), 1)
                con.execute("INSERT OR REPLACE INTO score_entity VALUES (?,?,?,?,?,?)",
                            [snap, eid, dim1, score, len(usable), n_total])
    con.close()
    print("维度得分完成")


def stat_sector(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    gap_threshold = scoring.get("collect", {}).get("gap_supply_density", 0.05)

    con = duckdb.connect(str(db_path()))
    con.execute("DELETE FROM stat_sector WHERE snapshot_id = ?", [snap])

    total_models = con.execute(f"""
        SELECT count(DISTINCT canonical_id) FROM fact_asset
        WHERE snapshot_id='{snap}' AND asset_type='model' AND variant_of IS NULL""").fetchone()[0]
    total_models = total_models or 1

    # 每个模型（canonical）只归一个主赛道：同一模型若同时有模型版本与空间应用版本，
    # 会各有一条主赛道记录，这里按"人工确认优先、垂直赛道优先于通用/未分类、置信度高优先"取一条。
    prim = con.execute(f"""
        SELECT sector_id, canonical_id, entity_id FROM (
          SELECT f.sector_id, f.canonical_id, a.entity_id,
            row_number() OVER (
              PARTITION BY f.canonical_id
              ORDER BY CASE f.review_status WHEN 'confirmed' THEN 1 WHEN 'auto' THEN 2 ELSE 3 END,
                       CASE f.sector_id WHEN 'unclassified' THEN 3
                                        WHEN 'general_foundation' THEN 2 ELSE 1 END,
                       f.confidence DESC
            ) AS rn
          FROM fact_asset_sector f
          JOIN fact_asset a ON a.snapshot_id=f.snapshot_id AND a.canonical_id=f.canonical_id
          WHERE f.snapshot_id='{snap}' AND f.review_status IN ('auto','confirmed')
            AND f.is_primary AND a.asset_type='model'
        ) WHERE rn = 1""").fetchall()

    # 含副赛道计数：该赛道出现过的模型（主或副）
    multi = {r[0]: r[1] for r in con.execute(f"""
        SELECT f.sector_id, count(DISTINCT f.canonical_id)
        FROM fact_asset_sector f
        WHERE f.snapshot_id='{snap}' AND f.review_status IN ('auto','confirmed')
          AND f.canonical_id IN (SELECT canonical_id FROM fact_asset
                                 WHERE snapshot_id='{snap}' AND asset_type='model')
        GROUP BY f.sector_id""").fetchall()}

    # 赛道内分项（协议、芯片、安全格式）：按 canonical 去重，取该模型任一平台满足即算
    attrs = {}
    for cid, perm, chip, st in con.execute(f"""
        SELECT canonical_id,
               max(CASE WHEN license_class='permissive' THEN 1 ELSE 0 END),
               max(CASE WHEN chip_hit THEN 1 ELSE 0 END),
               max(CASE WHEN has_safetensors THEN 1 ELSE 0 END)
        FROM fact_asset WHERE snapshot_id='{snap}' AND asset_type='model'
        GROUP BY canonical_id""").fetchall():
        attrs[cid] = (perm, chip, st)

    from collections import defaultdict
    agg = defaultdict(lambda: {"n": 0, "ents": set(), "perm": 0, "chip": 0, "st": 0})
    for sid, cid, eid in prim:
        a = agg[sid]
        a["n"] += 1
        a["ents"].add(eid)
        perm, chip, st = attrs.get(cid, (0, 0, 0))
        a["perm"] += perm
        a["chip"] += chip
        a["st"] += st

    for sid, a in agg.items():
        n_pri = a["n"]
        low = n_pri < 5
        supply = n_pri / total_models
        gap = False
        gap_reason = None
        if supply < gap_threshold:
            in_gov = con.execute(
                "SELECT count(*) FROM fact_gov WHERE snapshot_id=? AND sector_id=?", [snap, sid]).fetchone()[0]
            in_policy = con.execute(
                "SELECT count(*) FROM dim_sector WHERE sector_id=? AND policy_phrases IS NOT NULL AND sector_id<>'general_foundation'",
                [sid]).fetchone()[0]
            if in_gov or in_policy:
                gap = True
                gap_reason = f"供给密度 {supply:.1%} 低于阈值 {gap_threshold:.0%}"
        con.execute("INSERT OR REPLACE INTO stat_sector VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    [snap, sid, n_pri, multi.get(sid, n_pri), len(a["ents"]), supply,
                     None if low else (100.0 * a["perm"] / n_pri),
                     None if low else (100.0 * a["chip"] / n_pri),
                     None if low else (100.0 * a["st"] / n_pri),
                     low, gap, gap_reason])
    con.close()
    print("赛道统计完成")


def main(snapshot_id: str | None = None):
    build_repo_health(snapshot_id)
    score_entities(snapshot_id)
    stat_sector(snapshot_id)


if __name__ == "__main__":
    main()
