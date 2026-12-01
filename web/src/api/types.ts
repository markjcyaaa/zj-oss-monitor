/* 接口类型（与 src/zjoss/api/main.py 对齐，字段名以 DuckDB 表结构为准） */

export type Envelope<T> = {
  snapshot_id: string | null
  data_note: string
  data: T
}

export type MetricStatus = 'scored' | 'proxy' | 'external' | 'manual' | 'missing'
export type Scale = 'share' | 'rank'
export type ReviewStatus = 'auto' | 'pending' | 'confirmed' | 'rejected'
export type PoolType = 'open' | 'external'

export type SnapshotMeta = {
  snapshot_id: string
  snapshot_ref_ts: string | null
  crawl_start: string | null
  crawl_end: string | null
  offset_days: number | null
  seed_version: string | null
  config_hash: string | null
  code_version: string | null
  qa_status: string | null
  note: string | null
  n_pending_sectors?: number
}

export type PlatformStat = {
  platform: string
  value: number | null
  window?: string | null
}

export type Overview = {
  n_entities: number
  n_models: number
  n_datasets: number
  n_spaces?: number | null
  n_spaces_ms?: number | null
  n_spaces_ms_records?: number | null
  downloads_by_platform: PlatformStat[]
  likes_by_platform: PlatformStat[]
  metric_status_counts: Partial<Record<MetricStatus, number>>
  n_pending_sectors: number
}

export type EntityScore = {
  score: number | null
  n_used: number | null
  n_total: number | null
}

export type EntityRow = {
  entity_id: string
  entity_name: string
  pool_type: PoolType | string | null
  cluster_4: string | null
  n_models: number | null
  n_datasets: number | null
  n_recent_90d: number | null
  scores: Record<string, EntityScore>
}

export type DimEntity = {
  entity_id: string
  entity_name: string
  pool_type: string | null
  cluster_4: string | null
  cluster_15: string | null
  filing_no: string | null
  note: string | null
}

export type AccountRow = {
  entity_id: string
  platform: string
  account_id: string
  status: string
  evidence_type: string | null
  evidence_url: string | null
  verified_by: string | null
  verified_at: string | null
}

export type MetricStatusCount = { status: MetricStatus; n: number }

export type MetricAllRow = {
  metric_no: number
  name: string
  dim1: string
  status_counts: MetricStatusCount[]
}

export type MetricEntityRow = {
  snapshot_id?: string
  metric_no: number
  entity_id: string
  raw_value: number | null
  score: number | null
  status: MetricStatus | null
  n_applicable: number | null
  note: string | null
  name: string
  dim1: string
  attr: string | null
  scale: Scale | null
  definition: string | null
  fill_hint: string | null
  source_mode?: string | null
}

export type ScoreRow = {
  snapshot_id: string
  entity_id: string
  dim1: string
  score: number | null
  n_used: number | null
  n_total: number | null
}

export type AssetRow = {
  platform: string
  asset_type: string
  asset_id: string
  entity_id: string
  entity_name?: string
  canonical_id: string | null
  variant_of: string | null
  license_class: string | null
  downloads: number | null
  downloads_window: string | null
  likes: number | null
  pct_downloads: number | null
  pct_likes: number | null
  backends_final: number | null
  chip_hit: boolean | null
  tool_calling_hit: boolean | null
  has_safetensors: boolean | null
  derivative_count: number | null
  updated_at: string | null
  quality_flag: string | null
  sector_id?: string | null
  rule_hit?: string | null
  review_status?: ReviewStatus | null
}

export type AssetsPage = {
  total: number
  page: number
  rows: AssetRow[]
}

export type RepoHealthRow = {
  snapshot_id: string
  repo: string
  entity_id: string
  openrank_latest: number | null
  period_used: string | null
  activity_latest: number | null
  contributors_3m: number | null
  participants_3m: number | null
  contributors_source: string | null
  stars: number | null
  forks: number | null
  last_push: string | null
  tool_category: string | null
  od_status: string | null
}

export type GovRow = {
  snapshot_id: string
  metric_no: number
  entity_id: string
  sector_id: string | null
  value: number | null
  unit: string | null
  source_name: string | null
  source_url: string | null
  as_of: string | null
}

