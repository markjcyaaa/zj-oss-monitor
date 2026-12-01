# 2026-11-25 断面补充采集与二次分析报告

执行日期：2026-11-30  
目标断面：2026-11-25  
产出目录：`data/supplement_2026-11-25/`  
约束：未修改 `data/zj_oss.duckdb` 与前端代码；网信办备案/登记数据已并入本轮补充成果（见第四节）；接口不通或榜单未收录一律记 NULL。

## 一、总体结论

| 任务 | 实测结果 | 覆盖率 | 主要限制 |
| --- | --- | --- | --- |
| 一、权威评测榜单 | OpenCompass 2 个公开 JSON + CompassArena 接口，5 个开源模型、52 条得分记录（15 条主口径；另含 Arena 2 条辅助） | 3/10 主体有榜单成绩 | LMArena、LiveCodeBench、Open LLM Leaderboard 不可达 |
| 二、HF 衍生模型 | 通过 hf-mirror 代理 HF API，15 个基座、1831 条去重衍生记录（外部开发者 1816 条） | 3/3 组织 | 直连 `huggingface.co` 仍不可达；分布受基座选择影响 |
| 三、魔搭创空间 + Gitee | 9 个已核验魔搭账号、147 个创空间；4 个 Gitee 官方组织、430 个仓库 | 魔搭 6/10 主体；Gitee 3/10 主体 | Gitee API 限流、组织页最多 400 仓；OpenDigger Gitee 0 命中 |
| 补充：政府备案/登记 | 23 期公告、151 条记录（130 个备案模型 + 21 个登记应用）、148 家单位 | 10 家种子主体中 6 家出现 | 公告为图片/附件，已由采集脚本结构化；DeepSeek 等 4 家未匹配 |
| 四、未归类模型细分 | 1202 个全部落类；605 个进入五个中游组件类，597 个信息不足 | 1202/1202 已处理 | 关键词规则，未做人工复核 |

## 二、任务一：公开权威评测榜单

### 2.1 数据源探测

| 数据源 | 状态 | 说明 |
| --- | --- | --- |
| OpenCompass 司南·模型能力综合榜 | 可用 | `https://cdn.opencompass.org.cn/assets/lm/data-lm-ability_official_full.json` |
| OpenCompass 司南·基准任务榜 | 可用 | `https://cdn.opencompass.org.cn/assets/lm/data-lm-ability_benchmark.json` |
| CompassArena 人类偏好榜 | 可用 | `https://opencompass.org.cn/gw/opencompass-be/api/v1/rank/listArenaRankings` |
| LMArena / Chatbot Arena | 不可达 | TLS handshake failed |
| LiveCodeBench | 不可达 | `livecodebench.github.io` TLS 失败 |
| Open LLM Leaderboard | 不可达 | `huggingface.co` TLS 失败 |

OpenCompass 的 `listModelRankings` 接口返回 `A0101 request parameter validation error`，未拿到参数结构；改用其前端公开 CDN JSON 与 Arena 网关接口，数据本身可复核。

### 2.2 浙江主体覆盖

| 主体 | 状态 | 说明 |
| --- | --- | --- |
| 阿里云（达摩院/通义） | 有成绩 | Qwen3.8-Max、Qwen3.8-Flash（开源） |
| 深度求索 | 有成绩 | DeepSeek-V4.1-Flash-1017、DeepSeek-V4-Pro-0813 |
| 蚂蚁集团 | 有成绩 | Ling-3.1-flash；Ling-3.2-flash 未标注开源，未计入 |
| 群核科技 | NULL | 榜单未收录 SpatialLM/SpatialGen |
| 之江实验室 | NULL | 榜单未收录 GeoGPT/021 |
| 宇树科技 | NULL | 榜单未收录具身模型 |
| 云深处 | NULL | 榜单未收录运动控制模型 |
| 西湖大学 | NULL | 榜单未收录蛋白质模型 |
| 浙江大学 | NULL | 榜单未收录 KnowLM/OceanGPT |
| 同花顺 | NULL | 榜单未收录问财 HithinkGPT |

### 2.3 主口径得分（0–100）

| 主体 | 模型 | 指标8 语言理解 | 指标9 推理综合 | 指标11 代码生成 |
| --- | --- | ---: | ---: | ---: |
| 阿里云 | Qwen3.8-Max | 73.33 | 80.00 | 49.59 |
| 阿里云 | Qwen3.8-Flash | 73.33 | 76.67 | 47.36 |
| 深度求索 | DeepSeek-V4.1-Flash-1017 | 80.00 | 85.00 | 49.83 |
| 深度求索 | DeepSeek-V4-Pro-0813 | 70.00 | 72.50 | 42.80 |
| 蚂蚁集团 | Ling-3.1-flash | 60.00 | 71.79 | 34.79 |

