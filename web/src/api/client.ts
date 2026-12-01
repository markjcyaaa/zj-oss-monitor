import type {
  AssetRow,
  AssetsPage,
  BenchmarksData,
  DerivativesData,
  EntityDetail,
  EntityRow,
  Envelope,
  FilingsData,
  Manifest,
  MatrixCell,
  MetricAllRow,
  MetricEntityRow,
  MirrorsData,
  Overview,
  ProvenanceRow,
  QualityData,
  SectorRow,
  SnapshotMeta,
} from './types'

/**
 * 纯静态模式：数据位于 data/<snapshot>/ 下，由 manifest.json 声明本期有哪些模块。
 * BASE_URL 由构建配置决定，因此直接部署到 GitHub Pages 子路径也能正常工作。
 */
const DATA_BASE: string = `${import.meta.env.BASE_URL}data`

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function fetchJsonAt<T>(rel: string): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${DATA_BASE}/${rel}`, { headers: { Accept: 'application/json' } })
  } catch (err) {
    const msg = err instanceof Error ? err.message : '数据文件读取失败'
    throw new ApiError(msg, 0)
  }
  if (!res.ok) {
    throw new ApiError(`数据文件缺失：${rel}（${res.status}）`, res.status)
  }
  return (await res.json()) as T
}

function snapRel(snapshot: string, rel: string) {
  return `${encodeURIComponent(snapshot)}/${rel}`
}

/** 资产全量只读一次，后续筛选在内存完成 */
const assetsCache = new Map<string, AssetRow[]>()
async function loadAssets(snapshot: string): Promise<AssetRow[]> {
  const hit = assetsCache.get(snapshot)
  if (hit) return hit
  const d = await fetchJsonAt<Envelope<{ total: number; rows: AssetRow[] }>>(
    snapRel(snapshot, 'assets.json'),
  )
  assetsCache.set(snapshot, d.data.rows)
  return d.data.rows
}

export type AssetQuery = {
  entity?: string
  sector?: string
  platform?: string
  type?: string
  q?: string
  review?: string
  page?: number
  page_size?: number
}

export const api = {
  snapshots: () => fetchJsonAt<Envelope<SnapshotMeta[]>>('snapshots.json'),

  manifest: (snapshot: string) => fetchJsonAt<Manifest>(snapRel(snapshot, 'manifest.json')),

  overview: (snapshot: string) =>
    fetchJsonAt<Envelope<Overview>>(snapRel(snapshot, 'overview.json')),

  entities: (snapshot: string) =>
    fetchJsonAt<Envelope<EntityRow[]>>(snapRel(snapshot, 'entities.json')),

  entity: (entityId: string, snapshot: string) =>
    fetchJsonAt<Envelope<EntityDetail>>(
      snapRel(snapshot, `entities/${encodeURIComponent(entityId)}.json`),
    ),

  sectors: (snapshot: string) =>
    fetchJsonAt<Envelope<SectorRow[]>>(snapRel(snapshot, 'sectors.json')),

  sectorMatrix: (snapshot: string) =>
    fetchJsonAt<Envelope<MatrixCell[]>>(snapRel(snapshot, 'sectors_matrix.json')),

  benchmarks: (snapshot: string) =>
    fetchJsonAt<Envelope<BenchmarksData>>(snapRel(snapshot, 'benchmarks.json')),

  derivatives: (snapshot: string) =>
    fetchJsonAt<Envelope<DerivativesData>>(snapRel(snapshot, 'derivatives.json')),

  mirrors: (snapshot: string) =>
    fetchJsonAt<Envelope<MirrorsData>>(snapRel(snapshot, 'mirrors.json')),

  filings: (snapshot: string) =>
    fetchJsonAt<Envelope<FilingsData>>(snapRel(snapshot, 'filings.json')),

  assets: async (snapshot: string, opts: AssetQuery): Promise<Envelope<AssetsPage>> => {
    let rows = await loadAssets(snapshot)
    if (opts.entity) rows = rows.filter((r) => r.entity_id === opts.entity)
    if (opts.sector) rows = rows.filter((r) => r.sector_id === opts.sector)
    if (opts.platform) rows = rows.filter((r) => r.platform === opts.platform)
    if (opts.type) rows = rows.filter((r) => r.asset_type === opts.type)
    if (opts.review) rows = rows.filter((r) => r.review_status === opts.review)
    if (opts.q) {
      const kw = opts.q.toLowerCase()
      rows = rows.filter(
        (r) =>
          r.asset_id.toLowerCase().includes(kw) ||
          (r.entity_name ?? '').toLowerCase().includes(kw),
      )
    }
    const total = rows.length
    const page = opts.page ?? 1
    const size = opts.page_size ?? 50
    const start = (page - 1) * size
    return {
      snapshot_id: snapshot,
      data_note: '',
      data: { total, page, rows: rows.slice(start, start + size) },
    }
  },

  metrics24: (snapshot: string, entity: string) =>
    entity === 'all'
      ? fetchJsonAt<Envelope<MetricAllRow[]>>(snapRel(snapshot, 'metrics24_all.json'))
      : fetchJsonAt<Envelope<MetricEntityRow[]>>(
          snapRel(snapshot, `metrics24/${encodeURIComponent(entity)}.json`),
        ),

  provenance: async (snapshot: string, metricNo: number, entityId: string) => {
    const d = await fetchJsonAt<Envelope<Record<string, ProvenanceRow>>>(
      snapRel(snapshot, 'provenance.json'),
    )
    const row = d.data[`${metricNo}:${entityId}`]
    if (!row) throw new ApiError('该指标暂无依据记录', 404)
    return { snapshot_id: d.snapshot_id, data_note: d.data_note, data: row } as Envelope<ProvenanceRow>
  },

  quality: (snapshot: string) =>
    fetchJsonAt<Envelope<QualityData>>(snapRel(snapshot, 'quality.json')),
}

export { DATA_BASE }

/** 静态模式下 CSV 由浏览器本地生成，不再请求服务端 */
export function toCsv(rows: Record<string, unknown>[]): string {
  if (!rows.length) return ''
  const cols = Object.keys(rows[0])
  const esc = (v: unknown) => {
    const s = v === null || v === undefined ? '' : String(v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  return [cols.join(','), ...rows.map((r) => cols.map((c) => esc(r[c])).join(','))].join('\n')
}

export function downloadCsv(filename: string, rows: Record<string, unknown>[]) {
  const blob = new Blob(['\ufeff' + toCsv(rows)], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

export type { AssetRow }
