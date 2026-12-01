import { useMemo } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { ColumnDef, SortingState, Updater } from '@tanstack/react-table'
import { useSnapshot } from '../components/SnapshotContext'
import { useBenchmarks, useEntities, useManifest, useSectorMatrix, useSectors } from '../api/hooks'
import { PageHeader, FilterBar, FilterItem } from '../components/PageHeader'
import { ErrorState, Skeleton } from '../components/states'
import { DataTable } from '../components/DataTable'
import { ScoreCell } from '../components/ScoreCell'
import { Popover } from '../components/Popover'
import { SectorDot } from '../components/tags'
import { ScatterEntities, AXIS_LABELS, type AxisKey } from '../charts/ScatterEntities'
import { buildSectorColorMap } from '../theme/sectorColor'
import { buildPath, useUrlParams } from '../lib/url'
import { fmtInt } from '../lib/format'
import { downloadCsv } from '../lib/export'
import { zh } from '../locales/zh'
import type { EntityRow } from '../api/types'

const DIMS = ['产业链自主可控', '技术创新能力', '创新生态成熟度']
const AXIS_KEYS: AxisKey[] = ['dim1', 'dim2', 'dim3', 'models', 'datasets', 'recent']

function parseSort(raw: string): SortingState {
  if (!raw) return []
  return raw
    .split(',')
    .map((p) => {
      const [id, dir] = p.split(':')
      return id ? { id, desc: dir !== 'asc' } : null
    })
    .filter((s): s is SortingState[number] => s !== null)
}