口径说明：
- 指标8：OpenCompass `Abstraction.LanguageUnderstanding`，0–100。
- 指标9：OpenCompass `Reasoning.Average`，0–100。
- 指标11：OpenCompass `Programming.Average`（SWE-bench Pro Verified + Terminal-Bench 4.0 均分），0–100。
- CompassArena Elo 仅作辅助记录，未与 0–100 分混算；最新更新 2026-06-12，已明显落后于 OpenCompass 的 2026-10-23 / 2026-11-18。

注意：OpenCompass 是能力维度分，不是 MMLU/C-Eval/GSM8K/HumanEval 的原榜分。导入 `manual_metrics.csv` 前需确认历史口径，不能直接与旧值混排。

## 三、任务二：HF 衍生模型行业分布

直连 `huggingface.co` 仍然不可达（TLS 握手失败/超时），改用 `hf-mirror.com` 的 HF API 镜像完成采集。镜像返回结构与 HF 官方 `/api/models` 一致，`base_model` 过滤可用。

采集结果：15 个基座，按下载量取前 200 个衍生模型，去重后 **1831 条**，其中 **外部开发者 1816 条**、官方自建衍生 15 条。8 个基座达到 200 条上限，7 个基座返回不足 200 条。

| 组织 | 基座（前5，按下载量） | 返回 | 其中外部 |
| --- | --- | ---: | ---: |
| Qwen | Qwen3-4B-Instruct-2507 | 200 | 199 |
| Qwen | Qwen3.8-27B | 200 | 199 |
| Qwen | Qwen2.5-VL-7B-Instruct | 200 | 197 |
| Qwen | Qwen3-VL-8B-Instruct | 200 | 191 |
| Qwen | Qwen3-TTS-12Hz-1.7B-Base | 115 | 115 |
| deepseek-ai | DeepSeek-OCR | 174 | 174 |
| deepseek-ai | DeepSeek-R1 | 200 | 200 |
| deepseek-ai | DeepSeek-V4-Flash-0731 | 200 | 199 |
| deepseek-ai | DeepSeek-V4.1-Flash | 173 | 173 |
| deepseek-ai | DeepSeek-V3 | 140 | 140 |
| inclusionAI | invoker-render-1.0 | 0 | 0 |
| inclusionAI | Ming-flash-omni-2.0 | 1 | 1 |
| inclusionAI | LLaDA2.1-mini | 5 | 5 |
| inclusionAI | Ling-3.0-tiny-GGUF | 1 | 1 |
| inclusionAI | Ming-3.0-tts-0.5B | 22 | 22 |

行业分布（基数 = 1816 条外部衍生模型）：

| 行业 | 数量 | 占比 | 其中量化版 |
| --- | ---: | ---: | ---: |
| 医疗 | 55 | 3.03% | 3 |
| 工业/制造 | 8 | 0.44% | 0 |
| 金融 | 3 | 0.17% | 2 |
| 法律 | 6 | 0.33% | 3 |
| 代码 | 11 | 0.61% | 7 |
| 教育 | 1 | 0.06% | 0 |
| 视觉/多模态 | 754 | 41.52% | 357 |
| 其他 | 978 | 53.85% | 585 |
| **合计** | **1816** | **100%** | **957** |

规则与口径：
- 名称命中权重 2，tags 每个独立命中权重 1（最多 2），pipeline_tag 命中权重 1。
- 医疗/工业/金融/法律/教育要求得分 ≥2（即名称命中，或至少两个独立标签命中）；代码要求名称必须命中，避免 “code” 标签泛滥；视觉允许 pipeline/tag 命中，因为 VL/OCR 基座的衍生模型天然属于视觉。
- 优先级：医疗 > 金融 > 法律 > 工业/制造 > 教育 > 代码 > 视觉/多模态 > 其他。
- 衍生类型：量化版 957 条（52.7%）、普通微调/其他 686 条、LoRA/Adapter 162 条、合并模型 11 条。

**重要偏差**：Qwen 前 5 个基座中有 3 个是视觉/多模态基座（Qwen3.8-27B 在榜单标为 image-text-to-text、Qwen2.5-VL、Qwen3-VL），DeepSeek-OCR 也是视觉基座，因此视觉类占比 41.5% 明显受基座选择影响，不能直接外推为全部浙江基座衍生模型的行业结构。若只看非视觉基座，行业类合计仅 84 条（医疗 55、工业 8、金融 3、法律 6、代码 11、教育 1），说明下载量最高的衍生模型仍以量化/通用微调为主。