export type SectorRow = {
  snapshot_id: string
  sector_id: string
  n_primary: number | null
  n_multi: number | null
  n_entities: number | null
  supply_density: number | null
  permissive_share: number | null
  chip_share: number | null
  safetensors_share: number | null
  low_sample: boolean | null
  gap_flag: boolean | null
  gap_reason: string | null
  display_name: string
  cluster_4: string | null
  cluster_15: string | null
  layer?: string | null
}

export type MatrixCell = {
  sector_id: string
  entity_id: string
  n_primary: number
}

export type QualityData = {
  meta: SnapshotMeta | null
  fetch_stats: Array<{ platform: string; ok: number; fail: number; attempts: number }>
  failures: Array<{ platform: string; url: string; http_status: number | null; error: string | null }>
  account_status: Array<{ status: string; n: number }>
  n_pending_sectors: number
  truncated_accounts: Array<{ entity_id: string; platform: string }>
  accounts: Array<{
    entity_id: string
    status: string
    evidence_type: string | null
    evidence_url: string | null
  }>
}

export type ProvenanceRow = MetricEntityRow & {
  definition: string | null
  scale: Scale | null
  fill_hint: string | null
}

export type Manifest = {
  snapshot_id: string
  generated_at: string
  data_note: string
  modules: Record<string, boolean>
}

export type BenchmarkScore = {
  score: number | null
  model: string | null
  eval_date: string | null
  source_url: string | null
  leaderboard: string | null
}

export type BenchmarksData = {
  by_entity: Record<string, Record<string, BenchmarkScore>>
  rows: Array<{
    entity_id: string
    model_name: string | null
    canonical_id: string | null
    leaderboard: string | null
    metric_no: number
    submetric: string | null
    score: number | null
    scale: string | null
    is_primary: boolean
    eval_date: string | null
    source_url: string | null
    open_source: string | null
    note: string | null
  }>
}

export type DerivativeBase = {
  base_model: string
  entity_id: string | null
  n: number
  n_quantized: number
  capped: boolean
}

export type DerivativeRow = {
  base_model: string
  derivative_id: string
  author: string | null
  name: string | null
  downloads: number | null
  likes: number | null
  derivative_type: string | null
  sector: string | null
  source_url: string | null
}

export type DerivativesData = {
  total: number
  quantized: number
  quantized_share: number | null
  bases: DerivativeBase[]
  capped_bases: string[]
  sector_dist: Array<{ sector: string; count: number }>
  review_sectors: Array<{ sector: string; count: number }>
  top_rows: DerivativeRow[]
}

export type MirrorRow = {
  entity_id: string | null
  org: string
  repo: string
  is_github_mirror: boolean | null
  is_ai_related: boolean | null
  evidence_url: string | null
  stars: number | null
  forks: number | null
  org_role: string | null
  attribution_status: string | null
  note: string | null
}

export type MirrorsData = {
  total: number
  by_entity: Record<string, { n: number; n_ai: number; n_mirror: number }>
  pending_alibaba: number
  pending_note: string
  rows: MirrorRow[]
}

export type FilingRow = {
  entity_id: string | null
  year: number | null
  city: string | null
  record_type: string | null
  unit_name: string | null
  record_name: string | null
  record_no: string | null
  announcement_url: string | null
  as_of: string | null
  match_status: string | null
}

export type FilingsData = {
  total: number
  by_year: Array<{ year: number | null; count: number }>
  by_city: Array<{ city: string; count: number }>
  by_entity: Array<{ entity_id: string; count: number }>
  group_other: FilingRow[]
  rows: FilingRow[]
}

export type EntityDetail = {
  entity: DimEntity
  accounts: AccountRow[]
  metrics24: MetricEntityRow[]
  assets: AssetRow[]
  repo_health: RepoHealthRow[]
  gov: GovRow[]
  scores: ScoreRow[]
  benchmarks?: Array<Record<string, unknown>>
  derivatives?: DerivativeBase[]
  derivative_rows?: DerivativeRow[]
  mirrors?: MirrorRow[]
  filings?: FilingRow[]
}
