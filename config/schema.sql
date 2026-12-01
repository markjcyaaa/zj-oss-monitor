-- 浙江开源监控 · DuckDB 表结构（spec 4.1 / 4.2）

-- 配置与维表
CREATE TABLE IF NOT EXISTS dim_entity (
  entity_id VARCHAR PRIMARY KEY,
  entity_name VARCHAR,
  pool_type VARCHAR,
  cluster_4 VARCHAR, cluster_15 VARCHAR,
  filing_no VARCHAR, note VARCHAR
);
CREATE TABLE IF NOT EXISTS dim_account (
  entity_id VARCHAR, platform VARCHAR,
  account_id VARCHAR,
  status VARCHAR,                -- verified | unverified | invalid
  evidence_type VARCHAR,         -- official_link | backlink | official_release
  evidence_url VARCHAR, verified_by VARCHAR, verified_at TIMESTAMP,
  PRIMARY KEY (platform, account_id)
);
CREATE TABLE IF NOT EXISTS dim_sector (
  sector_id VARCHAR PRIMARY KEY, display_name VARCHAR,
  cluster_4 VARCHAR, cluster_15 VARCHAR,
  policy_phrases VARCHAR, structured_tags VARCHAR, short_regex VARCHAR, readme_regex VARCHAR,
  layer VARCHAR                  -- foundation | midstream | vertical | unclassified
);
CREATE TABLE IF NOT EXISTS dim_metric24 (
  metric_no INT PRIMARY KEY, dim1 VARCHAR, dim2 VARCHAR, name VARCHAR,
  attr VARCHAR,
  source_mode VARCHAR,           -- open | proxy | external | manual
  scale VARCHAR,                 -- share | rank
  definition VARCHAR, fill_hint VARCHAR
);

