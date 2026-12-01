# 2026-11-25 断面补充数据整合 · 改动清单与暂停点结论

生成：2026-12-01  
状态：主库、静态导出、前端页面已完成；GitHub 推送等待写权限 Token。

## 一、对账结果

| 项 | 数量 |
| --- | ---: |
| 去重模型（variant_of 为空） | 1883 |
| 通用基座 foundation | 534 |
| 通用能力组件 midstream | 664 |
| 415X 垂直赛道 vertical | 248 |
| 未细分 unclassified | 437 |

三维度得分与整合前完全一致，`tests/test_scores_unchanged.py` 通过。

### 71 个差额的来源

- 59 个模型跨平台标签冲突：同一 canonical 在魔搭被判进已分类赛道、在 HF 被判未分类，或反过来，同时出现在两份名单里。
- 10 个模型被两个平台分进两个不同的已分类赛道（蚂蚁 singguard/zwz 系列 9 个、阿里 qvq-72b 1 个），逐赛道相加时重复。
- 2 个是旧汇报表残留：表里视觉 201、低空 3；当前库是 198、4。
- 784 是“各赛道主模型数直接相加”，不是去重数；1883−784=1099 混用了两种口径。正确口径是 772 已分类 / 1111 全平台未分类，59 个冲突模型两边都算。

## 二、32 个“信息不足”通用大模型候选的处理

- 257 个去重后看起来像大模型：46 个已在另一平台判为通用基座（无需改判），32 个待定，179 个实验/微调/任务小模型。
- 用户逐条确认结果写入 `config/sector_manual_overrides.csv`：
  - foundation（3）：Ling-3.0-tiny-base、Ling-3.0-tiny-base-30T、Ling-3.0-tiny-base-midtrain。
  - vertical（7）：UnifoLM-ER-1、UnifoLM-ER-Flow → 工业母机与机器人；OceanGPT 5 个 → 新能源汽车与船舶海工（海洋经济）。
  - midstream_vision（3）：ZoomGain-4B、ZoomGain-9B、ARGenSeg-8B。
  - midstream_code（5）：UI-S1-7B、WebSailor-3B、GUI-G2-3B、GUI-G2-7B、V2P-7B。
  - 保持 unclassified（4）：DataMind-14B、DataMind-7B、DataPRM-DABStep、DataPRM-ScienceAgentBench；现有 midstream 无数据分析子类。
  - 保持 unclassified（10）：LightThinker 5 个、KnowSelf 2 个、Qwen2.5-9B-CBM 2 个、WorfGen-7B。

完整清单：`reports/general_llm_two_column_2026-11-25.csv`、`reports/general_llm_unclassified_2026-11-25.csv`。

## 三、补充数据入库

| 模块 | 结果 |
| --- | --- |
| 榜单 | `fact_benchmark` 51 条 / 6 个模型；Qwen3.7 Max 在已核验账号下找不到对应仓库，已列入 `reports/benchmark_unmatched_2026-11-25.csv` |
| 衍生模型 | `fact_derivative` 1830 条；量化 962 条（52.6%）；14 个基座；Ling-3.0-tiny-GGUF 自身是量化变体，已从基座清单剔除 |
| 魔搭创空间 | 147 条采集记录，3 条为 iic 账号内重复空间 ID，按空间去重后 144 个；9 个账号条数与接口总数一致 |
| Gitee | `fact_mirror` 430 条；30 条已确认归属，400 条 alibaba 集团级组织待确认；不计入仓库总数、不计算 OpenRank |
| 备案 | `fact_gov` 151 条；12 条匹配（9 条主体 + 3 条阿里集团其他业务线），139 条未匹配；指标 14 为 external，未匹配显示“未在浙江清单中匹配到” |

衍生模型行业分布与复核表：

- `reports/derivatives_sector_by_base_2026-11-25.csv`（仅非量化，按基座，标出 200 条上限）
- `reports/derivatives_review_2026-11-25.csv`（医疗、工业、金融、法律、教育、代码全部记录）

指标 8/9/11 已在 `metric_entity` 记为 `status='manual'`，取主体最高分开源模型，注明“OpenCompass 能力维度分 / 单一来源”；指标 11 另注“代理口径：代码生成”。不参与维度得分。

## 四、前端与部署

- 总览：新增魔搭创空间卡、备案概览（按年份柱状图、按城市条形图，含“未识别”）。
- 主体对比：新增 OpenCompass 语言/推理/生成三列，无成绩显示“榜单未收录”。
- 主体详情：新增榜单成绩、衍生模型抽样、国内平台镜像、备案记录四个页签。
- 赛道供给：按 foundation / midstream / vertical 三组条形图，未细分单列说明；新增外部衍生模型抽样独立图。
- 24 项指标：8/9/11/14 移入“参考项（不计入维度得分）”，页底只留 5 项边界外指标。
- 资产明细：类型筛选增加“创空间”，平台仍为 MS/HF/GH。
- 顶部边界声明已改为用户指定文案。
- 静态导出：`web/public/data/2026-11-25/`，`manifest.json` 声明 12 个模块；前端按 manifest 显示“本期未采集”。
- `vite.config.ts` 的 `base` 读取 `VITE_BASE`，默认 `/`；HashRouter；数据路径全部用 `import.meta.env.BASE_URL` 拼接。
- 已用 `VITE_BASE=/test/` 构建并本地预览：总览、主体对比、详情、赛道、24 项指标、资产、深层链接刷新全部通过，控制台 0 错误。

## 五、暂停点结论

1. **步骤 0 对账**：71 = 59 跨平台冲突 + 10 跨赛道重复 + 2 旧表口径差；采用 canonical 去重、冲突优先已分类口径。
2. **步骤 2 通用大模型**：32 个候选已按用户逐条决定处理，见第二节。
3. **步骤 5 alibaba 归属**：400 条 Gitee 仓库保持 `attribution_status='pending'`，`entity_id='__pending_alibaba_group'`，不计入阿里云或任何主体统计；待用户决定后再改映射并重建。

## 六、验证

- `python -m src.zjoss.pipeline.qa`：pass
- `python -m pytest tests -q`：5 passed
- `npm run build`：通过
- `VITE_BASE=/test/` 本地预览：全部页面与深层链接刷新通过，0 控制台错误
- Git：本地 commit `f2be912`，工作区干净；`git ls-files` 无 `secrets.yaml`、`.env`、`data/raw`、`.duckdb`、`node_modules`

## 七、GitHub 推送

- 远程：`https://github.com/markjcyaaa/zj-oss-monitor.git`
- 当前 `config/secrets.yaml` 的 Token 只有读权限，推送返回 403；需要 `Contents: Read and write` 与 `Workflows: Read and write` 的 fine-grained PAT，更新后重试。
