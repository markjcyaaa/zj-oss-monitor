# 浙江省大模型开源生态动态监测数据库：完整规格说明（SPEC v1.1）

> 交付对象：本地 Coding Agent。目标：跑通 **2026-11-25 断面**，并保证后续可按月复跑。
> 本版在 v1.0 基础上修正了 9 处会导致结果失真或数据丢失的设计（见“修订记录”），并把前端设计并入第 13 节。未列入修订记录的内容与 v1.0 一致。

---

## 修订记录（v1.0 → v1.1）

| 编号 | v1.0 的问题 | 后果 | v1.1 的改法 | 位置 |
| --- | --- | --- | --- | --- |
| R1 | 三维度得分有两套算法并行（资产级公式一套、24 项汇总一套） | 同一主体出现两个不同的“自主可控分”，看板和报告无法自洽 | 只保留一套：三维度得分只由 24 项指标汇总得出；取消资产级和赛道级的合成分，改为展示分项事实 | 4.2、7 |
| R2 | 评分公式默认所有资产都是大语言模型 | 视觉、蛋白质、机器人模型和数据集在“vLLM 适配”“safetensors”等项上被记 0 分，宇树、西湖大学这类主体被系统性压低，恰好扭曲了项目最关心的垂直赛道 | 每个分项声明适用范围；不适用记 NULL，不进分母 | 7.1 |
| R3 | 从 README 自由文本里解析评测分，再做归一化 | 各家评测集、设置、写法都不同，解析结果不可比，Agent 容易产出看似精确的错误数字 | 不解析自由文本。指标 8、9、11 只接受结构化评测字段或人工导入的公开榜单，否则记缺失 | 7.2 |
| R4 | 跨平台归并后把下载量相加 | Hugging Face 的下载量通常是近 30 天，魔搭是累计，相加没有意义 | 下载量、点赞只在平台内比较，先求平台内分位再跨平台取平均，任何地方都不相加 | 6.2、7.2 |
| R5 | 赛道分类用 README 正则单次命中；词表含 `pipeline`、`agent`、`vision` 等泛词；通用多模态模型被归入“视觉智能” | 几乎所有模型的 README 都含 `pipeline`，会被判为石化赛道；垂直赛道数量虚高，“通用强、垂直弱”的结论被冲淡 | 泛词禁用；README 只用于产生候选；通用基座家族默认归通用基座；所有垂直赛道标签经人工成组确认后才计入统计 | 6.3 |
| R6 | 账号只要不是 404 就采集 | 同名账号、抢注账号会被算到浙江主体头上 | 账号必须有归属证据并经人工确认为 `verified` 才采集 | 3、4.1、6.1 |
| R7 | 跨平台归并用“规范化名称”，规则含糊 | 可能把 `X-7B` 与 `X-7B-Instruct` 并成一个，模型数失真 | 只归并同一主体下仓库名完全相同（忽略大小写）的条目 | 6.2 |
| R8 | 历史断面放在 GitHub Actions artifact；API 与构建同时读写一个 DuckDB 文件 | artifact 有保留期限，过期后历史断面丢失，时间序列断档；并发读写会报锁错误 | 每个断面导出 Parquet 与原始压缩包做持久存储；构建写临时库后原子替换，API 只读打开 | 10 |
| R9 | 魔搭列表接口若被截断，只写了“分片枚举” | 魔搭是核心平台，截断后头部主体的模型数直接错 | 增加确定的兜底：用同主体在 Hugging Face 的模型名逐个探测魔搭详情接口 | 5.2 |

**配置文件需要同步修正**（三份 CSV 是此前生成的，Agent 在 Phase 1 导入时按本文规则校验）：
- `zj_ai_entity_seeds.csv`：其中一部分平台账号 ID 是按命名习惯推断的，没有逐个核实。全部按 R6 走证据核验，未通过的不采集。
- `zj_415x_industry_keywords.csv`：正则列含 R5 禁用的泛词，导入校验会报错，需按 6.3 的规则改写。
- `metrics_24_full_mapping.csv`：只使用其中的指标名称、维度、原文属性三列；“测算方法”一列以本文 7.2 为准。

---

## 0. 给 Agent 的执行总则

1. 严格按 Phase 0 → Phase 7 顺序执行（见第 11 节），每个 Phase 有验收标准，未通过不得进入下一阶段。
2. **任何接口字段名、分页上限、限流阈值，都以 Phase 0 的实际探测结果为准**，不得凭本文假设硬编码。本文标注“待探测”的内容，撰写时无法从公开资料确认。
3. 所有原始响应必须原样落盘（`data/raw/`），清洗与测算只读原始层，保证可复算。
4. 采集失败不得静默跳过：必须写入 `fetch_log`，含状态码、错误信息、重试次数。
5. 不得编造数据。取不到的字段写 NULL，并在 `quality_flag` 写明原因。**NULL 不等于 0，任何测算都不得把 NULL 当 0。**
6. 第 12 节列出的事项必须暂停等人工决定，不得自行处理。
7. 输入配置三份 CSV 放入 `config/`：`zj_ai_entity_seeds.csv`、`zj_415x_industry_keywords.csv`、`metrics_24_full_mapping.csv`。

---

## 1. 项目目标与边界

### 1.1 要回答的三个问题
1. 浙江主体在魔搭、Hugging Face、GitHub 上开源了多少模型、数据集、代码仓库，热度如何？
2. 这些开源资产在“415X”各政策赛道上如何分布，缺口在哪？
3. 按“产业链自主可控、技术创新能力、创新生态成熟度”三个维度，各主体表现如何；24 项指标里哪些能由开源数据测到，哪些必须靠政务数据或人工补充？

### 1.2 明确不做
- 不做全网盲扫，只采种子名单内已核验的账号。
- 不爬取需要登录的页面，不绕过反爬，只用公开接口与公开静态文件。
- 不评测闭源模型性能。闭源为主的主体只进入“政务外挂对比池”。
- 不下载模型权重，只采元数据与 README。

### 1.3 断面口径
下载量、Star 等是累计或滚动值，只能在采集时刻读取，无法回溯。因此：
- 采集尽量在断面日后 1–2 天内完成，用 `crawl_ts`（UTC）记录真实时刻；
- `snapshot_id = '2026-11-25'` 是逻辑断面标签，所有“距今天数”的参照时间统一取 `snapshot_ref_ts = 2026-11-25T23:59:59+08:00`；
- `created_at` 晚于 `snapshot_ref_ts` 的资产不计入本断面；
- 实际采集晚于断面日的天数写入 `snapshot_meta.offset_days`，看板如实显示。

---

## 2. 总体架构

```
config/（人工维护）        collectors/               存储                    pipeline/               服务
┌─────────────────┐  ┌──────────────────────┐  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐
│ seeds.csv       │─▶│ modelscope           │─▶│ data/raw/*.jsonl │─▶│ normalize        │─▶│ DuckDB（只读） │
│ keywords.csv    │  │ huggingface          │  │ 原始层，只增不改  │  │ resolve（归并）   │  │               │
│ metrics24.csv   │  │ github               │  └──────────────────┘  │ classify（赛道）  │  └──────┬────────┘
│ scoring.yaml    │  │ opendigger           │                        │ metrics（24项）   │         │
│ manual_metrics  │  │ gov_loader           │                        │ aggregate         │  ┌──────▼────────┐
│ gov_external/   │  └──────────────────────┘                        └──────────────────┘  │ FastAPI + 前端 │
└─────────────────┘                                                                         └───────────────┘
```

### 2.1 技术选型
| 层 | 选型 | 理由 |
| --- | --- | --- |
| 语言 | Python 3.11+ | 三个平台均有官方 SDK |
| HTTP | `httpx` + `tenacity` | 重试、超时统一 |
| 原始层 | JSONL，按 `平台/断面/` 分目录 | 可复算、可审计 |
| 分析库 | DuckDB 单文件 | 零运维 |
| 持久层 | 每断面 Parquet + 原始压缩包 | 见第 10 节，历史不依赖 DuckDB 文件 |
| 数据处理 | `pandas` + `pydantic` | 字段校验 |
| 调度 | 先本地 `make`；后续 GitHub Actions 定时 | 不需要服务器 |
| 服务 | FastAPI 只读接口，同时托管前端静态文件 | 前后端解耦 |
| 前端 | Vite + React + TypeScript + Tailwind + ECharts | 见第 13 节 |
| 配置 | YAML + CSV | 人可读，可用 Git 比对 |

