import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowDown, ArrowUp, Minus } from 'lucide-react'
import { useSnapshot } from '../components/SnapshotContext'
import { useEntities, useMetrics24All } from '../api/hooks'
import { PageHeader, FilterBar, FilterItem } from '../components/PageHeader'
import { ErrorState, EmptyState, Skeleton } from '../components/states'
import { NoticeBar } from '../components/DataNote'
import { TrendLine } from '../charts/TrendLine'
import { StatCard } from '../components/StatCard'
import { fmtDelta, fmtInt, fmtScore } from '../lib/format'
import { buildPath, useUrlParams } from '../lib/url'
import { zh } from '../locales/zh'
import type { EntityRow, MetricAllRow } from '../api/types'

const DIMS = ['产业链自主可控', '技术创新能力', '创新生态成熟度']

function measureCount(rows: MetricAllRow[] | undefined) {
  if (!rows) return 0
  return rows.filter((r) =>
    (r.status_counts ?? []).some((c) => (c.status === 'scored' || c.status === 'proxy') && c.n > 0),
  ).length
}

function Delta({ v }: { v: number | null }) {
  if (v === null) return <span className="text-small text-text-3">—</span>
  const Icon = v > 0 ? ArrowUp : v < 0 ? ArrowDown : Minus
  return (
    <span className="inline-flex items-center gap-1 num text-text-1">
      <Icon size={12} aria-hidden />
      {fmtDelta(v)}
    </span>
  )
}