`derivatives_sample.jsonl` 保留每条衍生模型的名称、tags、pipeline_tag、下载量、是否外部、衍生类型、行业命中词与 HF 原链接，可直接复核。

## 四、任务三：魔搭创空间与 Gitee

### 4.1 魔搭创空间

已核验账号 9 个，接口 `page_size` 上限 50；共采集 147 个公开创空间，累计点赞 26,985。

| 主体 | 账号 | 创空间数 | 点赞合计 |
| --- | --- | ---: | ---: |
| 阿里云 | Qwen | 36 | — |
| 阿里云 | iic | 108 | — |
| 阿里云 | damo | 0 | 0 |
| 蚂蚁集团 | inclusionAI | 2 | — |
| 蚂蚁集团 | MedAIBase | 1 | — |
| 深度求索 | deepseek-ai | 0 | 0 |
| 群核科技 | manycore-research | 0 | 0 |
| 之江实验室 | GeoGPT | 0 | 0 |
| 浙江大学 | zjunlp | 0 | 0 |

分类字段用 `tags` + `sdk_type` 记录（API 未提供独立分类字段）；SDK 分布：Gradio 136、Streamlit 8、Static 3。热门创空间以老照片修复（3,772 赞）、Personal TTS（2,772 赞）、ReplaceAnything（1,744 赞）为代表。

### 4.2 Gitee 官方组织

| 主体 | 组织 | 证据 | 仓库数 | AI 相关 | Stars 合计 | OpenRank 命中 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 阿里云 | alibaba | 组织简介 Alibaba Open Source；spring-ai-alibaba README 链回 github.com/alibaba | 400 | 108 | 526 | 0 |
| 阿里云 | modelscope | FunASR README 链回 modelscope.cn 与 github.com/alibaba-damo-academy/FunASR | 1 | 0 | 1 | 0 |
| 深度求索 | deepseek-ai | 组织简介写明 GitHub 镜像；仓库 README 链回 github.com/deepseek-ai | 4 | 4 | 38 | 0 |
| 群核科技 | manycore | 组织简介“群核科技”；仓库描述镜像自 github.com/QH-CUSTOM-TFE/... | 25 | 3 | 4 | 0 |

说明：
- Gitee API 触发限流（403），改用组织项目页 HTML 采集；组织页最多展示 400 个公开仓库（`alibaba` 第 21 页 302 跳转），因此 `alibaba` 是“前 400 个可见仓库”，不是全量。
- OpenDigger Gitee 接口对这些仓库基本无覆盖：430 个仓库中 428 个 404/空、2 个超时，OpenRank 命中 0。不能据此判断仓库质量为 0，只能说明 OpenDigger 当前无数据。

### 4.3 国内平台覆盖

| 主体 | 魔搭 | Gitee |
| --- | --- | --- |
| 阿里云 | ✅ Qwen/damo/iic | ✅ alibaba/modelscope |
| 深度求索 | ✅ deepseek-ai | ✅ deepseek-ai |
| 蚂蚁集团 | ✅ inclusionAI/MedAIBase | ❌ 无带证据官方组织 |
| 群核科技 | ✅ manycore-research | ✅ manycore |
| 之江实验室 | ✅ GeoGPT | ❌ |
| 浙江大学 | ✅ zjunlp | ❌ |
| 宇树科技 | ❌ 无已核验账号 | ❌ |
| 云深处 | ❌ | ❌ |
| 西湖大学 | ❌ | ❌ |
| 同花顺 | ❌ | ❌ |

魔搭覆盖 6/10，Gitee 覆盖 3/10，两平台并集 6/10；宇树、云深处、西湖大学、同花顺在两个平台都没有找到带证据的官方账号。

## 五、补充成果：浙江省生成式 AI 备案/登记

这部分数据与二次采集同步进行，原始归档在 `data/gov_filings/`，本轮已复制结构化成果到 `data/supplement_2026-11-25/gov_filings/`，并作为补充成果纳入报告。

### 5.1 总量

| 项 | 数值 |
| --- | ---: |
| 公告期数 | 23 期 |
| 时间范围 | 2024-04-29 至 2026-11-20 |
| 记录总数 | 151 条 |
| 备案模型 | 130 条 |
| 登记应用 | 21 条 |
| 涉及单位 | 148 家 |