-- 事实表
CREATE TABLE IF NOT EXISTS snapshot_meta (
  snapshot_id VARCHAR PRIMARY KEY, snapshot_ref_ts TIMESTAMP,
  crawl_start TIMESTAMP, crawl_end TIMESTAMP, offset_days INT,
  seed_version VARCHAR, config_hash VARCHAR, code_version VARCHAR,
  qa_status VARCHAR, note VARCHAR
);
CREATE TABLE IF NOT EXISTS fetch_log (
  snapshot_id VARCHAR, platform VARCHAR, url VARCHAR, method VARCHAR,
  http_status INT, attempts INT, error VARCHAR, ts TIMESTAMP, raw_path VARCHAR
);
CREATE TABLE IF NOT EXISTS fact_asset (
  snapshot_id VARCHAR, platform VARCHAR,
  asset_type VARCHAR,            -- model | dataset | repo | space
  asset_id VARCHAR, entity_id VARCHAR,
  canonical_id VARCHAR, variant_of VARCHAR,
  created_at TIMESTAMP, updated_at TIMESTAMP,
  license VARCHAR, license_class VARCHAR,   -- permissive | restricted | undeclared
  downloads BIGINT, downloads_window VARCHAR,  -- total | 30d
  likes BIGINT, forks BIGINT,
  pct_downloads DOUBLE, pct_likes DOUBLE,
  params_b DOUBLE, architectures VARCHAR,
  pipeline_tag VARCHAR, tags VARCHAR,
  modality VARCHAR,
  is_llm_type BOOLEAN,
  has_weights BOOLEAN, has_safetensors BOOLEAN,
  backends_structured INT, backends_readme INT, backends_final INT,
  chip_hit BOOLEAN, tool_calling_hit BOOLEAN, code_link_hit BOOLEAN,
  has_structured_eval BOOLEAN,
  base_model VARCHAR, is_derivative BOOLEAN, derivative_count INT,
  readme_len INT, readme_path VARCHAR,
  quality_flag VARCHAR, raw_path VARCHAR,
  PRIMARY KEY (snapshot_id, platform, asset_id)
);
CREATE TABLE IF NOT EXISTS fact_repo_health (
  snapshot_id VARCHAR, repo VARCHAR, entity_id VARCHAR,
  openrank_latest DOUBLE, period_used VARCHAR,
  activity_latest DOUBLE, contributors_3m INT, participants_3m INT,
  contributors_source VARCHAR,   -- opendigger | github_api
  stars BIGINT, forks BIGINT, last_push TIMESTAMP,
  tool_category VARCHAR,         -- eval | train | deploy | agent | NULL
  od_status VARCHAR,             -- ok | not_found | error
  PRIMARY KEY (snapshot_id, repo)
);
CREATE TABLE IF NOT EXISTS fact_asset_sector (
  snapshot_id VARCHAR, canonical_id VARCHAR, sector_id VARCHAR,
  is_primary BOOLEAN, rule_hit VARCHAR, confidence DOUBLE,
  review_status VARCHAR,         -- auto | pending | confirmed | rejected
  layer VARCHAR                  -- foundation | midstream | vertical | unclassified
);
CREATE TABLE IF NOT EXISTS fact_gov (
  snapshot_id VARCHAR, metric_no INT, entity_id VARCHAR, sector_id VARCHAR,
  value DOUBLE, unit VARCHAR, source_name VARCHAR, source_url VARCHAR, as_of DATE,
  year INT, city VARCHAR, record_type VARCHAR, unit_name VARCHAR,
  record_name VARCHAR, record_no VARCHAR, announcement_url VARCHAR, match_status VARCHAR
);
CREATE TABLE IF NOT EXISTS fact_benchmark (
  snapshot_id VARCHAR, entity_id VARCHAR, model_key VARCHAR, model_name VARCHAR,
  canonical_id VARCHAR, leaderboard VARCHAR, metric_no INT, submetric VARCHAR,
  score DOUBLE, scale VARCHAR, is_primary BOOLEAN, eval_date DATE,
  source_url VARCHAR, open_source VARCHAR, match_status VARCHAR, note VARCHAR
);
CREATE TABLE IF NOT EXISTS fact_derivative (
  snapshot_id VARCHAR, entity_id VARCHAR, base_model VARCHAR, base_canonical_id VARCHAR,
  derivative_id VARCHAR, author VARCHAR, name VARCHAR, downloads BIGINT, likes BIGINT,
  pipeline_tag VARCHAR, tags VARCHAR, created_at TIMESTAMP, is_external BOOLEAN,
  derivative_type VARCHAR, sector VARCHAR, source_url VARCHAR, sample_capped BOOLEAN,
  base_rank INT, note VARCHAR
);
CREATE TABLE IF NOT EXISTS fact_mirror (
  snapshot_id VARCHAR, entity_id VARCHAR, org VARCHAR, repo VARCHAR,
  is_github_mirror BOOLEAN, is_ai_related BOOLEAN, evidence_url VARCHAR,
  stars BIGINT, forks BIGINT, org_role VARCHAR, attribution_status VARCHAR, note VARCHAR
);
CREATE TABLE IF NOT EXISTS metric_entity (
  snapshot_id VARCHAR, metric_no INT, entity_id VARCHAR,
  raw_value DOUBLE, score DOUBLE,
  status VARCHAR,                -- scored | proxy | external | manual | missing
  n_applicable INT, note VARCHAR,
  PRIMARY KEY (snapshot_id, metric_no, entity_id)
);
CREATE TABLE IF NOT EXISTS score_entity (
  snapshot_id VARCHAR, entity_id VARCHAR, dim1 VARCHAR,
  score DOUBLE, n_used INT, n_total INT,
  PRIMARY KEY (snapshot_id, entity_id, dim1)
);
CREATE TABLE IF NOT EXISTS stat_sector (
  snapshot_id VARCHAR, sector_id VARCHAR,
  n_primary INT, n_multi INT, n_entities INT,
  supply_density DOUBLE,
  permissive_share DOUBLE, chip_share DOUBLE, safetensors_share DOUBLE,
  low_sample BOOLEAN, gap_flag BOOLEAN, gap_reason VARCHAR,
  PRIMARY KEY (snapshot_id, sector_id)
);
CREATE TABLE IF NOT EXISTS manual_metrics (
  metric_no INT, entity_id VARCHAR, value DOUBLE, basis VARCHAR,
  filled_by VARCHAR, filled_at VARCHAR
);