### 2.2 目录结构
```
zj-oss-monitor/
├─ config/
│  ├─ zj_ai_entity_seeds.csv
│  ├─ zj_415x_industry_keywords.csv
│  ├─ metrics_24_full_mapping.csv
│  ├─ manual_metrics.csv          # 人工填报指标（可为空）
│  ├─ scoring.yaml
│  └─ gov_external/               # 政务外挂数据
├─ data/
│  ├─ raw/{platform}/{snapshot_id}/...jsonl
│  ├─ snapshots/{snapshot_id}/*.parquet + raw.tar.gz   # 持久层
│  └─ zj_oss.duckdb
├─ src/zjoss/
│  ├─ common/ (http.py, ratelimit.py, logging.py, schema.py)
│  ├─ collectors/ (modelscope.py, huggingface.py, github.py, opendigger.py, gov_loader.py)
│  ├─ pipeline/ (normalize.py, resolve.py, classify.py, metrics.py, aggregate.py)
│  ├─ api/ (main.py)
│  └─ cli.py
├─ web/                           # 前端，见第 13 节
├─ tests/
├─ reports/
├─ Makefile
└─ README.md
```

---

## 3. Phase 0：接口探测（必须先做）

目的：把本文“待探测”项全部落实，输出 `reports/probe_report.md`。

### 3.1 已知的公开信息（仍需实测验证）
- **OpenDigger**：静态文件地址模式为 `https://oss.open-digger.cn/{platform}/{owner}/{repo}/{metric}.json`；常用文件有 `openrank.json`、`activity.json`；JSON 的键是月份，如 `"2026-10"`。
- **魔搭 SDK**：`HubApi().list_models(owner_or_group, page_number, page_size)` 返回模型列表与总数；单模型详情为 `GET https://modelscope.cn/api/v1/models/{owner}/{name}`，返回 `{"Code":200,"Data":{...}}`，样本中见到 `Architectures`、`Domain`、`BackendSupport`、`ReadMeContent` 等字段。
- **魔搭列表可能被截断**：公开资料提到发现类接口存在 `page × page_size ≤ 100` 一类的限制。是否适用于按组织列模型，待探测。
- **Hugging Face**：`HfApi.list_models(author=..., full=True)`、`list_datasets(author=...)`、`model_info()`；带 Token 与匿名的限额不同。

### 3.2 探测清单
| 编号 | 探测项 | 方法 | 通过标准 |
| --- | --- | --- | --- |
| P0-1 | 魔搭列表接口的真实路径、分页上限 | 对 `Qwen` 翻页，比较累计条数与返回的总数 | 条数等于总数；不等则记录上限并启用 5.2 的兜底 |
| P0-2 | 魔搭详情字段 | 取 5 个模型详情，列出全部键 | 产出 `reports/ms_fields.json` |
| P0-3 | 魔搭数据集列表接口 | 用 SDK 或 `modelscope-hub` 尝试 | 能列出，或明确记录“不支持” |
| P0-4 | 魔搭限流 | 逐步提高请求频率，记录首个 429 或 403 | 得出安全间隔 |
| P0-5 | HF 按作者列模型的完整性 | 与网页显示总数比较 | 差异不超过 1% |
| P0-6 | HF 衍生模型的统计方式 | 试 `base_model:finetune:{id}` 等过滤条件，分 finetune、quantized、adapter、merge | 找到能取到总数的方式，或记录限制 |
| P0-7 | HF 下载量口径 | 查明 `downloads` 是近 30 天还是累计，是否另有累计字段 | 结论写入口径说明 |
| P0-8 | GitHub 限额 | 带 Token 调 `/rate_limit` | 记录额度 |
| P0-9 | OpenDigger 可达性与可用指标 | 对 10 个种子仓库取 `openrank.json`、`activity.json`；查明是否有参与者数、开发者级 OpenRank 的文件 | 记录命中率与可用文件清单 |
| P0-10 | 网络稳定性 | 对 HF、GitHub 各连续请求 100 次 | 成功率低于 95% 则启用代理配置 |
| P0-11 | 种子账号归属证据 | 对每个账号取主页信息，找指向官方域名的链接或官方渠道对该账号的引用 | 产出 `reports/account_evidence.csv`，交人工确认（见 6.1） |
| P0-12 | HF 结构化评测字段 | 查 10 个头部模型的卡片元数据里是否有结构化评测结果 | 记录可得比例，决定指标 8、9、11 能否直测 |

**验收**：探测报告完成，每项有结论；与本文不符之处登记到 11.2。

---

## 4. 数据模型（DuckDB）

### 4.1 配置与维表
```sql
CREATE TABLE dim_entity (
  entity_id VARCHAR PRIMARY KEY,      -- 人工指定的短名，如 'alibaba_qwen'
  entity_name VARCHAR,
  pool_type VARCHAR,                  -- open（开源直测池）| external（政务外挂对比池）
  cluster_4 VARCHAR, cluster_15 VARCHAR,
  filing_no VARCHAR, note VARCHAR
);
CREATE TABLE dim_account (
  entity_id VARCHAR, platform VARCHAR,     -- modelscope | huggingface | github
  account_id VARCHAR,
  status VARCHAR,                          -- verified | unverified | invalid
  evidence_type VARCHAR,                   -- official_link | backlink | official_release
  evidence_url VARCHAR, verified_by VARCHAR, verified_at TIMESTAMP,
  PRIMARY KEY (platform, account_id)
);
CREATE TABLE dim_sector (
  sector_id VARCHAR PRIMARY KEY, display_name VARCHAR,
  cluster_4 VARCHAR, cluster_15 VARCHAR,
  policy_phrases VARCHAR, structured_tags VARCHAR, short_regex VARCHAR, readme_regex VARCHAR
);
CREATE TABLE dim_metric24 (
  metric_no INT PRIMARY KEY, dim1 VARCHAR, dim2 VARCHAR, name VARCHAR,
  attr VARCHAR,                            -- 底线型 | 发展型 | 增强型
  source_mode VARCHAR,                     -- open | proxy | external | manual（见 7.2）
  scale VARCHAR,                           -- share | rank
  definition VARCHAR, fill_hint VARCHAR    -- 缺失时“从哪里补”的说明
);
```
`seeds.csv` 一格内可能有多个账号（分号分隔），导入时拆成多行，初始状态一律为 `unverified`。

### 4.2 事实表
```sql
CREATE TABLE snapshot_meta (
  snapshot_id VARCHAR PRIMARY KEY, snapshot_ref_ts TIMESTAMP,
  crawl_start TIMESTAMP, crawl_end TIMESTAMP, offset_days INT,
  seed_version VARCHAR, config_hash VARCHAR, code_version VARCHAR,
  qa_status VARCHAR, note VARCHAR
);
CREATE TABLE fetch_log (
  snapshot_id VARCHAR, platform VARCHAR, url VARCHAR, method VARCHAR,
  http_status INT, attempts INT, error VARCHAR, ts TIMESTAMP, raw_path VARCHAR
);
CREATE TABLE fact_asset (                 -- 一行 = 某平台上的一个资产
  snapshot_id VARCHAR, platform VARCHAR,
  asset_type VARCHAR,                     -- model | dataset | repo | space
  asset_id VARCHAR, entity_id VARCHAR,
  canonical_id VARCHAR, variant_of VARCHAR,       -- 见 6.2
  created_at TIMESTAMP, updated_at TIMESTAMP,
  license VARCHAR, license_class VARCHAR,         -- permissive | restricted | undeclared
  downloads BIGINT, downloads_window VARCHAR,     -- total | 30d，按探测结论填写
  likes BIGINT, forks BIGINT,
  pct_downloads DOUBLE, pct_likes DOUBLE,         -- 同平台、同资产类型内的分位数（0–100）
  params_b DOUBLE, architectures VARCHAR,
  pipeline_tag VARCHAR, tags VARCHAR,
  modality VARCHAR,                               -- 见 7.1
  is_llm_type BOOLEAN,                            -- 见 7.1
  has_weights BOOLEAN, has_safetensors BOOLEAN,
  backends_structured INT, backends_readme INT, backends_final INT,
  chip_hit BOOLEAN, tool_calling_hit BOOLEAN, code_link_hit BOOLEAN,
  has_structured_eval BOOLEAN,
  base_model VARCHAR, is_derivative BOOLEAN, derivative_count INT,
  readme_len INT, readme_path VARCHAR,
  quality_flag VARCHAR, raw_path VARCHAR,
  PRIMARY KEY (snapshot_id, platform, asset_id)
);
CREATE TABLE fact_repo_health (
  snapshot_id VARCHAR, repo VARCHAR, entity_id VARCHAR,
  openrank_latest DOUBLE, period_used VARCHAR,
  activity_latest DOUBLE, contributors_3m INT, participants_3m INT,
  contributors_source VARCHAR,            -- opendigger | github_api
  stars BIGINT, forks BIGINT, last_push TIMESTAMP,
  tool_category VARCHAR,                  -- eval | train | deploy | agent | NULL
  od_status VARCHAR,                      -- ok | not_found | error
  PRIMARY KEY (snapshot_id, repo)
);
CREATE TABLE fact_asset_sector (
  snapshot_id VARCHAR, canonical_id VARCHAR, sector_id VARCHAR,
  is_primary BOOLEAN, rule_hit VARCHAR, confidence DOUBLE,
  review_status VARCHAR                   -- auto | pending | confirmed | rejected
);
CREATE TABLE fact_gov (
  snapshot_id VARCHAR, metric_no INT, entity_id VARCHAR, sector_id VARCHAR,
  value DOUBLE, unit VARCHAR, source_name VARCHAR, source_url VARCHAR, as_of DATE
);
CREATE TABLE metric_entity (              -- 24 项指标，主体级，唯一的评分来源
  snapshot_id VARCHAR, metric_no INT, entity_id VARCHAR,
  raw_value DOUBLE, score DOUBLE,
  status VARCHAR,                         -- scored | proxy | external | manual | missing
  n_applicable INT, note VARCHAR,
  PRIMARY KEY (snapshot_id, metric_no, entity_id)
);
CREATE TABLE score_entity (               -- 三维度得分，由 metric_entity 汇总
  snapshot_id VARCHAR, entity_id VARCHAR, dim1 VARCHAR,
  score DOUBLE, n_used INT, n_total INT,
  PRIMARY KEY (snapshot_id, entity_id, dim1)
);
CREATE TABLE stat_sector (                -- 赛道只出统计事实，不出合成分
  snapshot_id VARCHAR, sector_id VARCHAR,
  n_primary INT, n_multi INT, n_entities INT,
  supply_density DOUBLE,
  permissive_share DOUBLE, chip_share DOUBLE, safetensors_share DOUBLE,
  low_sample BOOLEAN, gap_flag BOOLEAN, gap_reason VARCHAR,
  PRIMARY KEY (snapshot_id, sector_id)
);
```