export function Entities() {
  const { snapshot } = useSnapshot()
  const navigate = useNavigate()
  const { get, getMulti, set } = useUrlParams()
  const entities = useEntities(snapshot)
  const sectors = useSectors(snapshot)
  const matrix = useSectorMatrix(snapshot)
  const benchmarks = useBenchmarks(snapshot)
  const manifest = useManifest(snapshot)
  const benchAvailable = manifest.data?.modules.benchmarks !== false

  const xKey = (get('x') || 'dim2') as AxisKey
  const yKey = (get('y') || 'dim3') as AxisKey
  const sizeKey = (get('size') || 'models') as AxisKey
  const selectedSectors = getMulti('sector')
  const sorting = parseSort(get('sort'))

  const colorMap = useMemo(() => buildSectorColorMap(sectors.data ?? []), [sectors.data])

  const filtered = useMemo(() => {
    let list = entities.data ?? []
    if (selectedSectors.length > 0) {
      const allowed = new Set(
        (matrix.data ?? [])
          .filter((c) => selectedSectors.includes(c.sector_id) && c.n_primary > 0)
          .map((c) => c.entity_id),
      )
      list = list.filter((e) => allowed.has(e.entity_id))
    }
    return list
  }, [entities.data, matrix.data, selectedSectors])

  const columns = useMemo<ColumnDef<EntityRow, unknown>[]>(() => {
    const scoreCol = (dim: string, header: string): ColumnDef<EntityRow, unknown> => ({
      id: dim,
      header:
        dim === '技术创新能力'
          ? () => (
              <span className="inline-flex items-center gap-1">
                {header}
                <span className="text-text-3" title={zh.dimHints['技术创新能力']} aria-label="维度说明">
                  ⓘ
                </span>
              </span>
            )
          : header,
      accessorFn: (row) => row.scores?.[dim]?.score ?? -1,
      cell: ({ row }) => {
        const s = row.original.scores?.[dim]
        return (
          <ScoreCell
            snapshot={snapshot}
            entityId={row.original.entity_id}
            score={s?.score ?? null}
            nUsed={s?.n_used ?? null}
            nTotal={s?.n_total ?? null}
            label={`${row.original.entity_name} · ${dim}`}
            definition={`${dim}维度得分 = 该维度下直测与代理指标得分的算术平均。`}
            refText={`使用 ${s?.n_used ?? '—'} / ${s?.n_total ?? '—'} 项指标`}
            rawText="维度得分为汇总值，单项原始值见主体详情。"
          />
        )
      },
      meta: { num: true },
    })
    return [
      {
        id: 'entity_name',
        header: '主体',
        accessorKey: 'entity_name',
        cell: ({ row }) => (
          <Link
            to={buildPath(`/entities/${row.original.entity_id}`, { snapshot })}
            onClick={(e) => e.stopPropagation()}
          >
            {row.original.entity_name}
          </Link>
        ),
      },
      scoreCol('产业链自主可控', '产业链自主可控'),
      scoreCol('技术创新能力', '技术创新能力'),
      scoreCol('创新生态成熟度', '创新生态成熟度'),
      ...([
        ['8', '语言能力（OpenCompass）'],
        ['9', '推理能力（OpenCompass）'],
        ['11', '生成能力（OpenCompass）'],
      ] as const).map(([no, label]): ColumnDef<EntityRow, unknown> => ({
        id: `bench_${no}`,
        header: label,
        accessorFn: (row) => benchmarks.data?.by_entity?.[row.entity_id]?.[no]?.score ?? -1,
        cell: ({ row }) => {
          if (!benchAvailable) {
            return <span className="text-small text-text-3">本期未采集</span>
          }
          const b = benchmarks.data?.by_entity?.[row.original.entity_id]?.[no]
          if (b?.score === null || b?.score === undefined) {
            return <span className="text-small text-text-3">榜单未收录</span>
          }
          return (
            <span className="num" title={`${b.model ?? ''}｜${b.eval_date ?? ''}｜${b.leaderboard ?? ''}`}>
              {b.score.toFixed(1)}
            </span>
          )
        },
        meta: { num: true },
      })),
      {
        id: 'n_models',
        header: '模型数',
        accessorKey: 'n_models',
        cell: ({ getValue }) => fmtInt(getValue() as number | null),
        meta: { num: true },
      },
    ]
  }, [snapshot, benchmarks.data, benchAvailable])

  const onSortingChange = (updater: Updater<SortingState>) => {
    const next = typeof updater === 'function' ? updater(sorting) : updater
    set({
      sort: next.map((s) => `${s.id}:${s.desc ? 'desc' : 'asc'}`).join(','),
    })
  }

  const exportRows = (rows: EntityRow[]) => {
    downloadCsv(
      `entities_${snapshot}`,
      ['主体', '产业链自主可控', '技术创新能力', '创新生态成熟度',
       '语言能力(OpenCompass)', '推理能力(OpenCompass)', '生成能力(OpenCompass)',
       '模型数', '数据集数', '近90天发布'],
      rows.map((r) => [
        r.entity_name,
        r.scores?.[DIMS[0]]?.score ?? '',
        r.scores?.[DIMS[1]]?.score ?? '',
        r.scores?.[DIMS[2]]?.score ?? '',
        benchmarks.data?.by_entity?.[r.entity_id]?.['8']?.score ?? '',
        benchmarks.data?.by_entity?.[r.entity_id]?.['9']?.score ?? '',
        benchmarks.data?.by_entity?.[r.entity_id]?.['11']?.score ?? '',
        r.n_models ?? '',
        r.n_datasets ?? '',
        r.n_recent_90d ?? '',
      ]),
    )
  }

  const sectorPicker = (
    <Popover
      width={320}
      label="选择赛道"
      trigger={
        <span className="btn">
          {selectedSectors.length > 0 ? `赛道（${selectedSectors.length}）` : '赛道（全部）'}
        </span>
      }
    >
      <div className="max-h-[320px] overflow-auto flex flex-col gap-1">
        {(sectors.data ?? []).map((s) => {
          const entry = colorMap.get(s.sector_id)
          const checked = selectedSectors.includes(s.sector_id)
          return (
            <label key={s.sector_id} className="flex items-center gap-2 text-small">
              <input
                type="checkbox"
                checked={checked}
                onChange={() => {
                  const next = checked
                    ? selectedSectors.filter((id) => id !== s.sector_id)
                    : [...selectedSectors, s.sector_id]
                  set({ sector: next })
                }}
              />
              <SectorDot name={s.display_name} token={entry?.token} hatch={entry?.hatch} />
            </label>
          )
        })}
      </div>
      {selectedSectors.length > 0 && (
        <button type="button" className="btn mt-2" onClick={() => set({ sector: null })}>
          清除赛道筛选
        </button>
      )}
    </Popover>
  )

  const missingDims = (entities.data ?? []).filter(
    (e) => DIMS.every((d) => e.scores?.[d]?.score === null || e.scores?.[d]?.score === undefined),
  )

  return (
    <div className="space-y-4">
      <PageHeader
        title="主体对比"
        subtitle={zh.notes.rankScale}
        actions={
          <button type="button" className="btn" onClick={() => exportRows(filtered)}>
            导出 CSV
          </button>
        }
      />
      <FilterBar>
        {sectorPicker}
        <FilterItem label="横轴">
          <select className="select" value={xKey} onChange={(e) => set({ x: e.target.value })}>
            {AXIS_KEYS.map((k) => (
              <option key={k} value={k}>
                {AXIS_LABELS[k]}
              </option>
            ))}
          </select>
        </FilterItem>
        <FilterItem label="纵轴">
          <select className="select" value={yKey} onChange={(e) => set({ y: e.target.value })}>
            {AXIS_KEYS.map((k) => (
              <option key={k} value={k}>
                {AXIS_LABELS[k]}
              </option>
            ))}
          </select>
        </FilterItem>
        <FilterItem label="气泡大小">
          <select className="select" value={sizeKey} onChange={(e) => set({ size: e.target.value })}>
            <option value="models">模型数</option>
            <option value="datasets">数据集数</option>
          </select>
        </FilterItem>
      </FilterBar>

      {entities.isLoading ? (
        <div className="card p-4">
          <Skeleton rows={6} />
        </div>
      ) : entities.error ? (
        <div className="card p-4">
          <ErrorState error={entities.error} onRetry={() => entities.refetch()} />
        </div>
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
          <div className="xl:col-span-7">
            <ScatterEntities
              entities={filtered}
              xKey={xKey}
              yKey={yKey}
              sizeKey={sizeKey}
              snapshot={snapshot}
              onPick={(id) => navigate(buildPath(`/entities/${id}`, { snapshot }))}
            />
          </div>
          <div className="xl:col-span-5 card p-4">
            <div className="flex items-center gap-1 mb-2">
              <h2 className="text-h2 text-text-1">主体表</h2>
            </div>
            <DataTable
              data={filtered}
              columns={columns}
              rowKey={(r) => r.entity_id}
              sorting={sorting}
              onSortingChange={onSortingChange}
              onRowClick={(r) => navigate(buildPath(`/entities/${r.entity_id}`, { snapshot }))}
              onExport={exportRows}
            />
          </div>
        </div>
      )}

      {missingDims.length > 0 && (
        <div className="text-small text-text-3">
          以下主体三个维度均可测项不足，未纳入对比：
          {missingDims.map((e) => (
            <Link key={e.entity_id} to={buildPath(`/entities/${e.entity_id}`, { snapshot })} className="mx-1">
              {e.entity_name}
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