按年份：2024 年 25 条、2025 年 27 条、2026 年 99 条。2026 年新增明显加速，占全部记录的 65.6%。公告来源为浙江省网信办官网（zjwx.gov.cn）及微信公众号，原始链接见 `index.csv`。

最新一期 2026-11-20 公告新增 7 个备案模型 + 1 个登记应用，包括 Sigma 设计大模型、智信大模型、LLMDefender、瓷擎知脑、易小剧等。

### 5.2 10 家种子主体匹配

| 主体 | 备案/登记条数 | 匹配到的名称 |
| --- | ---: | --- |
| 阿里云（达摩院/通义） | 2 | 通义千问、寻光大模型 |
| 蚂蚁集团 | 1 | AntGLM 大模型 |
| 群核科技 | 2 | 群核 AI 问答模型、空间智能大模型 |
| 之江实验室 | 2 | GeoGPT 地学大语言模型、021 科学基础模型 |
| 宇树科技 | 1 | UnifoLM 机器人统一大模型 |
| 同花顺 | 1 | 问财“Hithink 大模型” |
| 深度求索 | 0 | 未在浙江备案清单中匹配到 |
| 云深处 | 0 | 未匹配 |
| 西湖大学 | 0 | 未匹配；西湖心辰（杭州）科技有限公司有 1 条，但主体不是西湖大学，未计入 |
| 浙江大学 | 0 | 未匹配 |

另有阿里集团其他业务线 3 条：星辰大模型（淘宝）、钉钉 AI 助理、菜鸟物流大模型，单独统计，不并入阿里云主体。

### 5.3 地域分布

| 城市 | 条数 |
| --- | ---: |
| 杭州 | 88 |
| 宁波 | 10 |
| 温州 | 1 |
| 嘉兴 | 1 |
| 湖州 | 1 |
| 单位名未含城市 | 50 |

杭州占已识别城市的 87.1%（88/101），备案主体高度集中在杭州；宁波是第二极，其余地市在清单中很少。

### 5.4 产出文件

`data/supplement_2026-11-25/gov_filings/` 下包含：
- `models.csv`：151 条备案/登记明细（原始结构化结果）
- `index.csv`：23 期公告索引
- `gov_filings_by_entity.csv`：10 家种子主体 + 阿里集团其他业务线的匹配汇总
- `gov_filings_by_announcement.csv`：每期公告的备案模型/登记应用数量
- `gov_filings_by_year.csv`、`gov_filings_by_city.csv`：年度与地域汇总

## 六、任务四：1202 个未归类模型二级细分

方法：只读本地 DuckDB 与 2741 条 README；先按 `pipeline_tag` 精确映射，再用名称、tags、README 关键词加权（README 需至少 2 个不同关键词命中），阈值 5 分。1202 个对象中有 1170 个模型、32 个 HF Space；3 个模型无 README，按名称/tags 判定。

| 二级类 | 数量 | 占比 | 高置信 | 中置信 |
| --- | ---: | ---: | ---: | ---: |
| 语音与音频处理 | 291 | 24.2% | 260 | 31 |
| 图像/视频生成与编辑 | 157 | 13.1% | 112 | 45 |
| 向量检索与重排(Embedding/Rerank) | 113 | 9.4% | 100 | 13 |
| 代码与智能体工具 | 19 | 1.6% | 0 | 19 |
| 多语言/翻译 | 25 | 2.1% | 20 | 5 |
| 信息不足无法判定 | 597 | 49.7% | 0 | 0 |
| **合计** | **1202** | **100%** | **492** | **113** |

主体 × 二级类：

| 主体 | 语音音频 | 图像视频 | 向量检索 | 代码智能体 | 多语言翻译 | 信息不足 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 阿里云 | 273 | 137 | 108 | 9 | 25 | 416 | 968 |
| 蚂蚁集团 | 18 | 16 | 2 | 2 | 0 | 57 | 95 |
| 浙江大学 | 0 | 0 | 1 | 5 | 0 | 73 | 79 |
| 深度求索 | 0 | 0 | 0 | 3 | 0 | 33 | 36 |
| 西湖大学 | 0 | 0 | 0 | 0 | 0 | 12 | 12 |
| 群核科技 | 0 | 4 | 0 | 0 | 0 | 3 | 7 |
| 宇树科技 | 0 | 0 | 0 | 0 | 0 | 3 | 3 |
| 之江实验室 | 0 | 0 | 2 | 0 | 0 | 0 | 2 |
| **合计** | **291** | **157** | **113** | **19** | **25** | **597** | **1202** |