---

## 5. 采集层

### 5.1 通用要求
- 统一请求封装：超时 20 秒，最多重试 4 次，指数退避，遇 429 或 5xx 读取 `Retry-After`。
- 各平台独立限速，参数放在 `scoring.yaml` 的 `rate_limits`，初值保守（魔搭不超过每秒 2 次，HF 与 GitHub 取额度的一半），以探测结果覆盖。
- 断点续跑：以 `(snapshot_id, platform, account_id, kind)` 为幂等键，已成功落盘的跳过。
- **只采 `status = verified` 的账号。**
- User-Agent 注明研究用途与联系邮箱（人工在配置里填）。

### 5.2 魔搭
1. 枚举：对每个账号翻页，直到累计条数等于接口返回的总数。
2. **截断兜底（R9）**：若 P0-1 确认列表有上限，则对同一主体在 Hugging Face 上列出的每个模型名，直接请求魔搭详情接口 `/{魔搭账号}/{同名}`；返回 200 的补入清单，来源标 `probe_by_hf_name`。兜底后该账号的 `quality_flag` 记 `list_truncated`，并在质量页显示“魔搭清单可能不全”。只在魔搭发布、Hugging Face 没有同名的模型，这种方式找不到，必须如实说明。
3. 详情：逐个取详情并保存完整 JSON。
4. 字段：下载量、Star、更新时间、协议、`Architectures`、`Domain`、`BackendSupport`、README 正文。结构化字段可能为空而 README 里有部署说明，所以部署适配要“结构化字段 + README”双层解析，取较大值写入 `backends_final`。
5. 数据集：按 P0-3 的结论执行；不支持则记录，并在看板注明“魔搭数据集未纳入”。

### 5.3 Hugging Face
1. `list_models(author=…, full=True)`、`list_datasets(author=…)`、`list_spaces(author=…)`。
2. 对每个模型取 `model_info`：下载量、点赞、标签、任务类型、文件列表（判断有无权重文件与 `.safetensors`）、卡片元数据（协议、`base_model`、结构化评测）、参数量。
3. 衍生模型数：按 P0-6 的结论，对每个主体下载量前 N（默认 30）的基座模型统计，写入 `derivative_count`。不得用 `spaces` 数组长度代替，该数组在默认响应里会被截断。
4. 下载量的时间窗按 P0-7 的结论写入 `downloads_window`。

### 5.4 GitHub 与 OpenDigger
1. GitHub：列出组织下的公开仓库，取 Star、Fork、最近推送时间、协议、topics、描述。
2. 只对 Star 不少于 50（阈值可配）的仓库取 README 和 OpenDigger 数据，其余只留基础信息。
3. OpenDigger：取 `openrank.json`、`activity.json`，用断面所在月份；该月没有数据则用最近一个月并记入 `period_used`。404 记 `od_status = not_found`，不补 0。
4. 贡献者与参与者数：优先用 OpenDigger（以 P0-9 查到的文件为准），取不到时用 GitHub 贡献者接口近似，并在 `contributors_source` 标明。
5. 工具类别：只按仓库名、topics、描述三个短字段的关键词判定 `tool_category`（评测、训练微调、推理部署、智能体），关键词表放在 `scoring.yaml`。

### 5.5 政务外挂与人工填报
- `config/gov_external/*.csv`，统一列：`metric_no, entity_id, sector_id, value, unit, source_name, source_url, as_of`。来源链接与截至日期必填，缺则拒绝入库。首批建议：网信浙江备案清单（指标 14）、省经信厅“人工智能＋制造”揭榜挂帅名单（指标 20）、算力相关公开数据（指标 4）。
- `config/manual_metrics.csv`，列：`metric_no, entity_id, value, basis, filled_by, filled_at`。用于指标 1、2 以及人工导入的公开榜单成绩（指标 8、9、11）。`basis` 必填，写明依据。

---

## 6. 数据处理

### 6.1 账号归属（R6）
1. Agent 在 P0-11 为每个账号找证据，三类之一即可：
   - `official_link`：平台上的组织主页链接到该主体的官方域名；
   - `backlink`：主体官网、官方文档或已核验的官方 GitHub 仓库里出现了该账号的链接；
   - `official_release`：主体或主管部门的官方发布中写明了该账号地址。
2. Agent 只负责填 `evidence_type` 和 `evidence_url`，**不得自行把状态改为 `verified`**。人工审阅 `reports/account_evidence.csv` 后确认。
3. 找不到证据的保持 `unverified`，不采集，并列在质量页。
4. 名单之外的新账号（如高校课题组、创业团队）不自动加入，输出到 `reports/candidate_accounts.csv` 等人工决定。

### 6.2 跨平台归并（R7、R4）
1. **只归并同一主体下、仓库名完全相同（忽略大小写）的条目**，赋予同一个 `canonical_id`。名称不同的一律不合并，哪怕只差一个后缀。
2. 仓库名带量化或格式后缀（GGUF、AWQ、GPTQ、INT4、INT8、FP8 等，词表放在配置里）的记为变体：`variant_of` 指向去掉后缀后的同主体模型；找不到对应原模型的，`variant_of` 留空并按普通模型处理。
3. “模型数”一律按 `canonical_id` 去重、且不含变体来计。
4. **下载量和点赞不跨平台相加。** 每个平台条目保留自己的数值和平台内分位数；需要跨平台比较时只用分位数。

### 6.3 赛道分类（R5）

**基本规则**
- 每个资产恰好一个主赛道（`is_primary = true`），可以另有若干副赛道。供给密度和数量统计只用主赛道。
- 只有 `review_status` 为 `auto` 或 `confirmed` 的标签计入统计。

**判定顺序**
1. **通用基座优先**：`is_llm_type = true` 的模型，主赛道默认为 `general_foundation`，状态 `auto`。通用的图文多模态模型也在此列，它的“多模态”属性记在 `modality` 字段，不因此归入视觉智能赛道。
2. **结构化标签**：任务类型或标签命中 `dim_sector.structured_tags`（如目标检测、图像分割、机器人、蛋白质相关任务）→ 该赛道候选，置信度 0.9。
3. **短字段匹配**：对仓库名、标签、一句话简介用 `short_regex` 匹配 → 候选，置信度 0.7。第 1 步判为通用基座的模型若在这一步命中（如名称含 Med、Ocean、Geo 这类领域词），主赛道改为命中的垂直赛道候选。
4. **README 匹配**：对 README 前 3000 字符用 `readme_regex` 匹配，**至少命中两个不同的词**才产生候选，置信度 0.4。README 匹配只产生候选，永远不直接生效。
5. 都不命中且不是通用基座的 → `unclassified`。

**所有垂直赛道候选都要人工确认。** 为了让工作量可控，按“主体 × 赛道 × 命中规则”成组输出到 `reports/sector_review_{snapshot_id}.csv`，每组给出数量和 5 个样例，人工对整组填 `confirmed` 或 `rejected`，也可对单条改判；`make import-review` 导回。未确认的保持 `pending`，暂按 `unclassified` 统计，数量显示在质量页。