export function Compare() {
  const { snapshot, snapshots } = useSnapshot()
  const { get, set } = useUrlParams()
  const base = get('base') || snapshots[0]?.snapshot_id || snapshot
  const cmp = get('cmp') || snapshots[snapshots.length - 1]?.snapshot_id || snapshot
  const [dim, setDim] = useState(DIMS[0])

  const baseEnt = useEntities(base)
  const cmpEnt = useEntities(cmp)
  const baseMetrics = useMetrics24All(base, true)
  const cmpMetrics = useMetrics24All(cmp, true)

  const baseMeta = snapshots.find((s) => s.snapshot_id === base)
  const cmpMeta = snapshots.find((s) => s.snapshot_id === cmp)
  const nameDiff =
    baseMeta?.seed_version && cmpMeta?.seed_version && baseMeta.seed_version !== cmpMeta.seed_version

  const changes = useMemo(() => {
    const b = new Map<string, EntityRow>((baseEnt.data ?? []).map((e) => [e.entity_id, e]))
    const c = new Map<string, EntityRow>((cmpEnt.data ?? []).map((e) => [e.entity_id, e]))
    let added = 0
    let removed = 0
    for (const id of new Set([...b.keys(), ...c.keys()])) {
      const be = b.get(id)
      const ce = c.get(id)
      const bv = (be?.n_models ?? 0) + (be?.n_datasets ?? 0)
      const cv = (ce?.n_models ?? 0) + (ce?.n_datasets ?? 0)
      const d = cv - bv
      if (d > 0) added += d
      if (d < 0) removed += -d
    }
    return { added, removed, nBase: b.size, nCmp: c.size }
  }, [baseEnt.data, cmpEnt.data])

  const metricDelta = measureCount(cmpMetrics.data as MetricAllRow[] | undefined) - measureCount(baseMetrics.data as MetricAllRow[] | undefined)
  const metricUnavailable = baseMetrics.isError || cmpMetrics.isError

  const paired = useMemo(() => {
    const c = new Map((cmpEnt.data ?? []).map((e) => [e.entity_id, e]))
    return (baseEnt.data ?? [])
      .filter((e) => c.has(e.entity_id))
      .map((e) => {
        const other = c.get(e.entity_id)!
        const rows = DIMS.map((d) => ({
          dim: d,
          base: e.scores?.[d]?.score ?? null,
          cmp: other.scores?.[d]?.score ?? null,
        }))
        return { entity: e, other, rows }
      })
  }, [baseEnt.data, cmpEnt.data])

  const trendSeries = useMemo(() => {
    return paired
      .filter((p) => {
        const r = p.rows.find((x) => x.dim === dim)
        return r && r.base !== null && r.cmp !== null
      })
      .sort((a, b) => {
        const av = a.rows.find((x) => x.dim === dim)?.cmp ?? 0
        const bv = b.rows.find((x) => x.dim === dim)?.cmp ?? 0
        return bv - av
      })
      .slice(0, 8)
      .map((p) => ({
        name: p.entity.entity_name,
        points: [
          [base, p.rows.find((x) => x.dim === dim)?.base ?? null] as [string, number | null],
          [cmp, p.rows.find((x) => x.dim === dim)?.cmp ?? null] as [string, number | null],
        ],
      }))
  }, [paired, dim, base, cmp])

  const loading = baseEnt.isLoading || cmpEnt.isLoading
  const error = baseEnt.error || cmpEnt.error

  if (snapshots.length < 2) {
    return (
      <div className="space-y-4">
        <PageHeader title="断面对比" />
        <div className="card p-4">
          <EmptyState
            title="只有一个断面"
            desc="断面对比需要至少两个断面，当前库中只有一个断面。"
          />
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="断面对比"
        subtitle="占比类指标跨断面可比；名次类指标受名单影响，仅供参考"
      />

      <FilterBar>
        <FilterItem label="基准断面">
          <select className="select" value={base} onChange={(e) => set({ base: e.target.value })}>
            {snapshots.map((s) => (
              <option key={s.snapshot_id} value={s.snapshot_id}>
                {s.snapshot_id}
              </option>
            ))}
          </select>
        </FilterItem>
        <FilterItem label="对比断面">
          <select className="select" value={cmp} onChange={(e) => set({ cmp: e.target.value })}>
            {snapshots.map((s) => (
              <option key={s.snapshot_id} value={s.snapshot_id}>
                {s.snapshot_id}
              </option>
            ))}
          </select>
        </FilterItem>
      </FilterBar>

      {nameDiff && <NoticeBar tone="warn">{zh.notes.compareNameChange}</NoticeBar>}

      {loading ? (
        <div className="card p-4">
          <Skeleton rows={6} />
        </div>
      ) : error ? (
        <div className="card p-4">
          <ErrorState
            error={error}
            onRetry={() => {
              baseEnt.refetch()
              cmpEnt.refetch()
            }}
          />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <StatCard
              title="新增资产数（近似）"
              value={fmtInt(changes.added)}
              hint="按主体模型数 + 数据集数之和的增量为正部分汇总"
            />
            <StatCard
              title="消失资产数（近似）"
              value={fmtInt(changes.removed)}
              hint="按主体模型数 + 数据集数之和的增量为负部分汇总"
            />
            <StatCard
              title="主体数变化"
              value={
                <span className="inline-flex items-center gap-1">
                  <Delta v={changes.nCmp - changes.nBase} />
                </span>
              }
              hint={`${changes.nBase} → ${changes.nCmp}`}
            />
            <StatCard
              title="可测指标项数变化"
              value={metricUnavailable ? <span className="text-body text-text-3">—</span> : <Delta v={metricDelta} />}
              hint={metricUnavailable ? '指标概览接口未返回' : '至少有一个主体直测或代理的指标数量'}
            />
          </div>

          <div className="card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <h2 className="text-h2 text-text-1">维度得分变化</h2>
              <label className="inline-flex items-center gap-1 text-small text-text-3">
                维度
                <select className="select" value={dim} onChange={(e) => setDim(e.target.value)}>
                  {DIMS.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {trendSeries.length === 0 ? (
              <EmptyState title="没有两个断面都有该维度得分的主体" />
            ) : (
              <TrendLine
                title={`${dim}：${base} → ${cmp}`}
                subtitle="只列两个断面均有得分的前 8 个主体；名次类指标受名单影响"
                series={trendSeries}
                xName="断面"
                yName="得分"
                height={320}
                snapshot={snapshot ?? undefined}
                sourceNote={`n=${trendSeries.length}`}
              />
            )}
          </div>

          <div className="card p-4 overflow-auto">
            <h2 className="text-h2 text-text-1 mb-2">主体维度得分明细</h2>
            <table className="table-base table-sticky-first">
              <thead>
                <tr>
                  <th>主体</th>
                  <th>维度</th>
                  <th className="num">基准 {base}</th>
                  <th className="num">对比 {cmp}</th>
                  <th className="num">差值</th>
                </tr>
              </thead>
              <tbody>
                {paired.flatMap((p) =>
                  p.rows.map((r) => (
                    <tr key={`${p.entity.entity_id}-${r.dim}`}>
                      <td>
                        <Link to={buildPath(`/entities/${p.entity.entity_id}`, { snapshot: cmp })}>
                          {p.entity.entity_name}
                        </Link>
                      </td>
                      <td>{r.dim}</td>
                      <td className="num">{fmtScore(r.base)}</td>
                      <td className="num">{fmtScore(r.cmp)}</td>
                      <td className="num">
                        <Delta
                          v={
                            r.base !== null && r.cmp !== null
                              ? Number((r.cmp - r.base).toFixed(1))
                              : null
                          }
                        />
                      </td>
                    </tr>
                  )),
                )}
              </tbody>
            </table>
            <div className="text-small text-text-3 mt-2">{zh.notes.compareRank}</div>
          </div>
        </>
      )}
    </div>
  )
}