典型结果：
- 语音音频：`iic/speech_paraformer-large_asr...`、`iic/CosyVoice2-0.5B`、`iic/emotion2vec_plus_large`。
- 图像视频：`iic/cv_diffusion_text-to-image-synthesis...`、`iic/AnyDoor`、`manycore-research/FLUX.1-Panorama-Kontext-dev-lora`、`Qwen/Qwen-Image-2.1-workflow`。
- 向量检索：`iic/nlp_gte_sentence-embedding...`、`Qwen/Qwen3-Reranker-4B`、`iic/core-reranker-8b`。
- 代码智能体：`deepseek-ai/DeepSeek-Coder-V2-Instruct-0724`、`iic/GUI-Owl-1.5-32B-Instruct`、`ZJUNLP/WKM-mistral-alfworld-agent`。
- 多语言翻译：`iic/nlp_csanmt_translation_zh2en...`、`Qwen/Qwen3-MT-Demo`。

`信息不足` 占比高，主要因为六类只覆盖“中游组件”，而大量未归类资产是 CV 感知（检测/分割/人脸/深度）、NLP 抽取（NER/分类/填空）和通用 LLM。按规则无法可靠归入六类，未强行分配。

## 七、接口限制与后续建议

1. **HF 直连不可达**：`huggingface.co` 仍 TLS 失败，本轮改用 `hf-mirror.com` 代理完成；若要求严格直连官方域名，需要网络恢复后重跑。镜像数据与官方 API 同构，但应在最终报告中注明代理来源。
2. **榜单不可达**：LMArena、LiveCodeBench、Open LLM Leaderboard 均被网络阻断。当前只有 OpenCompass 一个权威源，指标8/9/11 的“多榜单交叉验证”未完成。
3. **Gitee 限流**：无 Gitee Token，API 返回 403；改用 HTML 后仍受 400 仓展示上限。若要全量，需要配置 Gitee Token 并改用 API 分页。
4. **OpenDigger Gitee 无覆盖**：430 个仓库 0 命中，不能把 NULL 当 0 分；后续应只对 GitHub 侧使用 OpenRank，Gitee 侧改用 Star/Fork/更新频率等可得指标。
5. **口径风险**：OpenCompass 给的是能力维度分，不是历史 `manual_metrics.csv` 里的 MMLU/C-Eval/GSM8K/HumanEval 原榜分。导入前必须确认是否允许替换口径，否则应保持 NULL。
6. **任务四为规则分类**：605 个进入具体类，597 个信息不足；没有人工复核。若用于对外报告，建议先抽查每类 20 条，再决定是否调整阈值。
7. **任务二分布受基座选择影响**：视觉类占 41.5%，主要因为 Qwen 前 5 基座里有 3 个视觉/多模态、DeepSeek 有 OCR 基座；不能把该比例当作全部浙江基座衍生模型的行业结构。

## 八、产出清单

| 文件 | 说明 |
| --- | --- |
| `benchmarks_raw.json` | OpenCompass 原始 JSON + CompassArena 原始返回 + 数据源状态 + 主体覆盖 |
| `benchmarks_zj.csv` | 52 条长表记录，含 `source_url`、`snapshot_date`、`is_primary` |
| `derivatives_sample.jsonl` | 1831 条去重衍生模型（外部 1816 条），含 tags、pipeline_tag、行业与 HF 链接 |
| `derivatives_sector_dist.csv` | 八行业外部衍生模型数量、占比与量化版数量 |
| `ms_studios.jsonl` | 147 个魔搭创空间 |
| `gitee_repos.jsonl` | 430 个 Gitee 仓库及 OpenRank 状态 |
| `domestic_platforms.csv` | 10 主体 × 两平台覆盖汇总（24 行） |
| `unclassified_breakdown.csv` | 1202 个未归类对象的二级类、规则命中与证据 |
| `gov_filings/models.csv` | 151 条浙江省生成式 AI 备案/登记明细 |
| `gov_filings/index.csv` | 23 期备案/登记公告索引 |
| `gov_filings/gov_filings_by_entity.csv` | 10 家种子主体 + 阿里集团其他业务线匹配汇总 |
| `gov_filings/gov_filings_by_announcement.csv` | 每期公告新增备案模型/登记应用数量 |
| `fetch_log.jsonl` | 496 条采集日志（ok 63 / blocked 3 / missing 430） |

主库与前端未改动；所有新增数据均在 `data/supplement_2026-11-25/`。