**词表导入校验（不通过即报错）**
- 正则必须能编译，每个备选词都要带词边界 `\b`。
- 以下泛词在任何正则中禁用：`pipeline`、`agent`、`coding`、`vision`、`llm`、`moe`、`tool-use`、`materials`、`carbon`、`foundation model`。它们描述的是通用技术，不指向具体行业。
- 长度不足 3 个字符的词（如 `vl`、`eda`）只允许出现在 `short_regex`，不得用于 README。
- 导入后在 30 条人工标注样本上试跑，输出每个赛道的命中情况供人工查看。

---

## 7. 指标测算（R1、R2、R3、R4）

**总原则**：三维度得分只有一个来源——24 项指标。先在资产上算“分项事实”，再汇总成主体级的 24 项指标，最后把每个维度下可用的指标取平均。资产和赛道不出合成分。所有参数放在 `config/scoring.yaml`，代码不得写死。

### 7.1 资产级分项与适用范围

| 分项字段 | 含义 | 适用范围 | 不适用时 |
| --- | --- | --- | --- |
| `license_class` | 协议类别：宽松（MIT、Apache-2.0、BSD）、受限、未声明 | 全部资产 | — |
| `is_llm_type` | 是否为语言类或图文类生成模型，由任务类型判定，列表放在配置里 | 模型 | NULL |
| `modality` | 模态类别，八选一：文本、图文理解、图像视频生成、语音、三维空间、机器人、生物与科学、时序表格；映射表放在配置里，判不出为 NULL | 模型 | NULL |
| `backends_final` | 支持的推理部署后端数（vLLM、SGLang、Ollama、TGI 等），封顶 3 | **仅 `is_llm_type` 的模型** | NULL |
| `chip_hit` | README 是否提到国产芯片适配（词表放在配置里） | 仅 `is_llm_type` 的模型 | NULL |
| `tool_calling_hit` | README 是否提到函数调用、MCP、`tool_calls` | 仅 `is_llm_type` 的模型 | NULL |
| `has_safetensors` | 是否提供 safetensors 格式权重 | **仅 `has_weights` 的模型** | NULL |
| `code_link_hit` | README 是否链接到该主体已核验的 GitHub 仓库 | 模型 | NULL |
| `has_structured_eval` | 卡片元数据里是否有结构化评测结果 | 模型（HF） | NULL |
| `derivative_count` | 以它为基座的衍生模型数 | 主体下载量前 N 的基座模型（HF） | NULL |
| `pct_downloads`、`pct_likes` | 在同平台、同资产类型的全部种子资产中的分位数 | 全部资产 | — |

这样，一个蛋白质模型不会因为“不支持 vLLM”被扣分，一个数据集也不会因为“没有 safetensors”被扣分——这些项对它们根本不计算。

### 7.2 24 项指标的定义（主体级）

记号：“模型”指该主体在本断面按 `canonical_id` 去重、不含变体的模型；“LLM 类模型”指其中 `is_llm_type` 为真的；“前 N 基座”指 Hugging Face 上下载量前 N（默认 30）且不是别人衍生品的模型。

状态含义：
- `scored`：开源数据直接测到；
- `proxy`：用开源数据做的代理，含义比原指标窄，看板必须标明；
- `external`：来自政务外挂数据；
- `manual`：来自人工填报；
- `missing`：没有数据。

| 序号 | 指标 | 来源 | 原始值的定义 | 标度 |
| --- | --- | --- | --- | --- |
| 1 | 人工智能开源框架 | manual | 人工认定的该主体自研开源框架或基础库数量；未填为缺失 | rank |
| 2 | 计算架构 | manual | 人工认定的原创模型架构数量；未填为缺失 | rank |
| 3 | 适配国产芯片 | proxy | LLM 类模型中 `chip_hit` 为真的占比 | share |
| 4 | 智能算力资源 | external | 政务数据 | — |
| 5 | 高质量数据集 | scored | 公开数据集数量（跨平台同名去重） | rank |
| 6 | 尖端人才数量 | proxy | 开发者级 OpenRank 高于配置阈值的贡献者数；P0-9 查明该数据不可得则为缺失 | rank |
| 7 | 大模型团队规模 | proxy | 近 3 个月在入选仓库有提交的去重贡献者数 | rank |
| 8 | 语言能力 | manual | 只接受人工导入的公开榜单成绩；若 P0-12 确认结构化评测字段可得，且同一评测集覆盖不少于 5 个主体，可改为直测；否则缺失 | rank |
| 9 | 推理能力 | manual | 同上 | rank |
| 10 | 跨模态能力 | proxy | 已发布模型覆盖的模态类别数 ÷ 8（界面称“模态覆盖度”） | share |
| 11 | 生成能力 | manual | 同指标 8 | rank |
| 12 | 综合能力 | proxy | 近 90 天新发布的模型数（界面称“迭代活跃度”） | rank |
| 13 | 数据安全 | proxy | 模型中明确声明了协议的占比 | share |
| 14 | 内容安全 | external | 该主体在网信部门备案清单中的备案数 | — |
| 15 | 模型安全 | proxy | 有权重文件的模型中 `has_safetensors` 为真的占比 | share |
| 16 | 模型社区活跃度 | scored | 见下方“指标 16 的算法” | rank |
| 17 | 模型代码开放 | proxy | 前 N 基座中 `code_link_hit` 为真的占比 | share |
| 18 | 工具全链条开放 | proxy | 入选仓库覆盖的工具类别数 ÷ 4 | share |
| 19 | 模型开发者数量 | scored | 近 3 个月在入选仓库参与 Issue、PR、提交的去重人数；若只能用 GitHub 接口近似则标为 proxy | rank |
| 20 | 模型应用企业数 | external | 政务数据 | — |
| 21 | 衍生行业模型数 | scored | 前 N 基座的 `derivative_count` 之和 | rank |
| 22 | 模型使用成本 | proxy | 前 N 基座中存在官方量化变体的占比 | share |
| 23 | 模型平台能力 | scored | LLM 类模型的 `backends_final` 平均值 ÷ 3 | share |
| 24 | 模型插件增强 | proxy | LLM 类模型中 `tool_calling_hit` 为真的占比 | share |

**标度**
- `share`：得分 = 占比 × 100。绝对值，跨断面可比。
- `rank`：得分 = 该主体的原始值在开源直测池全部有值主体中的分位数 × 100（并列取平均名次）。相对值，主体少时基本等同于名次，名单变了分数会变。

**样本保护**
- 占比类指标的分母（适用资产数）少于 3 时，记为缺失，备注写“适用资产不足”。
- 名次类指标有值的主体少于 5 个时照常计算，但备注写“参比主体不足 5 个”。

**指标 16 的算法（R4）**
对该主体有已核验账号的每个平台：分别把主体在该平台的点赞（或 Star）合计、下载量合计，在主体之间求分位数，两者取平均，得到该平台的分数；再对各平台的分数取平均。GitHub 只有 Star，没有下载量，就只用 Star。任何一步都不把不同平台的数相加。

**指标 7 与 19 高度相关**，两者分属不同维度，各算各的；在 24 项页面的说明里注明这一点。

### 7.3 三维度得分

- 维度得分 = 该维度下状态为 `scored` 或 `proxy` 的指标得分的算术平均。
- `external` 和 `manual` 的指标**不进维度得分**，在看板单独展示。原因：这类数据通常只有部分主体有，混进去会让主体之间不可比。
- 一个维度下可用指标少于 3 项时，该维度得分记为 NULL，界面显示“可测项不足”。
- 每个维度得分都带 `n_used / n_total`（用了几项、该维度共几项），界面必须一起显示。
- 政务外挂对比池的主体不算维度得分。
- 权重默认相等，可在配置里改；改了要写入 `snapshot_meta.note`。

预期情况（以实测为准）：创新生态维度可用项最多；技术创新维度的可用项主要是模态覆盖度、迭代活跃度、协议声明率、安全格式率，都是代理，**不代表模型能力高低**，界面和报告里都要说清楚。

### 7.4 赛道统计

赛道只出事实，不出合成分：
- `n_primary`：主赛道为该赛道的模型数；`n_multi`：含副赛道的模型数；`n_entities`：涉及的主体数。
- `supply_density = n_primary ÷ 全省模型总数`。
- `permissive_share`、`chip_share`、`safetensors_share`：赛道内相应分项的占比，适用范围同 7.1。
- `low_sample`：`n_primary < 5`。此时三个占比不计算。
- `gap_flag`：供给密度低于配置阈值（默认 5%），且该赛道在政策文件中被点名或在 `fact_gov` 中有示范项目记录。`gap_reason` 写明密度、阈值和依据的文件名。
- 模型数受“一家发几十个尺寸”影响很大，所以展示赛道时 `n_entities` 必须与 `n_primary` 并列。

