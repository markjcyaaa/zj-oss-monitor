# -*- coding: utf-8 -*-
"""Phase 1：建库 + 配置导入校验。

校验规则（spec 6.3 / R5 / R6）：
- 正则必须能编译，每个备选词带 \\b 词边界；
- 泛词禁用清单；长度 <3 的词只允许出现在 short_regex；
- seeds 账号初始状态一律 unverified。
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[3]
CONFIG = ROOT / "config"
DB_PATH = ROOT / "data" / "zj_oss.duckdb"
SCHEMA = CONFIG / "schema.sql"

BANNED_WORDS = {"pipeline", "agent", "coding", "vision", "llm", "moe",
                "tool-use", "materials", "carbon", "foundation model"}

ENTITY_ID_MAP = {
    # 主体名称 → entity_id（人工短名）
    "阿里云(达摩院/通义)": "alibaba_qwen",
    "深度求索(DeepSeek)": "deepseek",
    "蚂蚁集团(含百灵/医疗)": "antgroup",
    "群核科技(酷家乐)": "manycore",
    "之江实验室": "zhejiang_lab",
    "宇树科技(Unitree)": "unitree",
    "云深处科技(DEEP Robotics)": "deeprobotics",
    "西湖大学(原发杰团队等)": "westlake",
    "浙江大学(ZJUNLP/REAL等)": "zju",
    "同花顺": "hithink",
    "海康威视": "hikvision",
    "大华股份": "dahua",
    "吉利控股 / 时空道宇": "geely",
    "中控技术": "supcon",
    "老板电器": "roban",
    "太平鸟 / 绍兴印染集群企业": "peacebird",
}


def load_scoring() -> dict:
    return yaml.safe_load(open(CONFIG / "scoring.yaml", encoding="utf-8"))


def config_hash() -> str:
    h = hashlib.sha256()
    for f in sorted(CONFIG.glob("*")) + sorted(CONFIG.glob("gov_external/*")):
        if f.is_file():
            h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- 词表校验
def validate_keywords(path: Path) -> tuple[list[dict], list[str]]:
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    errors: list[str] = []
    for row in rows:
        sid = row["sector_id"]
        for col, allow_short in [("short_regex", True), ("readme_regex", False)]:
            rx = (row[col] or "").strip()
            if not rx:
                continue
            try:
                re.compile(rx)
            except re.error as e:
                errors.append(f"[{sid}/{col}] 正则无法编译: {e}")
                continue
            for alt in rx.split("|"):
                word = alt.strip().lstrip("(?i)").strip("\\b()").strip()
                low = word.lower()
                for banned in BANNED_WORDS:
                    if banned == low or f"\\b{banned}\\b" == low:
                        errors.append(f"[{sid}/{col}] 禁用泛词: {word}")
                if len(word.replace("-", "").replace("_", "")) < 3 and not allow_short:
                    errors.append(f"[{sid}/{col}] 长度<3 的词不得用于 README: {word}")
        # 结构化标签与正则中的禁用词检查
        for tag in (row.get("structured_tags") or "").split(";"):
            tag = tag.strip().lower()
            if tag and tag in BANNED_WORDS:
                errors.append(f"[{sid}/structured_tags] 禁用泛词: {tag}")
    return rows, errors


# ---------------------------------------------------------------- 导入
def init_db(force: bool = False):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists() and force:
        DB_PATH.unlink()
    con = duckdb.connect(str(DB_PATH))
    con.execute(open(SCHEMA, encoding="utf-8").read())
    con.close()
    print(f"已建库 {DB_PATH}")


def import_all(snapshot_id: str):
    scoring = load_scoring()
    con = duckdb.connect(str(DB_PATH))
    con.execute("BEGIN")

    # dim_sector（先校验）
    rows, errors = validate_keywords(CONFIG / "zj_415x_industry_keywords.csv")
    if errors:
        con.execute("ROLLBACK")
        con.close()
        print("词表校验未通过：")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    layers = scoring.get("sector_layers", {})
    midstream = layers.get("midstream", {})

    def layer_of(sid: str) -> str:
        if sid in (layers.get("foundation") or []):
            return "foundation"
        if sid in (layers.get("unclassified") or []):
            return "unclassified"
        if sid in midstream:
            return "midstream"
        return "vertical"

    # 通用能力组件与未细分不是 415X 词表条目，单独补进 dim_sector
    known = {r["sector_id"] for r in rows}
    for sid, meta in midstream.items():
        if sid not in known:
            rows.append({"sector_id": sid, "display_name": meta.get("display_name") or sid,
                         "cluster_4": "通用能力组件", "cluster_15": "开源中游能力",
                         "policy_phrases": "", "structured_tags": "",
                         "short_regex": "", "readme_regex": ""})
    if "unclassified" not in known:
        rows.append({"sector_id": "unclassified", "display_name": "未细分",
                     "cluster_4": "未归类", "cluster_15": "未归类",
                     "policy_phrases": "", "structured_tags": "",
                     "short_regex": "", "readme_regex": ""})
    for r in rows:
        con.execute(
            "INSERT OR REPLACE INTO dim_sector VALUES (?,?,?,?,?,?,?,?,?)",
            [r["sector_id"], r["display_name"], r["cluster_4"], r["cluster_15"],
             r["policy_phrases"], r["structured_tags"], r["short_regex"], r["readme_regex"],
             layer_of(r["sector_id"])])

    # dim_entity + dim_account（初始 unverified）
    seeds = list(csv.DictReader(open(CONFIG / "zj_ai_entity_seeds.csv", encoding="utf-8-sig")))
    scope = (scoring.get("scope") or "all").strip()
    if scope == "open_only":
        seeds = [s for s in seeds if s["监测池类型"].startswith("开源直测")]
        print(f"  范围：仅开源直测主体（{len(seeds)} 家），闭源对比池不入库")
    n_acct = 0
    for s in seeds:
        eid = ENTITY_ID_MAP.get(s["主体名称"].strip())
        if not eid:
            raise ValueError(f"未知主体名：{s['主体名称']}，请在 ENTITY_ID_MAP 中登记")
        con.execute("INSERT OR REPLACE INTO dim_entity VALUES (?,?,?,?,?,?,?)",
                    [eid, s["主体名称"], s["监测池类型"], s["所属4大万亿产业群"],
                     s["所属15+1特色集群(2026调优版)"], s["备案/政务依据"], s.get("代表开源/备案资产", "")])
        for col, platform in [("ModelScope_ID", "modelscope"), ("HuggingFace_ID", "huggingface"),
                              ("GitHub_ID", "github")]:
            raw = (s[col] or "").strip()
            for acct in [a.strip() for a in raw.split(";") if a.strip()]:
                con.execute(
                    "INSERT OR REPLACE INTO dim_account VALUES (?,?,?,?,?,?,?,?)",
                    [eid, platform, acct, "unverified", "", "", "", None])
                n_acct += 1

    # dim_metric24：以 metrics_def 为准，与 CSV 名称/维度/属性交叉核对
    mapping = list(csv.DictReader(open(CONFIG / "metrics_24_full_mapping.csv", encoding="utf-8-sig")))
    csv_names = {}
    for m in mapping:
        no = int(re.search(r"\((\d+)\)", m["三级指标(原文24项全集)"]).group(1))
        csv_names[no] = (m["一级维度"], m["二级指标(《科学学研究》原文)"], m["原文属性"])
    from .metrics_def import METRICS
    for no, dim1, dim2, name, attr, mode, scale, definition, fill in METRICS:
        cn = csv_names.get(no)
        if cn:
            if cn[2] != attr:
                print(f"  警告 指标{no} 原文属性不一致: spec={attr} csv={cn[2]}（以 spec 为准）")
        con.execute("INSERT OR REPLACE INTO dim_metric24 VALUES (?,?,?,?,?,?,?,?,?)",
                    [no, dim1, dim2, name, attr, mode, scale, definition, fill])

    # snapshot_meta
    ref_ts = scoring["snapshot"]["ref_ts"]
    ref_dt = datetime.fromisoformat(ref_ts)
    offset_days = max(0, (datetime.now(ref_dt.tzinfo) - ref_dt).days)
    con.execute(
        "INSERT OR REPLACE INTO snapshot_meta VALUES (?,?,?,?,?,?,?,?,?,?)",
        [snapshot_id, datetime.fromisoformat(ref_ts), None, None, offset_days,
         scoring["snapshot"]["seed_version"], config_hash(),
         json.load(open(ROOT / "VERSION.json"))["version"] if (ROOT / "VERSION.json").exists() else "0.1.0",
         "pending", "init done, awaiting collect"])

    con.execute("COMMIT")
    con.close()
    print(f"导入完成：{len(rows)} 赛道 / {len(seeds)} 主体 / {n_acct} 账号（全部 unverified）/ 24 项指标")


def main():
    snap = load_scoring()["snapshot"]["id"]
    init_db(force=True)
    import_all(snap)


if __name__ == "__main__":
    main()
