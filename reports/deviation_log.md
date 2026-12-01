# 11.2 文档偏差登记（Agent 填写）

| 日期 | 本文的假设 | 实测结果 | 处理 |
| --- | --- | --- | --- |
| 2026-11-26 | 魔搭列表走 SDK `HubApi().list_models`（dolphin 接口） | 旧 dolphin 接口的 Owner 过滤不生效；新版 OpenAPI 为 `GET /openapi/v1/models?owner=&page_number=&page_size=50`，`page*50≤3000` | 采集器改用 OpenAPI；Qwen(471)/inclusionAI(262) 全量拉齐，未触发截断；R9 兜底逻辑保留备用 |
| 2026-11-26 | HF `model_info()` 带结构化评测字段 | 头部 25 个模型 `model-index`/`cardData` 评测字段可得比例 0%（P0-12） | 指标 8/9/11 维持 manual，仅接受人工导入榜单 |
| 2026-11-26 | HF 详情可用 `?expand[]=` 拉全字段 | expand 语法返回 400；`GET /api/models/{id}` 默认即含 downloads/cardData/model-index/siblings/safetensors | 采集器用默认 GET；`downloads` 为近 30 天（写入 `downloads_window='30d'`） |
| 2026-11-26 | OpenDigger 可能有参与者数、开发者级 OpenRank 文件 | 有 `participants.json`/`contributors.json`（月+季度键）；无 developer 级文件 | 指标 19 参与者用 participants；指标 6 记 missing 并注明 P0-9 结论 |
| 2026-11-26 | GitHub 带 Token 调用 | 人工未提供 Token，匿名额度 60/h（探测已耗部分） | 测试采集按匿名额度受限运行，正式全量采集前需人工提供 Token（新增人工事项） |
| 2026-11-26 | 本网络对 HF/GitHub 稳定 | 存在间歇性 SSL 连接重置（成功率 97–100%，重试可恢复） | HttpClient 增加连接重建重试；成功率低于 95% 时不启用代理 |
| 2026-11-26 | `zj_415x_industry_keywords.csv` 正则含 R5 禁用泛词 | 属实（vision/llm/moe/agent/pipeline/materials/carbon 等） | 已按 6.3 改写并拆分 short_regex/readme_regex，导入校验通过 |
| 2026-11-26 | 魔搭组织主页可提取指向官方域名的链接（P0-11 official_link） | 组织页为 SPA，页面外链全部是魔搭官方渠道，无主体专属证据 | 魔搭账号证据降级为 `backlink` 待人工核（GitHub org blog / HF org 外链可用）；采集前必须人工确认 |