---

## 8. 质量保障

### 8.1 自动校验（`make qa`，不通过则 `qa_status = fail`）
- 完整性：每个已核验账号在对应平台至少有一条成功的采集记录；列表条数与总数一致，或已标 `list_truncated`。
- 唯一性：`fact_asset` 主键不重复；同一 `canonical_id` 下主体一致、仓库名一致（忽略大小写）。
- 取值：下载量、点赞不为负；更新时间不早于创建时间；创建时间不晚于断面参照时间；所有得分在 0–100 之间。
- 适用性：非 LLM 类模型的 `backends_final`、`chip_hit`、`tool_calling_hit` 必须为 NULL；无权重文件的模型 `has_safetensors` 必须为 NULL。
- 不相加：代码检索不得出现跨平台下载量求和（用单元测试约束汇总函数）。
- 词表：通过 6.3 的导入校验。
- 回归：对 3 个基准模型（建议 `Qwen/Qwen2.5-7B-Instruct`、`deepseek-ai/DeepSeek-R1`、`inclusionAI/Ling-3.2-air`）人工核对原始字段。

### 8.2 人工环节
| 环节 | 内容 | 门槛 |
| --- | --- | --- |
| 账号核验 | 审阅全部账号证据 | 全部有结论 |
| 赛道确认 | 审阅全部垂直赛道候选组 | `pending` 数为 0 或已在报告中说明 |
| 抽检归并 | 随机 20 组 | 无错误合并 |
| 抽检通用基座 | 随机 30 个被自动判为通用基座的模型 | 错判不超过 3 个，否则调整 6.3 第 1 步的任务类型列表 |

结果写入 `reports/qa_{snapshot_id}.md`。

### 8.3 已知风险
| 风险 | 处理 |
| --- | --- |
| 魔搭列表截断 | 5.2 的兜底，并如实标注 |
| 魔搭结构化字段为空 | README 兜底解析 |
| 垂直赛道样本少 | `low_sample`，只报数量和主体数，不做比较 |
| OpenDigger 没有收录某仓库 | 标 `not_found`，不补 0 |
| 各平台下载量口径不同 | 只在平台内比较 |
| 名单变化导致名次类得分变化 | 名单带版本号；跨断面对比时提示 |
| 代理指标被误读为原指标 | 界面强制标注，报告中分开陈述 |

---

## 9. 服务接口

FastAPI 只读接口。所有返回都带 `snapshot_id` 和 `data_note`（口径提示文字）。

| 路径 | 说明 | 主要内容 |
| --- | --- | --- |
| `GET /snapshots` | 断面列表 | 断面日、采集起止时间、`offset_days`、`qa_status`、提示项数、`seed_version` |
| `GET /overview` | 总览 | 主体数、模型数、数据集数、各平台的下载量与点赞（分开给，各带口径）、24 项里各状态的项数、待确认赛道标签数 |
| `GET /entities` | 主体列表 | 三维度得分（各带 `n_used`、`n_total`）、模型数、数据集数、近 90 天发布数、衍生模型数、贡献者数、`cluster_4`、`pool_type` |
| `GET /entities/{id}` | 主体详情 | 账号与核验证据、24 项指标、资产列表、仓库健康、政务数据 |
| `GET /sectors` | 赛道统计 | `stat_sector` 全部字段，加 `display_name`、`cluster_4`、`cluster_15` |
| `GET /sectors/matrix` | 赛道 × 主体 | 各格的主赛道模型数 |
| `GET /assets` | 资产明细 | 支持按主体、赛道、平台、类型、关键词筛选，排序，分页；返回 7.1 的分项、赛道及命中依据、确认状态、各平台数值 |
| `GET /metrics24` | 24 项指标 | 支持 `entity=all` 返回各指标的状态分布；单主体返回原始值、得分、状态、定义、来源、`fill_hint` |
| `GET /provenance` | 得分依据 | 入参为指标或维度及主体，返回定义、原始值、分母、参比主体数、所用字段与平台 |
| `GET /quality` | 数据质量 | 校验项结果、各平台采集统计、失败明细、未核验账号、待确认标签数、人工环节结果 |
| `GET /export` | 导出 | 任意表的 CSV |

---

## 10. 运行、存储与调度（R8）

### 10.1 命令
```
make probe                         # Phase 0
make init                          # 建库、导入并校验配置
make collect SNAP=2026-11-25       # 采集，可加 PLATFORM=hf，支持断点续跑
make build SNAP=2026-11-25         # normalize → resolve → classify → metrics → aggregate
make review-export / import-review # 导出、导回赛道确认表
make qa SNAP=2026-11-25
make archive SNAP=2026-11-25       # 导出持久层
make restore                       # 由持久层重建 DuckDB
make serve                         # 启动接口与前端
```

### 10.2 存储规则
- **构建与服务隔离**：`make build` 写入 `zj_oss.build.duckdb`，完成并通过校验后用原子重命名替换 `zj_oss.duckdb`。接口进程以只读方式打开数据库，发现文件变更后重新打开。任何时候不允许两个进程同时写。
- **历史断面的持久层**：每个通过校验的断面执行 `make archive`，把该断面的全部表导出为 `data/snapshots/{snapshot_id}/*.parquet`，原始层打包为 `raw.tar.gz`，连同当时的配置文件副本一起保存。DuckDB 文件视为可随时由持久层重建的缓存。
- **持久层放在哪里由人工决定**（第 12 节），可选：独立的数据仓库（大文件用 Git LFS）、对象存储、或本地加异地备份。
- **不得把 GitHub Actions 的 artifact 当作长期存储**。artifact 有保留期限（具体天数以 GitHub 当前文档和仓库设置为准），只能用作任务之间的中转。
- 历史断面只增不改。发现错误需要重算时，用新的代码版本重建并在 `snapshot_meta.note` 记录，原持久层另存不删。

### 10.3 定时
迁到 GitHub Actions 后：每月一次；采集、构建、归档分成三个任务；归档任务把持久层推送到 10.2 选定的位置；Token 放在 Secrets。赛道确认是人工环节，所以定时任务跑完后断面状态为“待确认”，人工导回确认表后再执行校验和归档。

### 10.4 合规
- 遵守各平台服务条款，限速访问。
- 只保存公开元数据与 README；贡献者只存计数，不存个人信息。
- 对外发布前人工复核涉及企业的表述，“未监测到公开开源资产”不得写成“能力不足”。

---

## 11. 任务清单与验收

| Phase | 任务 | 验收标准 |
| --- | --- | --- |
| 0 | 接口探测 | 探测报告完整，P0-1 至 P0-12 均有结论 |
| 1 | 建库、导入配置、账号核验 | 配置通过校验；账号证据表已由人工确认；**暂停点** |
| 2 | 采集器 | 对 3 个基准主体采集成功，原始文件落盘，无静默失败 |
| 3 | 归并与赛道分类 | 通过 8.1 的唯一性校验；赛道确认表已导出；**暂停点**，等人工确认后导回 |
| 4 | 24 项指标与三维度 | 对 1 个主体人工手算全部可用指标，与程序结果一致；适用性校验通过；没有把 NULL 当 0 |
| 5 | 政务外挂与人工填报导入 | 至少完成备案清单与揭榜挂帅名单两项，来源与日期齐全 |
| 6 | 接口与前端 | 通过 13.13 的前端验收清单 |
| 7 | 全量断面与归档 | 校验通过或例外已登记；`make archive` 后删除 DuckDB 文件再 `make restore`，结果一致 |

### 11.1 第一轮最小范围
先跑 6 个主体：阿里云、深度求索、蚂蚁、群核科技、宇树科技、西湖大学。它们覆盖了通用基座、多模态、空间智能、具身智能、生命科学，能把 7.1 的适用范围规则都测到。跑通后再扩到全部名单。

### 11.2 文档偏差登记（Agent 填写）
| 日期 | 本文的假设 | 实测结果 | 处理 |
| --- | --- | --- | --- |
| | | | |

---

## 12. 必须由人工决定的事项

1. 账号核验结论（6.1）。
2. 名单外候选账号是否纳入。
3. 赛道候选组的确认（6.3）。
4. 指标 1、2 的人工填报，以及是否导入公开榜单成绩用于指标 8、9、11。
5. 持久层的存放位置（10.2）。
6. 配置里的阈值：供给缺口阈值、前 N 基座的 N、仓库 Star 门槛。
7. 界面标题、落款单位、默认散点图坐标（13.14）。

---

## 13. 前端设计

本节规定界面长什么样、怎么交互。数据口径以第 7、9 节为准。

### 13.1 设计定位

这是给课题组和政策研究人员读的研究工具，不是展厅大屏。五条硬规则：

