﻿import { useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import type { ColumnDef } from '@tanstack/react-table'
import { useSnapshot } from '../components/SnapshotContext'
import { useEntities, useDerivatives, useSectorMatrix, useSectors } from '../api/hooks'
import { PageHeader, FilterBar } from '../components/PageHeader'
import { ErrorState, Skeleton } from '../components/states'
import { DataTable } from '../components/DataTable'
import { NoticeBar } from '../components/DataNote'
import { SectorDot, SampleChip, GapFlag } from '../components/tags'
import { LayerBars } from '../charts/LayerBars'
import { DerivativeBars } from '../charts/DerivativeBars'
import { SectorMatrix } from '../charts/SectorMatrix'
import { buildSectorColorMap } from '../theme/sectorColor'
import { fmtInt, fmtShareAuto } from '../lib/format'
import { downloadCsv } from '../lib/export'
import { buildPath } from '../lib/url'
import { zh } from '../locales/zh'
import type { SectorRow } from '../api/types'

export function Sectors() {
  const { snapshot, meta } = useSnapshot()
  const navigate = useNavigate()
  const sectors = useSectors(snapshot)
  const matrix = useSectorMatrix(snapshot)
  const entities = useEntities(snapshot)
  const derivatives = useDerivatives(snapshot)

  const colorMap = useMemo(() => buildSectorColorMap(sectors.data ?? []), [sectors.data])

  const columns = useMemo<ColumnDef<SectorRow, unknown>[]>(
    () => [
      {
        id: 'display_name',
        header: '赛道',
        accessorKey: 'display_name',
        cell: ({ row }) => {
          const entry = colorMap.get(row.original.sector_id)
          return <SectorDot name={row.original.display_name} token={entry?.token} hatch={entry?.hatch} />
        },
      },
      {
        id: 'layer',
        header: '分层',
        accessorKey: 'layer',
        cell: ({ row }) => (
          <span className="text-small text-text-3">
            {row.original.layer === 'foundation'
              ? '通用基座'
              : row.original.layer === 'midstream'
                ? '通用能力组件'
                : row.original.layer === 'unclassified'
                  ? '未细分'
                  : '415X 垂直赛道'}
          </span>
        ),
      },
      {
        id: 'n_primary',
        header: '模型数（主赛道）',
        accessorFn: (r) => r.n_primary ?? -1,
        cell: ({ row }) => fmtInt(row.original.n_primary),
        meta: { num: true },
      },
      {
        id: 'n_entities',
        header: '涉及主体数',
        accessorFn: (r) => r.n_entities ?? -1,
        cell: ({ row }) => fmtInt(row.original.n_entities),
        meta: { num: true },
      },
      {
        id: 'permissive_share',
        header: '宽松协议占比',
        accessorFn: (r) => r.permissive_share ?? -1,
        cell: ({ row }) =>
          row.original.low_sample ? <span className="text-small text-text-3">—</span> : fmtShareAuto(row.original.permissive_share),
        meta: { num: true },
      },
      {
        id: 'chip_share',
        header: '国产芯片提及占比',
        accessorFn: (r) => r.chip_share ?? -1,
        cell: ({ row }) =>
          row.original.low_sample ? <span className="text-small text-text-3">—</span> : fmtShareAuto(row.original.chip_share),
        meta: { num: true },
      },
      {
        id: 'safetensors_share',
        header: '安全格式占比',
        accessorFn: (r) => r.safetensors_share ?? -1,
        cell: ({ row }) =>
          row.original.low_sample ? <span className="text-small text-text-3">—</span> : fmtShareAuto(row.original.safetensors_share),
        meta: { num: true },
      },
      {
        id: 'flags',
        header: '标记',
        enableSorting: false,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            {row.original.low_sample && <SampleChip n={row.original.n_primary} insufficient />}
            {row.original.gap_flag && <GapFlag reason={row.original.gap_reason} />}
          </span>
        ),
      },
    ],
    [colorMap],
  )

  const pending = meta?.n_pending_sectors ?? 0

  return (
    <div className="space-y-4">
      <PageHeader
        title="赛道供给"
        subtitle="赛道只出统计事实，不出合成分；数量需与涉及主体数并列阅读"
      />

      {pending > 0 && <NoticeBar tone="warn">{zh.notes.pendingSectors(pending)}</NoticeBar>}

      <FilterBar>
        <span className="text-text-3">分层口径</span>
        <span className="text-small text-text-2">
          通用基座 / 通用能力组件 / 415X 垂直赛道 / 未细分；同一模型只保留一个主赛道
        </span>
        <span className="text-small text-text-3 ml-auto">样本不足的赛道排序靠后，占比不计算</span>
      </FilterBar>

      {sectors.isLoading ? (
        <div className="card p-4">
          <Skeleton rows={6} />
        </div>
      ) : sectors.error ? (
        <div className="card p-4">
          <ErrorState error={sectors.error} onRetry={() => sectors.refetch()} />
        </div>
      ) : (
        <>
          <LayerBars sectors={sectors.data ?? []} snapshot={snapshot} />

          {matrix.isLoading ? (
            <div className="card p-4">
              <Skeleton rows={4} />
            </div>
          ) : matrix.error ? (
            <div className="card p-4">
              <ErrorState error={matrix.error} onRetry={() => matrix.refetch()} />
            </div>
          ) : (
            <SectorMatrix
              sectors={sectors.data ?? []}
              cells={matrix.data ?? []}
              entities={entities.data ?? []}
              snapshot={snapshot}
              onCellClick={(sectorId, entityId) =>
                navigate(buildPath('/assets', { snapshot, sector: sectorId, entity: entityId, page: undefined }))
              }
            />
          )}

          <section className="space-y-3">
            <div>
              <h2 className="text-h2 text-text-1">外部衍生模型抽样</h2>
              <div className="text-small text-text-3">
                这一组数字来自外部开发者基于浙江主体基座的衍生模型，不是省内自产模型，
                因此单独成图、不与上方赛道共用坐标轴。
              </div>
            </div>
            {derivatives.isLoading ? (
              <div className="card p-4"><Skeleton rows={4} /></div>
            ) : derivatives.error ? (
              <div className="card p-4 text-small text-text-3">本期未采集</div>
            ) : derivatives.data ? (
              <DerivativeBars data={derivatives.data} snapshot={snapshot} />
            ) : null}
          </section>

          <section className="card p-4">
            <h2 className="text-h2 text-text-1 mb-2">赛道分项表</h2>
            <DataTable
              data={sectors.data ?? []}
              columns={columns}
              rowKey={(r) => r.sector_id}
              onExport={(rows) =>
                downloadCsv(
                  `sectors_${snapshot}`,
                  ['赛道', '分层', '产业群', '主赛道模型数', '含副赛道模型数', '涉及主体数', '供给密度', '宽松协议占比', '国产芯片占比', '安全格式占比', '样本不足', '供给缺口', '缺口依据'],
                  rows.map((r) => [
                    r.display_name,
                    r.layer === 'foundation'
                      ? '通用基座'
                      : r.layer === 'midstream'
                        ? '通用能力组件'
                        : r.layer === 'unclassified'
                          ? '未细分'
                          : '415X 垂直赛道',
                    r.cluster_4 ?? '',
                    r.n_primary ?? '',
                    r.n_multi ?? '',
                    r.n_entities ?? '',
                    r.supply_density ?? '',
                    r.permissive_share ?? '',
                    r.chip_share ?? '',
                    r.safetensors_share ?? '',
                    r.low_sample ? '是' : '否',
                    r.gap_flag ? '是' : '否',
                    r.gap_reason ?? '',
                  ]),
                )
              }
            />
          </section>
        </>
      )}

      <div className="text-small text-text-3 border-t border-line-subtle pt-2">{zh.notes.sectorBottom}</div>
    </div>
  )
}

