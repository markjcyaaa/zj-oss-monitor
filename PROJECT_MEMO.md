# 项目纪要 · 浙江开源监控

更新：2026-11-27 21:00

## 状态：10 个主体全量跑通，QA 通过，归档一致，服务在跑

### 规模（断面 2026-11-25）
| 项 | 数量 |
| --- | --- |
| 主体 | 10 个开源直测（另有 6 个政务外挂池仅展示政务数据） |
| 资产总行 | 4145（魔搭 2233 / HF 1391 / GitHub 521） |
| canonical 模型 | 1883（不含 378 变体） |
| 数据集 | 568（魔搭 188 / HF 380） |
| GitHub 仓库 | 521（12 个组织，含 README 与近 3 月提交数） |
| OpenDigger | 143 个 star≥50 仓库，openrank 命中 128（89%） |
| 24 项指标行 | 243（10 主体） |
| fetch_log | 4471 |

### 三维度得分
| 主体 | 自主可控 | 技术创新 | 生态成熟度 |
| --- | --- | --- | --- |
| 阿里云 | 64.8 (3/7) | 69.4 (4/8) | 68.3 (8/9) |
| 深度求索 | 34.2 (3/7) | 67.1 (4/8) | 57.4 (8/9) |
| 蚂蚁 | 61.6 (3/7) | 82.9 (4/8) | 54.2 (8/9) |
| 宇树 | 不足 (2/7) | 47.5 (4/8) | 42.0 (5/9) |
| 浙江大学 | 52.5 (3/7) | 62.6 (4/8) | 35.5 (8/9) |
| 西湖大学 | 不足 (2/7) | 46.7 (4/8) | 31.8 (6/9) |
| 之江实验室 | 不足 (2/7) | 53.1 (4/8) | 26.3 (4/9) |
| 云深处 | 不足 (2/7) | 不足 (2/8) | 19.2 (3/9) |
| 群核科技 | 20.8 (3/7) | 66.1 (4/8) | 8.9 (7/9) |
| 同花顺 | 不足 (1/7) | 不足 (2/8) | 不足 (2/9) |

### 赛道（人工确认 39 组后，主副赛道待确认均为 0）
| 赛道 | 主赛道模型数 | 含副赛道 | 主体数 | 供给密度 | 标记 |
| --- | --- | --- | --- | --- | --- |
| 未分类 | 1202 | 1202 | 8 | 63.8% | — |
| 通用基座 | 531 | 531 | 5 | 28.2% | — |
| 视觉智能 | 201 | 202 | 5 | 10.7% | — |
| 生物医药 | 18 | 25 | 4 | 1.0% | 供给缺口 |
| 汽车船舶 | 16 | 17 | 2 | 0.8% | 供给缺口 |
| 机器人 | 9 | 9 | 2 | 0.5% | 供给缺口 |
| 纺织家居 | 6 | 6 | 2 | 0.3% | 供给缺口 |
| 低空经济 | 3 | 5 | 2 | 0.2% | 样本不足 + 供给缺口 |

## 人工环节完成情况
| 环节 | 状态 | 文件 |
| --- | --- | --- |
| 账号核验 | ✅ 30 通过 / 2 不采（海康、大华证据不足） | `config/account_verification.csv` |
| 赛道确认 | ✅ 34 组（33 确认、1 驳回） | `config/sector_reviews_approved.csv`（build 后自动重放） |
| 指标体系 1/2/8/9/11 | ⬜ 未填 | `config/manual_metrics.csv` |
| 政务外挂 | ✅ 备案 7 条、揭榜 2 条 | `config/gov_external/*.csv` |

## 关键机制（别踩的坑）
- 人工确认结果必须存 `config/`，因为 build 会 DELETE 重建 fact_asset_sector；`classify.apply_approved()` 自动重放
- 魔搭列表 `GET /openapi/v1/models?owner=&page_number=&page_size=50`（page×50≤3000）
- HF 详情 `GET /api/models/{id}`；README 单独抓 `/{id}/raw/main/README.md`；downloads=近30天
- 中文词不能用 `\b`（`normalize._term_hit` 处理）
- structured_tags 只能是行业专属任务（通用任务如 fill-mask/text-to-image 会误判）
- 变体用 `variant_of` 匹配基座（不是 canonical_id）
- 赛道统计与指标 17 必须 `count(DISTINCT canonical_id)` + 限定 platform
- 下载量/点赞只在平台内求分位，绝不跨平台相加
- GitHub Token 存 `config/secrets.yaml`（已 gitignore），当前额度 5000/h

## 尚未完成
- 指标 1/2/8/9/11 人工填报（影响技术创新维度 3 项、生态 1 项）
- 6 个政务外挂主体（海康、大华、吉利、中控、老板、太平鸟）只有种子表信息，无政务数据文件
- 前端仓库健康未画 OpenRank 折线（接口未提供时序）
- 断面对比只有单断面空态

## 命令
```
python -m src.zjoss.cli verify-accounts   # 导入账号核验
python -m src.zjoss.cli collect --platform ms,hf,gh,od
python -m src.zjoss.pipeline.build        # 全链路（自动重放人工确认）
python -m src.zjoss.cli qa
python -m src.zjoss.cli review-export / review-import --file <csv>
python -m src.zjoss.cli gov-import
python -m src.zjoss.cli archive / restore
python -m src.zjoss.cli serve             # http://127.0.0.1:8000
```

## 环境
Python 3.14.3 / Node v25.0.0；依赖 httpx tenacity duckdb pandas pydantic fastapi uvicorn pyyaml pytest
PowerShell 5：`||` 会被当管道，写脚本文件；`mkdir` 多参数用 New-Item；curl 用 curl.exe

## 2026-12-01 补充数据整合
- 主库：1883 模型 = 通用基座 534 / 通用能力组件 664 / 垂直赛道 248 / 未细分 437
- 三维度得分与整合前完全一致（tests/test_scores_unchanged.py）
- 新增表：fact_benchmark、fact_derivative、fact_mirror；fact_gov 增加备案字段
- 前端：总览加创空间与备案概览；主体对比加榜单三列；详情加 4 个页签；赛道按 layer 分组；24 项指标加参考项
- 静态导出：web/public/data/2026-11-25/ + manifest.json；VITE_BASE 控制子路径；HashRouter
- 人工改判：config/sector_manual_overrides.csv（32 个模型）
- 待确认：Gitee alibaba 400 条是否归入阿里云；详见 reports/integration_2026-11-25.md