1. **浅色、可打印**。图表要截图进报告和 PPT，所以白底深字，不做深色大屏、渐变发光、3D 图表、数字滚动动画。
2. **每个得分都能追到来源**。一步之内能看到定义、原始值、分母、参比主体数、数据来自哪个平台。
3. **不确定性要看得见**。缺失、代理、人工、截断、小样本、待确认，都有固定的文字标识，不只靠颜色。
4. **不暗示好坏**。名次类得分是相对的，所以不用红绿表示高低，文案不出现“领先”“落后”。
5. **密度优先**。读者会逐行看表，行高紧凑，一屏尽量放下完整对比。

### 13.2 技术栈

| 项 | 选型 | 说明 |
| --- | --- | --- |
| 构建 | Vite + React + TypeScript | 产物是静态文件，由 FastAPI 托管 |
| 样式 | Tailwind CSS + CSS 变量 | 颜色、字号、间距只能引用 13.3 的变量，组件里不得写色值 |
| 图表 | Apache ECharts | 统一主题文件 `theme/zjoss.ts` |
| 请求 | TanStack Query | 缓存键包含断面 |
| 表格 | TanStack Table | 排序、分页、列显隐 |
| 路由 | React Router | 筛选状态全部写进地址 |
| 图标 | Lucide | 线性，16 或 20 像素 |

约束：不套用现成组件库的整套视觉；不加载外部字体和 CDN 资源，内网离线可用；各库版本由 Agent 初始化时取当时的稳定版并锁定。

```
web/src/
├─ theme/ (tokens.css, zjoss.ts, sectorColor.ts)
├─ api/ (client.ts, types.ts, hooks.ts)
├─ components/
├─ charts/ (ScatterEntities, SectorBars, SectorMatrix, MetricCoverage, TrendLine)
├─ pages/ (Overview, Entities, EntityDetail, Sectors, Metrics24, Assets, Quality, Compare)
├─ lib/ (format.ts, url.ts, export.ts)
└─ locales/zh.ts
```

### 13.3 设计变量

#### 13.3.1 颜色

```css
:root{
  --bg-page:#F6F7F9; --bg-surface:#FFFFFF; --bg-subtle:#F0F2F5;
  --border:#C9CFD8; --border-subtle:#E4E7EC;
  --text-1:#1B2330; --text-2:#556070; --text-3:#636D7D;
  --accent:#1F4E8C; --accent-bg:#EAF1FA;

  --warn-fg:#7A4F00;   --warn-bg:#FFF4D6;
  --danger-fg:#9B2C2C; --danger-bg:#FDECEC;
  --ok-fg:#1E6B4A;     --ok-bg:#E6F4EC;
  --info-fg:#1F4E8C;   --info-bg:#EAF1FA;

  /* 赛道色：色相对应四大产业群，同色相内的深浅对应具体集群 */
  --it-1:#1F4E8C;    --it-2:#3F7FD0;
  --equip-1:#0B6E66; --equip-2:#1F9488; --equip-3:#5E8F1F;
  --health-1:#8A3A88;--health-2:#B8559F;
  --chem-1:#B3540E;
  --none:#7B8494;

  /* 连续色阶，单一蓝色由浅到深 */
  --seq-1:#EEF3FA; --seq-2:#C9DAF0; --seq-3:#93B7E2; --seq-4:#3F74B5; --seq-5:#1F4E8C;
}
```

**赛道取色**（`sectorColor.ts`，不得写死赛道 ID）：
1. 按接口返回的 `cluster_4` 映射色相：新一代信息技术 → `it`，高端装备 → `equip`，现代消费与健康 → `health`，绿色石化与新材料 → `chem`；
2. 同色相内按 `sector_id` 字典序依次取 1、2、3 档；
3. `general_foundation` 固定用 `--it-1`，`unclassified` 固定用 `--none`；
4. 档数不够时循环使用并叠加斜线纹理，同时在控制台告警。

同色相内相邻的颜色比较接近，所以条形图和矩阵必须直接标赛道名，不能只靠图例。

**指标状态的表达**（对应 `metric_entity.status`）：

| 状态 | 标签文字 | 图形 | 颜色 |
| --- | --- | --- | --- |
| scored | 直测 | 实心条 | `--accent` |
| proxy | 代理 | 斜线纹理条加虚线框 | `--accent` |
| external | 外挂 | 空心条加实线框 | `--equip-1` |
| manual | 人工 | 空心条加点线框 | `--health-1` |
| missing | 缺失 | 无条，显示“—” | `--text-3` |

平台不用品牌色，统一用中性描边标签 `MS`、`HF`、`GH`。

**对比度**（按 WCAG 相对亮度公式实算；文字门槛 4.5，图形门槛 3）：

| 用途 | 前景 | 背景 | 对比度 | 门槛 |
| --- | --- | --- | --- | --- |
| 正文主色 text-1 | `#1B2330` | `#FFFFFF` | 15.79 | ≥ 4.5 |
| 正文次色 text-2 | `#556070` | `#FFFFFF` | 6.38 | ≥ 4.5 |
| 辅助文字 text-3 | `#636D7D` | `#FFFFFF` | 5.23 | ≥ 4.5 |
| 辅助文字 text-3 / 页面底 | `#636D7D` | `#F6F7F9` | 4.88 | ≥ 4.5 |
| 强调色 accent | `#1F4E8C` | `#FFFFFF` | 8.31 | ≥ 4.5 |
| 白字 / accent 底 | `#FFFFFF` | `#1F4E8C` | 8.31 | ≥ 4.5 |
| warn 文字 / 底 | `#7A4F00` | `#FFF4D6` | 6.51 | ≥ 4.5 |
| danger 文字 / 底 | `#9B2C2C` | `#FDECEC` | 6.59 | ≥ 4.5 |
| ok 文字 / 底 | `#1E6B4A` | `#E6F4EC` | 5.68 | ≥ 4.5 |
| info 文字 / 底 | `#1F4E8C` | `#EAF1FA` | 7.31 | ≥ 4.5 |
| 图形 it-1 | `#1F4E8C` | `#FFFFFF` | 8.31 | ≥ 3 |
| 图形 it-2 | `#3F7FD0` | `#FFFFFF` | 4.07 | ≥ 3 |
| 图形 equip-1 | `#0B6E66` | `#FFFFFF` | 6.11 | ≥ 3 |
| 图形 equip-2 | `#1F9488` | `#FFFFFF` | 3.72 | ≥ 3 |
| 图形 equip-3 | `#5E8F1F` | `#FFFFFF` | 3.87 | ≥ 3 |
| 图形 health-1 | `#8A3A88` | `#FFFFFF` | 6.90 | ≥ 3 |
| 图形 health-2 | `#B8559F` | `#FFFFFF` | 4.34 | ≥ 3 |
| 图形 chem-1 | `#B3540E` | `#FFFFFF` | 5.01 | ≥ 3 |
| 图形 none | `#7B8494` | `#FFFFFF` | 3.77 | ≥ 3 |
| 色阶 1 档深字 | `#1B2330` | `#EEF3FA` | 14.17 | ≥ 4.5 |
| 色阶 2 档深字 | `#1B2330` | `#C9DAF0` | 11.11 | ≥ 4.5 |
| 色阶 3 档深字 | `#1B2330` | `#93B7E2` | 7.60 | ≥ 4.5 |
| 色阶 4 档白字 | `#FFFFFF` | `#3F74B5` | 4.80 | ≥ 4.5 |
| 色阶 5 档白字 | `#FFFFFF` | `#1F4E8C` | 8.31 | ≥ 4.5 |


`--border` 对白底只有约 1.6，只用作分隔线；需要被读到的边界用 `--accent` 或 `--text-2`。

#### 13.3.2 字体与字号

```css
--font-sans: -apple-system,"PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Segoe UI",sans-serif;
--font-mono: "SF Mono","Cascadia Mono",Consolas,"Noto Sans Mono CJK SC",monospace;
```

| 名称 | 字号 / 行高 | 字重 | 用途 |
| --- | --- | --- | --- |
| `text-display` | 28 / 36 | 600 | 总览卡片数字 |
| `text-h1` | 20 / 28 | 600 | 页面标题 |
| `text-h2` | 16 / 24 | 600 | 区块标题 |
| `text-body` | 14 / 22 | 400 | 正文、表格 |
| `text-small` | 12 / 18 | 400 | 口径说明、轴标签、标签 |

数字列用等宽数字并右对齐；资产 ID、账号、备案号用等宽字体；最小字号 12 像素。

#### 13.3.3 间距、圆角、阴影

间距只用 4 的倍数（4、8、12、16、24、32）；卡片内边距 16，区块间距 24。圆角：卡片 6，标签与按钮 4。不用阴影，层级靠 1 像素边框和底色区分，只有浮层用 `0 4px 16px rgba(27,35,48,.12)`。过渡只用 120 毫秒的透明度变化；图表关闭入场动画，避免截图截到中间帧。

