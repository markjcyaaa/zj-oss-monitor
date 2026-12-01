import { Fragment, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { useSnapshot } from '../components/SnapshotContext'
import { useEntities, useEntityDetail, useMetrics24All, useMetrics24Entity } from '../api/hooks'
import { PageHeader, FilterBar, FilterItem } from '../components/PageHeader'
import { ErrorState, EmptyState, Skeleton } from '../components/states'
import { MetricCoverage, type CoverageItem } from '../charts/MetricCoverage'
import { StatusTag, ScaleTag } from '../components/tags'
import { ScoreCell } from '../components/ScoreCell'
import { fmtBig, fmtInt } from '../lib/format'
import { buildPath, useUrlParams } from '../lib/url'
import { zh } from '../locales/zh'
import type { MetricAllRow, MetricEntityRow, MetricStatus } from '../api/types'

const DIMS = ['产业链自主可控', '技术创新能力', '创新生态成熟度']

/** 公开开源数据可测的 15 项：5 项直测 + 10 项代理 */
const IN_SCOPE = new Set([3, 5, 7, 10, 12, 13, 15, 16, 17, 18, 19, 21, 22, 23, 24])
/** 参考项：榜单 8/9/11、备案 14，放进主表但不计入维度得分 */
const REFERENCE = new Set([8, 9, 11, 14])
/** 仍留在页底折叠区的 5 项 */
const OUT_OF_SCOPE = new Set([1, 2, 4, 6, 20])
const STATUS_ORDER: MetricStatus[] = ['scored', 'proxy', 'missing']
const OUT_REASON: Record<number, string> = {
  1: '需课题组按公开技术资料人工填报',
  2: '需课题组按公开技术资料人工填报',
  4: '需政务开放数据',
  6: '公开社区指数不提供开发者层数据',
  20: '需政务开放数据',
}

type Row = {
  metric_no: number
  name: string
  dim1: string
  attr?: string | null
  status?: MetricStatus | null
  scale?: 'share' | 'rank' | null
  raw_value?: number | null
  score?: number | null
  definition?: string | null
  fill_hint?: string | null
  n_applicable?: number | null
  note?: string | null
  counts?: Partial<Record<MetricStatus, number>>
}

function dominant(counts: Partial<Record<MetricStatus, number>>): MetricStatus {
  let best: MetricStatus = 'missing'
  let bestN = -1
  for (const s of STATUS_ORDER) {
    const n = counts[s] ?? 0
    if (n > bestN) {
      best = s
      bestN = n
    }
  }
  return best
}

function normalizeAll(rows: MetricAllRow[]): Row[] {
  return rows.map((r) => {
    const counts: Partial<Record<MetricStatus, number>> = {}
    for (const c of r.status_counts ?? []) counts[c.status] = c.n
    return {
      metric_no: r.metric_no,
      name: r.name,
      dim1: r.dim1,
      counts,
    }
  })
}

function Group({
  dim,
  rows,
  entityId,
  snapshot,
  allMode,
  statusFilter,
  dimScore,
}: {
  dim: string
  rows: Row[]
  entityId?: string
  snapshot?: string
  allMode: boolean
  statusFilter: MetricStatus | 'all'
  dimScore?: { score: number | null; n_used: number | null; n_total: number | null }
}) {
  const [open, setOpen] = useState(true)
  const [expanded, setExpanded] = useState<number | null>(null)

  const shown = rows.filter((r) => {
    if (statusFilter === 'all') return true
    if (allMode) return (r.counts?.[statusFilter] ?? 0) > 0
    return r.status === statusFilter
  })

  return (
    <section className="card">
      <button
        type="button"
        className="flex w-full items-center gap-2 px-4 py-2 text-left"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {open ? <ChevronDown size={14} aria-hidden /> : <ChevronRight size={14} aria-hidden />}
        <span className="text-h2 text-text-1">{dim}</span>
        {!allMode && dimScore && (
          <span className="text-small text-text-3">
            {dimScore.score !== null
              ? `得分 ${dimScore.score.toFixed(1)}，用了 ${dimScore.n_used ?? '—'}/${dimScore.n_total ?? '—'} 项`
              : zh.common.unavailable}
          </span>
        )}
      </button>
      {open && (
        <div className="overflow-auto px-4 pb-3">
          <table className="table-base">
            <thead>
              <tr>
                <th>序号</th>
                <th>指标</th>
                {allMode ? (
                  STATUS_ORDER.map((s) => (
                    <th key={s} className="num">
                      {zh.status[s]}
                    </th>
                  ))
                ) : (
                  <>
                    <th>原文属性</th>
                    <th>状态</th>
                    <th>标度</th>
                    <th className="num">原始值</th>
                    <th className="num">得分</th>
                    <th>定义</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 && (
                <tr>
                  <td colSpan={allMode ? 7 : 8}>
                    <EmptyState title="该筛选下没有指标" />
                  </td>
                </tr>
              )}
              {shown.map((r) => (
                <Fragment key={r.metric_no}>
                  <tr
                    key={r.metric_no}
                    className={!allMode && (r.status === 'missing' || r.status === 'proxy') ? 'cursor-pointer' : undefined}
                    onClick={() =>
                      !allMode && setExpanded((prev) => (prev === r.metric_no ? null : r.metric_no))
                    }
                  >
                    <td className="num">{r.metric_no}</td>
                    <td>
                      <span className="inline-flex items-center gap-1 flex-wrap">
                        {r.name}
                        {!allMode && r.status === 'proxy' && (
                          <span className="text-small text-text-3">（代理）</span>
                        )}
                        {(r.metric_no === 7 || r.metric_no === 19) && (
                          <span className="text-small text-warn-fg" title="两项数据来源相近，高度相关">
                            相关
                          </span>
                        )}
                        {!allMode && REFERENCE.has(r.metric_no) && r.note && (
                          <span className="block text-small text-text-3">{r.note}</span>
                        )}
                      </span>
                    </td>
                    {allMode ? (
                      STATUS_ORDER.map((s) => (
                        <td key={s} className="num">
                          {fmtInt(r.counts?.[s] ?? 0)}
                        </td>
                      ))
                    ) : (
                      <>
                        <td>{r.attr ?? '—'}</td>
                        <td>{r.status ? <StatusTag status={r.status} /> : '—'}</td>
                        <td>
                          <ScaleTag scale={r.scale} />
                        </td>
                        <td className="num" title={String(r.raw_value ?? '')}>
                          {r.raw_value === null || r.raw_value === undefined ? '—' : fmtBig(r.raw_value)}
                        </td>
                        <td>
                          {r.status === 'external' || r.status === 'manual' ? (
                            <span className="text-small text-text-3">{zh.common.notInDimScore}</span>
                          ) : (
                            <ScoreCell
                              snapshot={snapshot}
                              entityId={entityId}
                              metricNo={r.metric_no}
                              score={r.score ?? null}
                              nUsed={r.n_applicable}
                              nTotal={r.n_applicable}
                              compact
                              label={`${r.name}（${r.dim1}）`}
                              definition={r.definition}
                            />
                          )}
                        </td>
                        <td className="text-small text-text-3 max-w-[320px] truncate" title={r.definition ?? ''}>
                          {r.definition ?? '—'}
                        </td>
                      </>
                    )}
                  </tr>
                  {!allMode && expanded === r.metric_no && (r.status === 'missing' || r.status === 'proxy') && (
                    <tr key={`${r.metric_no}-detail`}>
                      <td />
                      <td colSpan={allMode ? 6 : 7} className="text-small text-text-2">
                        {r.status === 'missing' ? (
                          <>
                            <div>缺什么：{r.definition ?? '接口未返回定义。'}</div>
                            <div>从哪里补：{r.fill_hint ?? '接口未返回补数说明。'}</div>
                            {r.note && <div>备注：{r.note}</div>}
                          </>
                        ) : (
                          <>
                            <div>代理说明：{r.definition ?? '接口未返回定义。'}</div>
                            <div>适用资产数：{r.n_applicable ?? '—'}；备注：{r.note ?? '—'}</div>
                          </>
                        )}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

/** 研究边界外指标：默认折叠，避免主表出现大片空白行 */
function OutOfScope({ rows }: { rows: Row[] }) {
  const [open, setOpen] = useState(false)
  return (
    <section className="card">
      <button
        type="button"
        className="flex w-full items-start gap-2 px-4 py-3 text-left"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {open ? (
          <ChevronDown size={14} aria-hidden className="mt-1" />
        ) : (
          <ChevronRight size={14} aria-hidden className="mt-1" />
        )}
        <span>
          <span className="text-h2 text-text-1">{zh.notes.outOfScopeTitle}（{rows.length} 项）</span>
          <span className="block text-small text-text-3 mt-1">{zh.notes.outOfScopeDesc}</span>
        </span>
      </button>
      {open && (
        <div className="overflow-auto px-4 pb-3">
          <table className="table-base">
            <thead>
              <tr>
                <th>序号</th>
                <th>指标</th>
                <th>原文属性</th>
                <th>所属维度</th>
                <th>本期处理方式</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.metric_no}>
                  <td className="num">{r.metric_no}</td>
                  <td>{r.name}</td>
                  <td>{r.attr ?? '—'}</td>
                  <td className="text-small text-text-3">{r.dim1}</td>
                  <td className="text-small text-text-2">{OUT_REASON[r.metric_no] ?? '不在开源数据可测范围'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export function Metrics24() {
  const { snapshot } = useSnapshot()
  const { get, set } = useUrlParams()
  const entityId = get('entity', 'all')
  const statusFilter = (get('status', 'all') as MetricStatus | 'all') || 'all'
  const allMode = entityId === 'all'

  const entities = useEntities(snapshot)
  const all = useMetrics24All(snapshot, allMode)
  const one = useMetrics24Entity(allMode ? undefined : entityId, snapshot)
  const detail = useEntityDetail(allMode ? undefined : entityId, snapshot)

  const allRows: Row[] = useMemo(() => {
    if (allMode) return normalizeAll((all.data as MetricAllRow[]) ?? [])
    return ((one.data as MetricEntityRow[]) ?? []).map((r) => ({ ...r }))
  }, [allMode, all.data, one.data])

  const rows: Row[] = useMemo(() => allRows.filter((r) => IN_SCOPE.has(r.metric_no)), [allRows])
  const refRows: Row[] = useMemo(
    () => allRows.filter((r) => REFERENCE.has(r.metric_no)),
    [allRows],
  )
  const outRows: Row[] = useMemo(
    () => allRows.filter((r) => OUT_OF_SCOPE.has(r.metric_no)),
    [allRows],
  )

  const coverage: CoverageItem[] = useMemo(
    () =>
      rows.map((r) => ({
        metric_no: r.metric_no,
        name: r.name,
        dim1: r.dim1,
        status: allMode ? dominant(r.counts ?? {}) : (r.status ?? 'missing'),
      })),
    [rows, allMode],
  )

  const statusCounts = useMemo(() => {
    const c: Record<string, number> = {}
    for (const it of coverage) c[it.status] = (c[it.status] ?? 0) + 1
    return c
  }, [coverage])

  const loading = allMode ? all.isLoading : one.isLoading
  const error = allMode ? all.error : one.error
  const refetch = allMode ? () => all.refetch() : () => one.refetch()

  const groupScore = (dim: string) => {
    const s = detail.data?.scores.find((x) => x.dim1 === dim)
    return s ? { score: s.score, n_used: s.n_used, n_total: s.n_total } : undefined
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="24 项指标"
        subtitle="三维度得分只由本页可测指标汇总；研究边界外指标不计入维度得分"
      />

      <FilterBar>
        <FilterItem label="主体">
          <select
            className="select"
            value={entityId}
            onChange={(e) => set({ entity: e.target.value === 'all' ? null : e.target.value, status: null })}
          >
            <option value="all">全部主体概览</option>
            {(entities.data ?? []).map((e) => (
              <option key={e.entity_id} value={e.entity_id}>
                {e.entity_name}
              </option>
            ))}
          </select>
        </FilterItem>
        <FilterItem label="只看">
          <select
            className="select"
            value={statusFilter}
            onChange={(e) => set({ status: e.target.value === 'all' ? null : e.target.value })}
          >
            <option value="all">全部</option>
            {STATUS_ORDER.map((s) => (
              <option key={s} value={s}>
                {zh.status[s]}
              </option>
            ))}
          </select>
        </FilterItem>
        {!allMode && (
          <Link className="btn ml-auto" to={buildPath(`/entities/${entityId}`, { snapshot })}>
            进入主体详情
          </Link>
        )}
      </FilterBar>

      {loading ? (
        <div className="card p-4">
          <Skeleton rows={6} />
        </div>
      ) : error ? (
        <div className="card p-4">
          <ErrorState error={error} onRetry={refetch} />
          {allMode && (
            <div className="text-small text-text-3 text-center">
              “全部主体概览”依赖的接口未返回，可先切换到单个主体查看。
            </div>
          )}
        </div>
      ) : (
        <>
          <MetricCoverage
            items={coverage}
            snapshot={snapshot}
            sourceNote={`直测 ${statusCounts.scored ?? 0} · 代理 ${statusCounts.proxy ?? 0} · 缺失 ${statusCounts.missing ?? 0}（参考项 4 项单列，边界外 5 项见页末）`}
          />
          <div className="text-small text-text-3">
            可测情况：直测 {statusCounts.scored ?? 0} 项 · 代理 {statusCounts.proxy ?? 0} 项 · 缺失{' '}
            {statusCounts.missing ?? 0} 项
            {allMode && '（全部主体概览下，每格取该指标出现最多的状态）'}
          </div>

          {DIMS.map((dim) => (
            <Group
              key={dim}
              dim={dim}
              rows={rows.filter((r) => r.dim1 === dim)}
              entityId={allMode ? undefined : entityId}
              snapshot={snapshot}
              allMode={allMode}
              statusFilter={statusFilter}
              dimScore={groupScore(dim)}
            />
          ))}

          <Group
            dim="参考项（不计入维度得分）"
            rows={refRows}
            entityId={allMode ? undefined : entityId}
            snapshot={snapshot}
            allMode={allMode}
            statusFilter={statusFilter}
          />

          <OutOfScope rows={outRows} />
        </>
      )}
    </div>
  )
}
