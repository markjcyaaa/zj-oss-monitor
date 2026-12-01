# -*- coding: utf-8 -*-
"""classify：赛道分类（canonical 模型级，一模型一主赛道）。

判定顺序：
1. 同一 canonical 先合并魔搭/HF 两条平台记录，消除跨平台标签冲突
2. is_llm_type=true → 通用基座 foundation（auto）
3. 415X 垂直赛道：结构化标签 0.9 / 短字段 0.7 / README 0.4
4. 通用能力组件 midstream：pipeline_tag 精确映射 auto；补充样本的关键词分类 pending
5. 人工确认结果从 config/sector_reviews_approved.csv 重放
6. pending 主赛道按口径计入 unclassified，并作为副赛道导出待确认
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from ..collectors.store import db_path, ROOT
from .config_import import load_scoring, validate_keywords

REPORTS = ROOT / "reports"
SUPP = ROOT / "data" / "supplement_2026-11-25"

CATEGORY_SECTOR = {
    "语音与音频处理": "midstream_speech",
    "图像/视频生成与编辑": "midstream_image_video",
    "向量检索与重排(Embedding/Rerank)": "midstream_embedding",
    "代码与智能体工具": "midstream_code",
    "多语言/翻译": "midstream_multilingual",
}

LAYER_ORDER = {"vertical": 4, "midstream": 3, "foundation": 2, "unclassified": 1}


@dataclass
class Cand:
    sector_id: str
    rule: str
    conf: float
    status: str                  # auto | pending | confirmed
    layer: str
    approved_primary: bool = False
    approved_secondary: bool = False


def _read_breakdown() -> dict[str, dict]:
    p = SUPP / "unclassified_breakdown.csv"
    if not p.exists():
        return {}
    out = {}
    for r in csv.DictReader(open(p, encoding="utf-8-sig")):
        if r.get("asset_type") == "model":
            out[r["canonical_id"]] = r
    return out


def _read_approved() -> list[dict]:
    p = ROOT / "config" / "sector_reviews_approved.csv"
    if not p.exists():
        return []
    return [r for r in csv.DictReader(open(p, encoding="utf-8-sig"))
            if (r.get("review_status") or "").strip() in ("confirmed", "rejected")]


def _read_overrides() -> dict[str, dict]:
    """用户逐条确认的改判结论，优先于规则和旧结论。"""
    p = ROOT / "config" / "sector_manual_overrides.csv"
    if not p.exists():
        return {}
    out = {}
    for r in csv.DictReader(open(p, encoding="utf-8-sig")):
        cid = (r.get("canonical_id") or "").strip()
        if cid:
            out[cid] = r
    return out


def classify(snapshot_id: str | None = None):
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    cfg = scoring.get("sector_rules", {})
    c_tag = cfg.get("structured_tag_confidence", 0.9)
    c_short = cfg.get("short_regex_confidence", 0.7)
    c_readme = cfg.get("readme_regex_confidence", 0.4)
    min_hits = cfg.get("readme_match_min_hits", 2)
    window = cfg.get("readme_window_chars", 3000)
    mid_cfg = (scoring.get("sector_layers") or {}).get("midstream") or {}

    con = duckdb.connect(str(db_path()))
    sectors = {r[0]: {"display": r[1], "tags": r[2], "short": r[3],
                      "readme": r[4], "layer": r[5]}
               for r in con.execute(
                   "SELECT sector_id, display_name, structured_tags, short_regex, readme_regex, layer "
                   "FROM dim_sector").fetchall()}
    breakdown = _read_breakdown()
    approved = _read_approved()
    overrides = _read_overrides()
    approved_by_entity = defaultdict(list)
    for r in approved:
        approved_by_entity[r["entity_id"]].append(r)

    # 上一版主赛道：已有结论优先保留，避免重跑把已确认的通用基座/垂直赛道改掉
    prev = {}
    for cid, sid, st in con.execute(f"""
        SELECT canonical_id, sector_id, review_status FROM (
          SELECT canonical_id, sector_id, review_status, confidence,
                 row_number() OVER (
                   PARTITION BY canonical_id
                   ORDER BY CASE WHEN sector_id='unclassified' THEN 1 ELSE 0 END,
                            confidence DESC,
                            CASE review_status WHEN 'confirmed' THEN 1 WHEN 'auto' THEN 2 ELSE 3 END
                 ) AS rn
          FROM fact_asset_sector WHERE snapshot_id='{snap}' AND is_primary
            AND canonical_id IN (SELECT canonical_id FROM fact_asset
                                 WHERE snapshot_id='{snap}' AND asset_type='model'
                                   AND variant_of IS NULL)
        ) WHERE rn=1""").fetchall():
        prev[cid] = (sid, st)

    con.execute("DELETE FROM fact_asset_sector WHERE snapshot_id = ?", [snap])

    rows = con.execute(f"""
        SELECT canonical_id, entity_id, platform, asset_id, pipeline_tag, tags,
               modality, is_llm_type, readme_path
        FROM fact_asset
        WHERE snapshot_id='{snap}' AND asset_type='model' AND variant_of IS NULL
        ORDER BY canonical_id, platform
    """).fetchall()
    grouped = defaultdict(list)
    for r in rows:
        grouped[r[0]].append(r)

    out = []
    layer_counts = defaultdict(int)
    n_pending = 0
    for canon, items in grouped.items():
        entity_id = items[0][1]
        name = items[0][3].split("/", 1)[-1]
        tags_set, ptags, mods = set(), set(), set()
        is_llm = False
        for _, _, _, _, ptag, tags, mod, llm, _ in items:
            if ptag:
                ptags.add(ptag.lower())
            tags_set |= {t.strip().lower() for t in (tags or "").split(",") if t.strip()}
            if mod:
                mods.add(mod)
            is_llm = is_llm or bool(llm)

        cands: dict[str, Cand] = {}

        def add(sid: str, rule: str, conf: float, status: str):
            layer = (sectors.get(sid) or {}).get("layer") or "vertical"
            cur = cands.get(sid)
            if cur is None or conf > cur.conf or (conf == cur.conf and status == "confirmed"):
                cands[sid] = Cand(sid, rule, conf, status, layer)

        # 2) 通用基座
        if is_llm:
            add("general_foundation", "is_llm_type", 1.0, "auto")

        # 3) 415X 垂直赛道
        short_blob = f"{name} | {' '.join(sorted(ptags))} | {','.join(sorted(tags_set)[:20])} | {','.join(sorted(mods))}"
        readme_text = ""
        for it in items:
            rp = it[8]
            if rp:
                p = ROOT / rp
                if p.exists():
                    readme_text += "\n" + p.read_text(encoding="utf-8", errors="ignore")[:window]
        readme_text = readme_text.lower()
        for sid, meta in sectors.items():
            if meta["layer"] != "vertical":
                continue
            s_tags = {t.strip().lower() for t in (meta["tags"] or "").split(";") if t.strip()}
            hit = s_tags & tags_set | (s_tags & ptags)
            if hit:
                add(sid, "tag:" + sorted(hit)[0], c_tag, "pending")
            rx = (meta["short"] or "").strip()
            if rx:
                m = re.search(rx, short_blob, re.I)
                if m:
                    add(sid, "short:" + m.group(0), c_short, "pending")
            rx = (meta["readme"] or "").strip()
            if rx and readme_text:
                words = set()
                for alt in rx.split("|"):
                    w = alt.strip().lstrip("(?i)").strip("\\b()").strip()
                    if w and re.search(alt, readme_text, re.I):
                        words.add(w.lower())
                if len(words) >= min_hits:
                    add(sid, "readme:" + ",".join(sorted(words)[:2]), c_readme, "pending")

        # 4) 通用能力组件：补充样本的二级类（关键词为主）
        bd = breakdown.get(canon)
        if bd and bd.get("category") in CATEGORY_SECTOR:
            sid = CATEGORY_SECTOR[bd["category"]]
            evidence = (bd.get("evidence") or "") + (bd.get("rule_hit") or "")
            status = "auto" if "pipeline_tag=" in evidence else "pending"
            conf = 0.9 if bd.get("confidence") == "high" else 0.7
            add(sid, (bd.get("rule_hit") or "")[:120], conf, status)

        # 4b) 新增两个 midstream 类：pipeline_tag 精确映射
        for sid, meta in mid_cfg.items():
            tags = {t.lower() for t in (meta.get("pipeline_tags") or [])}
            hit = tags & ptags
            if hit:
                add(sid, "pipeline_tag:" + sorted(hit)[0], 0.95, "auto")

        # 5) 人工确认重放：只对命中同一规则的候选生效
        for r in approved_by_entity.get(entity_id, []):
            sid = r["sector_id"]
            rule = r["rule_hit"]
            primary = (r.get("is_primary") or "true").strip().lower() in ("true", "1", "yes")
            status = (r.get("review_status") or "").strip()
            cur = cands.get(sid)
            if cur is None or cur.rule != rule:
                continue
            if status == "rejected" and primary:
                cands.pop(sid, None)
                continue
            if status != "confirmed":
                continue
            cur.status = "confirmed"
            if primary:
                cur.approved_primary = True
            else:
                cur.approved_secondary = True

        # 6) 选一个主赛道：人工确认 > 上一版已分类结论 > 新规则
        approved_primary = [c for c in cands.values() if c.approved_primary]
        foundation = cands.get("general_foundation")
        prev_info = prev.get(canon)
        ov = overrides.get(canon)
        if ov:
            sid = (ov.get("sector_id") or "unclassified").strip()
            layer = (ov.get("layer") or (sectors.get(sid) or {}).get("layer")
                     or ("unclassified" if sid == "unclassified" else "vertical"))
            reason = (ov.get("reason") or "用户确认").strip()
            primary = Cand(sid, "manual:" + reason[:160], 1.0,
                           (ov.get("review_status") or "confirmed").strip(), layer)
        elif prev_info and prev_info[0] != "unclassified":
            psid, pstatus = prev_info
            layer = (sectors.get(psid) or {}).get("layer") or "vertical"
            primary = Cand(psid, "prev", 1.0,
                           pstatus if pstatus in ("auto", "confirmed") else "auto", layer)
        elif approved_primary:
            primary = sorted(approved_primary, key=lambda c: (-LAYER_ORDER.get(c.layer, 0), -c.conf))[0]
        else:
            vertical = [c for c in cands.values() if c.layer == "vertical" and c.conf >= c_short]
            midstream_auto = [c for c in cands.values() if c.layer == "midstream" and c.status == "auto"]
            if vertical:
                primary = sorted(vertical, key=lambda c: -c.conf)[0]
            elif foundation:
                primary = foundation
            elif midstream_auto:
                primary = sorted(midstream_auto, key=lambda c: -c.conf)[0]
            elif cands:
                primary = sorted(cands.values(),
                                 key=lambda c: (c.status == "confirmed", c.conf))[-1]
            else:
                primary = Cand("unclassified", "none", 1.0, "auto", "unclassified")

        # pending 主赛道按口径计入未细分，原候选作为副赛道待确认
        pending_main = None
        if primary.status == "pending":
            pending_main = primary
            primary = Cand("unclassified", "none", 1.0, "auto", "unclassified")

        out.append((snap, canon, primary.sector_id, True, primary.rule,
                    primary.conf, primary.status, primary.layer))
        layer_counts[primary.layer] += 1
        if pending_main:
            n_pending += 1
            out.append((snap, canon, pending_main.sector_id, False, pending_main.rule,
                        pending_main.conf, "pending", pending_main.layer))
        for sid, c in cands.items():
            if sid == primary.sector_id or (pending_main and sid == pending_main.sector_id):
                continue
            status = "confirmed" if c.status == "confirmed" else "pending"
            out.append((snap, canon, sid, False, c.rule, c.conf, status, c.layer))
            if status == "pending":
                n_pending += 1

    con.executemany(
        "INSERT INTO fact_asset_sector VALUES (?,?,?,?,?,?,?,?)", out)
    con.close()
    print(f"classify 完成：模型 {len(grouped)} 个，主赛道行 {len(grouped)} 条；"
          f"foundation={layer_counts['foundation']} midstream={layer_counts['midstream']} "
          f"vertical={layer_counts['vertical']} unclassified={layer_counts['unclassified']}；"
          f"pending 候选 {n_pending} 条")
    export_review(snap)
    export_general_llm_candidates(snap)
    apply_approved(snap)


def apply_approved(snapshot_id: str | None = None):
    """把 config/sector_reviews_approved.csv 里的人工结论重新打上。"""
    p = ROOT / "config" / "sector_reviews_approved.csv"
    if not p.exists():
        return
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    con = duckdb.connect(str(db_path()))
    n = 0
    for r in rows:
        status = (r.get("review_status") or "").strip()
        if status not in ("confirmed", "rejected"):
            continue
        is_primary = (r.get("is_primary") or "true").strip().lower() in ("true", "1", "yes")
        con.execute(f"""
            UPDATE fact_asset_sector SET review_status = ?
            WHERE snapshot_id='{snap}' AND is_primary = ?
              AND sector_id = ? AND rule_hit = ?
              AND canonical_id IN (
                SELECT canonical_id FROM fact_asset WHERE entity_id = ? AND snapshot_id='{snap}')
        """, [status, is_primary, r["sector_id"], r["rule_hit"], r["entity_id"]])
        n += 1
    con.close()
    if n:
        print(f"  已重放人工确认结论 {n} 组（config/sector_reviews_approved.csv）")


def export_review(snapshot_id: str | None = None):
    """按主体 × 类别 × 命中规则导出待确认组。"""
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    con = duckdb.connect(str(db_path()), read_only=True)
    groups = con.execute(f"""
        SELECT a.entity_id, f.sector_id, f.layer, f.is_primary, f.rule_hit,
               count(DISTINCT f.canonical_id), min(a.asset_id)
        FROM fact_asset_sector f
        JOIN fact_asset a ON a.snapshot_id=f.snapshot_id AND a.canonical_id=f.canonical_id
        WHERE f.snapshot_id='{snap}' AND f.review_status='pending'
        GROUP BY a.entity_id, f.sector_id, f.layer, f.is_primary, f.rule_hit
        ORDER BY f.layer, a.entity_id, f.sector_id
    """).fetchall()
    path = REPORTS / f"sector_review_{snap}.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["entity_id", "sector_id", "layer", "is_primary", "rule_hit", "n_models",
                    "sample_asset", "review_status(填 confirmed 或 rejected)"])
        for g in groups:
            w.writerow([g[0], g[1], g[2], g[3], g[4], g[5], g[6], ""])
    con.close()
    print(f"待确认分组已导出：{path}（{len(groups)} 组）")


def export_general_llm_candidates(snapshot_id: str | None = None):
    """导出原“信息不足”中疑似通用大模型的清单，供人工决定是否改判。"""
    scoring = load_scoring()
    snap = snapshot_id or scoring["snapshot"]["id"]
    bd = _read_breakdown()
    con = duckdb.connect(str(db_path()), read_only=True)
    rows = con.execute(f"""
        SELECT canonical_id, min(entity_id) AS entity_id, min(asset_id) AS asset_id,
               string_agg(DISTINCT coalesce(pipeline_tag, ''), ',') AS ptags,
               string_agg(DISTINCT platform, ',') AS platforms,
               max(CASE WHEN is_llm_type THEN 1 ELSE 0 END) AS is_llm,
               max(params_b) AS params_b,
               string_agg(DISTINCT tags, ',') AS tags
        FROM fact_asset
        WHERE snapshot_id='{snap}' AND asset_type='model' AND variant_of IS NULL
        GROUP BY canonical_id
    """).fetchall()
    current = {r[0]: r[1] for r in con.execute(f"""
        SELECT canonical_id, sector_id FROM fact_asset_sector
        WHERE snapshot_id='{snap}' AND is_primary""").fetchall()}
    experiment = re.compile(
        r"zerosearch|simulation|eagle|dspark|dflash|areal|sft|rl|distill|lora|block|"
        r"guard|reward|embedding|rerank|asr|tts|ocr|classifier|bert|roberta|clip|vit|whisper", re.I)
    out = []
    levels = defaultdict(int)
    statuses = defaultdict(int)
    for cid, eid, aid, ptags_s, platforms, is_llm, params_b, tags in rows:
        b = bd.get(cid)
        if not b or b.get("category") != "信息不足无法判定":
            continue
        name = aid.split("/", 1)[-1]
        low = (name + " " + (tags or "")).lower()
        ptags = {p for p in (ptags_s or "").split(",") if p}
        llm_like = bool(re.search(
            r"qwen|llama|deepseek|glm|mistral|gemma|bailing|ling-|ring-|chat|instruct|moe", low))
        if not (is_llm or llm_like):
            continue
        cur = current.get(cid)
        if is_llm:
            level, status = "high", "already_foundation" if cur == "general_foundation" else "candidate"
            reason = ("另一平台条目已判为通用基座；本条记录任务标签缺失或与另一平台不一致"
                      if cur == "general_foundation" else "is_llm_type=true，但上一版未落到通用基座")
        elif ptags & {"text-generation", "image-text-to-text"}:
            level, status = "high", "candidate"
            reason = "任务标签属于 LLM，但 is_llm_type 未置真"
        elif not ptags:
            if llm_like and (params_b or 0) >= 1 and not experiment.search(name):
                level, status = "medium", "candidate"
            else:
                level, status = "low", "low_confidence"
            reason = "pipeline_tag 为空，无法触发 is_llm_tasks 白名单"
        else:
            level, status = "low", "low_confidence"
            reason = f"pipeline_tag={','.join(sorted(ptags))} 不在 is_llm_tasks 白名单"
        levels[level] += 1
        statuses[status] += 1
        out.append([cid, eid, name, ptags_s, is_llm, params_b, cur, level, status,
                    platforms, (tags or "")[:200], reason])
    out.sort(key=lambda r: ({"high": 0, "medium": 1, "low": 2}[r[7]],
                            {"candidate": 0, "already_foundation": 1, "low_confidence": 2}[r[8]],
                            r[1], r[2]))
    path = REPORTS / f"general_llm_unclassified_{snap}.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["canonical_id", "entity_id", "model_name", "pipeline_tags", "is_llm_type",
                    "params_b", "current_primary_sector", "candidate_level", "candidate_status",
                    "platforms", "tags", "reason_not_foundation"])
        w.writerows(out)
    con.close()
    print(f"疑似通用大模型清单已导出：{path}（去重 {len(out)} 个；"
          f"high={levels['high']} medium={levels['medium']} low={levels['low']}；"
          f"待定 candidate={statuses['candidate']}，已是基座={statuses['already_foundation']}）")


def import_review(file: str):
    path = Path(file)
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    con = duckdb.connect(str(db_path()))
    snap = load_scoring()["snapshot"]["id"]
    n = 0
    for r in rows:
        status = (r.get("review_status(填 confirmed 或 rejected)") or "").strip()
        if status not in ("confirmed", "rejected"):
            continue
        con.execute(f"""
            UPDATE fact_asset_sector SET review_status = ?
            WHERE snapshot_id='{snap}'
              AND sector_id = ? AND rule_hit = ?
              AND canonical_id IN (
                SELECT canonical_id FROM fact_asset WHERE entity_id = ?
                  AND snapshot_id='{snap}')
        """, [status, r["sector_id"], r["rule_hit"], r["entity_id"]])
        n += 1
    con.close()
    print(f"已导回 {n} 组人工结论；重跑 build 后生效")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "export-review":
        export_review()
    elif len(sys.argv) > 1 and sys.argv[1] == "import-review":
        import_review(sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else "")
    else:
        classify()