### 13.4 全局框架

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 浙江省大模型开源生态监测   断面 [2026-11-25 ▾]  采集于 11-27  晚 2 天  ● 有 3 项提示 │ 顶栏 48
├──────────┬───────────────────────────────────────────────────────────────────┤
│ 总览      │ 页面标题                                    [导出 CSV] [导出图片]   │
│ 主体对比  │ 口径提示条                                                         │
│ 赛道供给  │ ┌───────────────────────────────────────────────────────────────┐ │
│ 24项指标  │ │                         页面内容                               │ │
│ 资产明细  │ └───────────────────────────────────────────────────────────────┘ │
│ 断面对比  │                                                                   │
│ ──────── │                                                                   │
│ 数据质量  │                                                                   │
└──────────┴───────────────────────────────────────────────────────────────────┘
 侧栏 200            内容区最大宽度 1440，左右内边距 24
```
（图中日期与数字为版式示意。）

- 顶栏固定。切换断面后全站数据随之切换。`offset_days` 大于 0 时在断面旁显示“晚 x 天”。
- 质量徽标三态：通过、有 N 项提示、未通过，各有图标和文字，点击进入数据质量页。
- 断面未通过校验时，内容区顶部出现不可关闭的提示条：“本断面未通过质量校验，数据仅供调试，不可引用。”
- 断面有待确认的赛道标签时，赛道相关页面顶部出现提示条：“有 N 个资产的赛道标签待人工确认，暂计入未分类。”
- 口径提示条渲染接口返回的 `data_note`，可折叠。
- 只有一个断面时，“断面对比”置灰并说明原因。
- 响应式：1280 以上完整布局；1024–1279 侧栏收为图标栏；1024 以下侧栏变抽屉、栅格变单列、表格横向滚动。

### 13.5 通用组件

| 组件 | 作用 | 规则 |
| --- | --- | --- |
| `StatCard` | 总览数字卡 | 标题、数字、一行口径小字；缺失显示“—”并说明原因 |
| `ScoreCell` | 得分单元格 | 数字加迷你条，下方小字 `n_used/n_total`；得分为空时显示“可测项不足”；点击打开依据浮层 |
| `ProvenancePopover` | 得分依据浮层 | 固定四段：定义、原始值与分母、参比主体数或适用资产数、所用字段与平台 |
| `StatusTag` | 五种指标状态 | 文字加 13.3.1 规定的图形 |
| `ScaleTag` | 标度 | “占比”或“名次”；名次类悬停说明“名单变化会使分数变化” |
| `SampleChip` | 样本量 | 形如 `n=3`；样本不足时为提示色并带文字 |
| `GapFlag` | 供给缺口 | 图标加文字，悬停显示 `gap_reason` |
| `ReviewTag` | 赛道确认状态 | 自动、已确认、待确认 |
| `PlatformTag` | MS、HF、GH | 中性描边 |
| `SectorDot` | 赛道色点加名称 | 始终带文字 |
| `DataNote` | 口径提示条 | 见 13.4 |
| `FilterBar` | 筛选条 | 同步到地址 |
| `DataTable` | 表格 | 见 13.8 |
| `ChartFrame` | 图表外框 | 标题、口径副标题、“导出图片”“查看数据”、底部来源行 |
| `EmptyState`、`ErrorState`、`Skeleton` | 状态 | 见 13.9 |
| `Drawer` | 右侧抽屉 | 宽 560，用于资产详情 |

`ChartFrame` 底部来源行固定格式：`数据来源：魔搭、Hugging Face、GitHub、OpenDigger ｜ 断面 2026-11-25 ｜ n=…`，导出图片时一并导出。

### 13.6 路由

| 路径 | 页面 |
| --- | --- |
| `/` | 总览 |
| `/entities` | 主体对比 |
| `/entities/:entityId` | 主体详情 |
| `/sectors` | 赛道供给 |
| `/metrics24` | 24 项指标 |
| `/assets` | 资产明细 |
| `/compare` | 断面对比 |
| `/quality` | 数据质量 |

所有页面带 `?snapshot=`，筛选、排序、分页、坐标轴选择都写进地址，链接发给别人能看到同一个视图。

### 13.7 页面规格

#### A. 总览 `/`

```
┌ 数字卡 ×6 ────────────────────────────────────────────────────────────┐
│ 纳入主体数          │ 开源模型数（去重，不含变体） │ 开源数据集数        │
│ 各平台下载量（分列） │ 各平台点赞（分列）          │ 24 项指标可测情况    │
└───────────────────────────────────────────────────────────────────────┘
┌ 赛道供给概览（横向条形，占 8/12）────────┐┌ 需要关注（占 4/12）────────┐
│ 每个赛道一条，长度为模型数，条末标数量、  ││ · 供给缺口的赛道            │
│ 占比和涉及主体数                         ││ · 样本不足的赛道            │
│ 样本不足的条用斜线纹理                   ││ · 待确认标签数、未核验账号数 │
│                                          ││ · 采集截断或失败数          │
└──────────────────────────────────────────┘└─────────────────────────────┘
┌ 主体一览（表格，前 10 行，可查看全部）────────────────────────────────┐
```

- 下载量和点赞的卡片按平台并排显示，各带自己的口径小字（如“近 30 天”“累计”），**不显示合计**。
- “24 项指标可测情况”卡显示：直测几项、代理几项、外挂几项、人工几项、缺失几项。
- “需要关注”没有内容时显示“本断面无提示项”，不隐藏区块。

#### B. 主体对比 `/entities`

```
┌ 筛选：赛道[多选]   横轴[▾]   纵轴[▾]   气泡大小[▾] ───────────────────┐
┌ 散点图（占 7/12）────────────────────────┐┌ 主体表（占 5/12）──────────┐
│ 横轴默认：技术创新能力得分                ││ 主体│自主可控│技术创新│生态 │
│ 纵轴默认：创新生态成熟度得分              ││ 每格是 ScoreCell，带 n/N    │
│ 气泡面积默认：模型数                      ││ 悬停行与图中气泡联动        │
│ 颜色：主体所属产业群                      ││                             │
│ 气泡直接标主体简称                        ││                             │
│ 两条中位数参考线（虚线）                  ││                             │
└──────────────────────────────────────────┘└─────────────────────────────┘
以下主体以闭源为主，未纳入图中：……（可点击进入详情）
```

- 坐标轴可选：三个维度得分、模型数、数据集数、近 90 天发布数、衍生模型数、贡献者数。数量类默认用对数轴，轴标题注明“（对数）”。
- 某维度得分为空的主体不画在用到该维度的图里，在图下列出并说明“可测项不足”。
- 不画四象限底色，不给象限起名字。
- 技术创新能力一栏的表头固定带一个说明图标，内容：“本维度可测项多为代理指标（模态覆盖、迭代活跃等），不代表模型能力高低。”
- 点击气泡或表格行进入主体详情。

#### C. 主体详情 `/entities/:entityId`

```
┌ 主体名   所属集群   备案号   平台账号（PlatformTag，悬停显示核验证据链接）┐
┌ 三个维度得分卡（得分、n_used/n_total、所用指标的小列表）────────────────┐
┌ 标签页：[24 项指标] [资产] [仓库健康] [政务与人工数据] ─────────────────┐
```

- 24 项指标：同 D 页的表，只显示该主体。
- 仓库健康：OpenRank 月度折线，每个仓库一张小图，共用纵轴；OpenDigger 没有收录的仓库在列表里标明，不画空图。
- 政务与人工数据：列出外挂和人工填报的记录，每条带来源链接、截至日期或填报依据。
- 政务外挂对比池的主体只显示“政务与人工数据”一个标签页。

#### D. 24 项指标 `/metrics24`

```
┌ 筛选：主体[单选，默认“全部主体概览”]   只看[全部|直测|代理|外挂|人工|缺失] ┐
┌ 可测情况：一行 24 个小方格，按三个维度分三组，每格用 StatusTag 的图形 ───┐
│ 右侧文字：直测 x 项 · 代理 x 项 · 外挂 x 项 · 人工 x 项 · 缺失 x 项       │
└───────────────────────────────────────────────────────────────────────┘
┌ 分组表格 ─────────────────────────────────────────────────────────────┐
│ ▾ 产业链自主可控（得分 xx，用了 3/7 项）                               │
│   序号│指标│原文属性│状态│标度│原始值│得分│定义（一行）                │
│ ▾ 技术创新能力 …                                                       │
│ ▾ 创新生态成熟度 …                                                     │
└───────────────────────────────────────────────────────────────────────┘
```

- “全部主体概览”下，每个指标显示的是各状态的主体数，不显示得分。
- 外挂和人工的行，得分列留空并注明“不计入维度得分”。
- 缺失的行展开后显示“缺什么”“从哪里补”（来自 `fill_hint`）。
- 代理的行在指标名后用小字显示界面名称，如“跨模态能力（代理：模态覆盖度）”。
- 指标 7 和 19 的行带说明：“两项数据来源相近，高度相关。”
- 可测情况那一行可以单独导出为图片。

#### E. 赛道供给 `/sectors`

```
┌ 计数口径：[主赛道 | 含副赛道]（默认主赛道）─────────────────────────────┐
┌ 赛道条形图（按四大产业群分组，组内按数量降序）────────────────────────┐
│ 新一代信息技术                                                         │
│   通用基座           ████████████████  128 个 · 61.2% · 6 家           │
│   视觉智能与集成电路  ███                19 个 ·  9.1% · 2 家           │
│ 高端装备                                                               │
│   低空与商业航天      ▒                   3 个 ·  1.4% · 1 家  样本不足  供给缺口 │
└───────────────────────────────────────────────────────────────────────┘
┌ 赛道 × 主体矩阵：格内为模型数，底色为五档连续色阶，0 显示为浅灰圆点 ────┐
┌ 赛道分项表：赛道│模型数│主体数│宽松协议占比│国产芯片提及占比│安全格式占比 ┐
```
（图中数字为版式示意，不是真实数据。）

- 每条后面必须同时有模型数、占比、涉及主体数。
- 矩阵色阶按分位数分档，图例标出每档的数值范围；1–3 档用深色字，4–5 档用白字。点击单元格跳到资产明细并带上筛选。
- 样本不足的赛道：条用斜线纹理，分项表里的三个占比显示“—”，排序时排在最后。
- 页面底部固定说明：“开源模型数量少不等于该领域 AI 应用少。闭源部署不在本库监测范围内。”

#### F. 资产明细 `/assets`

- 筛选：搜索（名称或 ID）、主体、赛道、平台、类型、赛道确认状态、是否变体。
- 默认列：名称｜主体｜类型｜赛道（`SectorDot` 加 `ReviewTag`）｜平台｜协议类别｜下载量｜下载分位｜点赞｜衍生数｜部署后端数｜更新时间｜质量标记。
- 下载量一列的表头写明所选平台的口径；同一资产在多个平台都有时，每个平台一行，用缩进表示属于同一个资产。**没有“合并数值”的视图。**
- 不适用的分项显示“不适用”（浅色文字），与“—”（缺失）区分。
- 质量标记非空时显示提示色小标签和具体原因。
- 点击行打开抽屉：

```
┌ 抽屉 560 ──────────────────────────────────┐
│ 资产 ID（等宽）                  [复制]     │
│ 主体 · 类型 · 平台                           │
│ ── 赛道：xxx   ReviewTag                    │
│    命中依据：tag:object-detection（0.9）    │
│ ── 分项（定义列表；不适用的写“不适用”）      │
│ ── 各平台数值（小表，各带口径）              │
│ ── README 摘要（前 600 字，可展开）          │
│ ── 原始记录路径（等宽，可复制）              │
│ [在魔搭打开] [在 Hugging Face 打开]          │
└─────────────────────────────────────────────┘
```

#### G. 数据质量 `/quality`

- 断面信息：断面日、实际采集起止时间、晚于断面的天数、代码版本、名单版本、配置哈希。
- 校验项清单：逐项显示通过、提示或未通过，各带一句说明。
- 账号核验：已核验、未核验、无效三类的数量与清单，已核验的带证据链接。
- 赛道确认：自动、已确认、待确认的数量；待确认按组列出。
- 采集日志：各平台成功、失败、重试数；失败明细可展开；清单被截断的账号单列。
- 人工环节结果：未完成的显示“尚未完成”，不留空。
- 口径说明：下载量定义、断面口径、占比与名次两种标度、归并规则、适用范围规则。文字来自后端。

#### H. 断面对比 `/compare`

- 选择基准断面和对比断面。
- 四张变化卡：新增资产数、消失资产数、主体数变化、可测指标项数变化。
- 指标变化表：默认只列**占比类**指标的变化（跨断面可比）；名次类指标的变化放在折叠区，展开时显示提示“名次类得分受名单影响”。
- 差值用“+3.2”“−1.5”加箭头图标表示，不用红绿。
- 两个断面的名单版本不同时，顶部固定提示：“两个断面的主体名单不同，名次类得分不可直接比较。”

### 13.8 表格与数字格式

**表格**：行高 36；表头小字、次级文字色、浅底、吸顶；文本左对齐，数字右对齐；点击表头在降序、升序、取消之间循环；每页 50 行并显示总数；可显隐列；首列在横向滚动时固定；“导出 CSV”导出当前筛选的全部行。

**数字**（集中在 `lib/format.ts`）：

| 类型 | 规则 | 示例 |
| --- | --- | --- |
| 大数 | 满 1 亿用“亿”，满 1 万用“万”，保留 1 位小数，悬停显示完整数字 | 889.2 万 |
| 得分 | 1 位小数 | 67.3 |
| 百分比 | 1 位小数 | 17.7% |
| 参数量 | 以 B 为单位，不足 1B 用 M | 7.6B |
| 日期 | `YYYY-MM-DD`，按北京时间 | 2026-11-25 |
| 缺失 | “—”，悬停显示原因 | — |
| 不适用 | “不适用” | 不适用 |

真实的 0 显示 `0`；取不到显示“—”；不适用显示“不适用”。三者必须区分。

### 13.9 状态

| 状态 | 表现 |
| --- | --- |
| 加载中 | 骨架屏，形状与最终布局一致 |
| 空结果 | 图标、一句原因、一个动作（如“清除筛选”） |
| 接口错误 | 在该区块内显示说明、状态码和“重试”，不整页空白 |
| 断面未通过校验 | 顶部常驻提示条 |
| 部分缺失 | 区块正常显示，右上角提示标签，点击跳到质量页对应位置 |
| 样本不足 | `SampleChip`、灰显、不参与排序 |
| 可测项不足 | 得分处显示文字，不显示数字 |
| 功能未启用 | 置灰并说明启用条件 |

### 13.10 图表统一规则

- 字体跟随界面，轴标签 12 像素；只保留横向网格线。
- 关闭动画。
- 条形图一律横向，条末直接标数值。
- 不用饼图、环形图、雷达图、仪表盘、词云。
- 类别不超过 6 个时直接标注，不用图例。
- 对数轴在轴标题注明。
- 每张图有“查看数据”，以表格显示图中数据。
- 导出图片为 2 倍像素比、白底，包含标题、口径副标题和来源行。

### 13.11 文案

- 用陈述句，不用宣传词。
- 界面上维度得分旁始终显示所用项数；首次出现名次类得分处说明：“在本期纳入的主体范围内比较得出。”
- 只陈述数值和位次，不写“领先”“落后”“第一”。
- 对企业统一写“未监测到公开开源资产”。
- 代理指标用界面名称，不直接用原指标名，例如写“模态覆盖度”“迭代活跃度”。
- 用词对照：主体（entity）、资产（asset）、赛道（sector）、断面（snapshot）、直测／代理／外挂／人工／缺失（五种状态）、占比／名次（两种标度）、供给密度（supply_density）。

### 13.12 无障碍与打印

- 全部交互可用键盘完成，焦点环为 2 像素强调色，不得去掉。
- 图标按钮带文字说明；状态含义写在文字里。
- 图表带摘要说明，并可通过“查看数据”得到等价表格。
- 打印样式：隐藏侧栏、顶栏、筛选条；表格不截断行；页脚打印断面日与来源行。

### 13.13 前端验收清单（Phase 6）

1. 八个页面可访问，切换断面后数据全部刷新，地址可复现视图。
2. 没有写死的色值；`sectorColor.ts` 除 `general_foundation`、`unclassified` 外不含写死的赛道 ID。
3. 任一得分点击后能看到 13.5 规定的四段依据。
4. 五种指标状态在灰度截图下可区分。
5. 界面任何位置都没有跨平台相加的下载量或点赞。
6. 样本不足、供给缺口、待确认、可测项不足都有文字标识。
7. 0、缺失、不适用三者显示不同。
8. 外挂和人工指标不出现在维度得分的依据里。
9. 每张图可导出带来源行的图片，每张表可导出 CSV。
10. 断面未通过校验时出现常驻提示条。
11. 在 1280 和 1024 两个宽度下布局正常；打印预览可读。
12. 断网环境下页面可完整加载。

### 13.14 留给人工确认

1. 顶栏标题与落款单位的正式名称。
2. 是否需要英文界面（当前只做中文，文案集中在 `locales/zh.ts`）。
3. 散点图默认坐标是否用“技术创新能力 × 创新生态成熟度”。考虑到技术创新维度多为代理指标，也可以改为“模型数 × 创新生态成熟度”。
