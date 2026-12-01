import { useMemo, useState } from 'react'
import type { ColumnDef, SortingState, Updater } from '@tanstack/react-table'
import { Copy, ExternalLink } from 'lucide-react'
import { useSnapshot } from '../components/SnapshotContext'
import { useAssets, useEntities, useSectors } from '../api/hooks'
import { PageHeader, FilterBar, FilterItem } from '../components/PageHeader'
import { ErrorState, EmptyState, Skeleton } from '../components/states'
import { DataTable } from '../components/DataTable'
import { Drawer } from '../components/Drawer'
import { NoticeBar } from '../components/DataNote'
import { PlatformTag, SectorDot, ReviewTag, QualityFlag } from '../components/tags'
import { buildSectorColorMap } from '../theme/sectorColor'
import { fmtBig, fmtDate, fmtInt, fmtLicenseClass, fmtScore, NOT_APPLICABLE } from '../lib/format'
import { copyText } from '../lib/export'
import { useUrlParams } from '../lib/url'
import { zh } from '../locales/zh'
import type { AssetRow } from '../api/types'

type Aug = AssetRow & { indent: boolean }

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

function applicable(v: number | null, applies: boolean) {
  if (!applies) return <span className="text-small text-text-3">{NOT_APPLICABLE}</span>
  if (v === null || v === undefined) return <span className="text-text-3">—</span>
  return fmtInt(v)
}

export function Assets() {
  const { snapshot, meta } = useSnapshot()
  const { get, set } = useUrlParams()
  const entities = useEntities(snapshot)
  const sectors = useSectors(snapshot)

  const page = Number(get('page', '1')) || 1
  const query = {
    q: get('q') || undefined,
    entity: get('entity') || undefined,
    sector: get('sector') || undefined,
    platform: get('platform') || undefined,
    type: get('type') || undefined,
    review: get('review') || undefined,
    page,
    page_size: 50,
  }
  const assets = useAssets(snapshot, query)
  const sorting = parseSort(get('sort'))

  const [search, setSearch] = useState(get('q'))
  const [selected, setSelected] = useState<AssetRow | null>(null)
  const [copied, setCopied] = useState(false)

  const colorMap = useMemo(() => buildSectorColorMap(sectors.data ?? []), [sectors.data])
  const sectorName = useMemo(
    () => new Map((sectors.data ?? []).map((s) => [s.sector_id, s])),
    [sectors.data],
  )

  const rows: Aug[] = useMemo(() => {
    const seen = new Set<string>()
    return (assets.data?.rows ?? []).map((r) => {
      const key = r.canonical_id ?? `${r.platform}:${r.asset_id}`
      const indent = seen.has(key)
      seen.add(key)
      return { ...r, asset_id: r.asset_id.replace(/^space:/, ''), indent }
    })
  }, [assets.data])

  const columns = useMemo<ColumnDef<Aug, unknown>[]>(
    () => [
      {
        id: 'asset_id',
        header: '名称',
        accessorKey: 'asset_id',
        cell: ({ row }) => (
          <span className="mono text-small inline-flex items-center gap-1">
            {row.original.indent && <span className="text-text-3">↳</span>}
            {row.original.asset_id}
            {row.original.variant_of && (
              <span className="text-text-3" title={`变体：${row.original.variant_of}`}>
                变体
              </span>
            )}
          </span>
        ),
      },
      { id: 'entity_name', header: '主体', accessorKey: 'entity_name' },
      { id: 'asset_type', header: '类型', accessorKey: 'asset_type',
        cell: ({ row }) => (
          <span>{row.original.asset_type === 'space' ? '创空间' : row.original.asset_type}</span>
        ),
      },
      {
        id: 'sector',
        header: '赛道',
        accessorFn: (r) => sectorName.get(r.sector_id ?? '')?.display_name ?? '未分类',
        cell: ({ row }) => {
          const s = sectorName.get(row.original.sector_id ?? '')
          if (!s) return <span className="text-small text-text-3">未分类</span>
          const entry = colorMap.get(s.sector_id)
          return (
            <span className="inline-flex items-center gap-1">
              <SectorDot name={s.display_name} token={entry?.token} hatch={entry?.hatch} />
              <ReviewTag status={row.original.review_status} />
            </span>
          )
        },
      },
      {
        id: 'platform',
        header: '平台',
        accessorKey: 'platform',
        cell: ({ row }) => <PlatformTag platform={row.original.platform} />,
      },
      {
        id: 'license_class',
        header: '协议类别',
        accessorFn: (r) => fmtLicenseClass(r.license_class),
      },
      {
        id: 'downloads',
        header: '下载量（按平台口径）',
        accessorFn: (r) => r.downloads ?? -1,
        cell: ({ row }) => (
          <span className="num" title={`${row.original.downloads ?? '—'}｜${row.original.downloads_window ?? '口径未知'}`}>
            {fmtBig(row.original.downloads)}
          </span>
        ),
        meta: { num: true },
      },
      {
        id: 'pct_downloads',
        header: '下载分位',
        accessorFn: (r) => r.pct_downloads ?? -1,
        cell: ({ row }) => (row.original.pct_downloads === null ? '—' : fmtScore(row.original.pct_downloads)),
        meta: { num: true },
      },
      {
        id: 'likes',
        header: '点赞',
        accessorFn: (r) => r.likes ?? -1,
        cell: ({ row }) => <span className="num">{fmtBig(row.original.likes)}</span>,
        meta: { num: true },
      },
      {
        id: 'derivative_count',
        header: '衍生数',
        accessorFn: (r) => r.derivative_count ?? -1,
        cell: ({ row }) => fmtInt(row.original.derivative_count),
        meta: { num: true },
      },
      {
        id: 'backends_final',
        header: '部署后端数',
        accessorFn: (r) => r.backends_final ?? -1,
        cell: ({ row }) => applicable(row.original.backends_final, row.original.asset_type === 'model'),
        meta: { num: true },
      },
      {
        id: 'updated_at',
        header: '更新时间',
        accessorFn: (r) => r.updated_at,
        cell: ({ row }) => fmtDate(row.original.updated_at),
      },
      {
        id: 'quality_flag',
        header: '质量标记',
        enableSorting: false,
        cell: ({ row }) => <QualityFlag flag={row.original.quality_flag} />,
      },
    ],
    [colorMap, sectorName],
  )

  const onSortingChange = (updater: Updater<SortingState>) => {
    const next = typeof updater === 'function' ? updater(sorting) : updater
    set({ sort: next.map((s) => `${s.id}:${s.desc ? 'desc' : 'asc'}`).join(',') })
  }

  const pending = meta?.n_pending_sectors ?? 0
  const selSector = selected ? sectorName.get(selected.sector_id ?? '') : undefined

  const platformLink = (r: AssetRow) => {
    if (r.platform === 'modelscope')
      return r.asset_type === 'space'
        ? `https://modelscope.cn/studios/${r.asset_id.replace(/^space:/, '')}`
        : `https://modelscope.cn/models/${r.asset_id}`
    if (r.platform === 'huggingface')
      return r.asset_type === 'dataset'
        ? `https://huggingface.co/datasets/${r.asset_id}`
        : `https://huggingface.co/${r.asset_id}`
    if (r.platform === 'github') return `https://github.com/${r.asset_id}`
    return null
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="资产明细"
        subtitle="每个平台一行，同一资产用缩进表示；不提供跨平台合并数值"
      />
      {pending > 0 && <NoticeBar tone="warn">{zh.notes.pendingSectors(pending)}</NoticeBar>}

      <FilterBar>
        <form
          className="inline-flex items-center gap-1"
          onSubmit={(e) => {
            e.preventDefault()
            set({ q: search || null, page: null })
          }}
        >
          <input
            className="input w-[200px]"
            placeholder="搜索名称或 ID"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button type="submit" className="btn">
            搜索
          </button>
        </form>
        <FilterItem label="主体">
          <select
            className="select"
            value={query.entity ?? ''}
            onChange={(e) => set({ entity: e.target.value || null, page: null })}
          >
            <option value="">全部</option>
            {(entities.data ?? []).map((e) => (
              <option key={e.entity_id} value={e.entity_id}>
                {e.entity_name}
              </option>
            ))}
          </select>
        </FilterItem>
        <FilterItem label="赛道">
          <select
            className="select"
            value={query.sector ?? ''}
            onChange={(e) => set({ sector: e.target.value || null, page: null })}
          >
            <option value="">全部</option>
            {(sectors.data ?? []).map((s) => (
              <option key={s.sector_id} value={s.sector_id}>
                {s.display_name}
              </option>
            ))}
          </select>
        </FilterItem>
        <FilterItem label="平台">
          <select
            className="select"
            value={query.platform ?? ''}
            onChange={(e) => set({ platform: e.target.value || null, page: null })}
          >
            <option value="">全部</option>
            <option value="modelscope">魔搭</option>
            <option value="huggingface">Hugging Face</option>
            <option value="github">GitHub</option>
          </select>
        </FilterItem>
        <FilterItem label="类型">
          <select
            className="select"
            value={query.type ?? ''}
            onChange={(e) => set({ type: e.target.value || null, page: null })}
          >
            <option value="">全部</option>
            <option value="model">模型</option>
            <option value="dataset">数据集</option>
            <option value="space">创空间</option>
            <option value="repo">仓库</option>
          </select>
        </FilterItem>
        <FilterItem label="赛道确认">
          <select
            className="select"
            value={query.review ?? ''}
            onChange={(e) => set({ review: e.target.value || null, page: null })}
          >
            <option value="">全部</option>
            <option value="auto">自动</option>
            <option value="confirmed">已确认</option>
            <option value="pending">待确认</option>
          </select>
        </FilterItem>
        <button
          type="button"
          className="btn ml-auto"
          onClick={() => {
            setSearch('')
            set({
              q: null,
              entity: null,
              sector: null,
              platform: null,
              type: null,
              review: null,
              page: null,
              sort: null,
            })
          }}
        >
          {zh.common.clearFilters}
        </button>
      </FilterBar>

      {assets.isLoading ? (
        <div className="card p-4">
          <Skeleton rows={8} />
        </div>
      ) : assets.error ? (
        <div className="card p-4">
          <ErrorState error={assets.error} onRetry={() => assets.refetch()} />
        </div>
      ) : (
        <>
          {rows.length === 0 ? (
            <div className="card p-4">
              <EmptyState action={<button type="button" className="btn" onClick={() => set({ q: null, entity: null, sector: null, platform: null, type: null, review: null, page: null })}>{zh.common.clearFilters}</button>} />
            </div>
          ) : (
            <div className="card p-4">
              <DataTable
                data={rows}
                columns={columns}
                rowKey={(r) => `${r.platform}-${r.asset_id}-${r.indent}`}
                manualPagination
                total={assets.data?.total ?? 0}
                page={page}
                pageSize={50}
                onPageChange={(p) => set({ page: p === 1 ? null : p })}
                sorting={sorting}
                onSortingChange={onSortingChange}
                onRowClick={(r) => {
                  setSelected(r)
                  setCopied(false)
                }}
              />
              <div className="text-small text-text-3 mt-2">
                下载量列按所选平台各自口径显示，任何位置都不跨平台相加。
              </div>
            </div>
          )}
        </>
      )}

      <Drawer open={selected !== null} onClose={() => setSelected(null)} title={selected?.asset_id ?? ''}>
        {selected && (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="mono text-small">{selected.asset_id}</span>
              <button
                type="button"
                className="btn"
                onClick={async () => {
                  const ok = await copyText(selected.asset_id)
                  setCopied(ok)
                }}
              >
                <Copy size={12} aria-hidden /> {copied ? zh.common.copied : zh.common.copy}
              </button>
            </div>
            <div className="text-small text-text-2">
              {selected.entity_name ?? selected.entity_id} · {selected.asset_type} ·{' '}
              <PlatformTag platform={selected.platform} />
            </div>

            <div className="border-t border-line-subtle pt-2">
              <div className="text-small text-text-3 mb-1">赛道</div>
              {selSector ? (
                <div className="flex items-center gap-2 text-small">
                  <SectorDot
                    name={selSector.display_name}
                    token={colorMap.get(selSector.sector_id)?.token}
                    hatch={colorMap.get(selSector.sector_id)?.hatch}
                  />
                  <ReviewTag status={selected.review_status} />
                </div>
              ) : (
                <div className="text-small text-text-3">未分类</div>
              )}
              <div className="text-small text-text-3 mt-1">
                命中依据：{selected.rule_hit ?? '—'}
              </div>
            </div>

            <div className="border-t border-line-subtle pt-2">
              <div className="text-small text-text-3 mb-1">分项</div>
              <dl className="grid grid-cols-[140px_1fr] gap-y-1 text-small">
                <dt className="text-text-3">协议类别</dt>
                <dd>{fmtLicenseClass(selected.license_class)}</dd>
                <dt className="text-text-3">是否变体</dt>
                <dd>{selected.variant_of ? `是（${selected.variant_of}）` : '否'}</dd>
                <dt className="text-text-3">部署后端数</dt>
                <dd>{applicable(selected.backends_final, selected.asset_type === 'model')}</dd>
                <dt className="text-text-3">国产芯片提及</dt>
                <dd>{selected.chip_hit === null ? '—' : selected.chip_hit ? '是' : '否'}</dd>
                <dt className="text-text-3">工具调用提及</dt>
                <dd>{selected.tool_calling_hit === null ? '—' : selected.tool_calling_hit ? '是' : '否'}</dd>
                <dt className="text-text-3">safetensors</dt>
                <dd>{selected.has_safetensors === null ? '—' : selected.has_safetensors ? '是' : '否'}</dd>
                <dt className="text-text-3">衍生模型数</dt>
                <dd>{fmtInt(selected.derivative_count)}</dd>
                <dt className="text-text-3">下载分位 / 点赞分位</dt>
                <dd>
                  {selected.pct_downloads === null ? '—' : fmtScore(selected.pct_downloads)} /{' '}
                  {selected.pct_likes === null ? '—' : fmtScore(selected.pct_likes)}
                </dd>
              </dl>
            </div>

            <div className="border-t border-line-subtle pt-2">
              <div className="text-small text-text-3 mb-1">各平台数值（各带口径）</div>
              <table className="table-base">
                <thead>
                  <tr>
                    <th>平台</th>
                    <th className="num">下载量</th>
                    <th>口径</th>
                    <th className="num">点赞</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>
                      <PlatformTag platform={selected.platform} />
                    </td>
                    <td className="num">{fmtBig(selected.downloads)}</td>
                    <td>{selected.downloads_window ?? '—'}</td>
                    <td className="num">{fmtBig(selected.likes)}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="border-t border-line-subtle pt-2 text-small text-text-3">
              接口未返回 README 摘要与原始记录路径，这两段暂不展示。
            </div>

            <div className="flex items-center gap-2 pt-1">
              {platformLink(selected) && (
                <a className="btn" href={platformLink(selected)!} target="_blank" rel="noreferrer">
                  <ExternalLink size={12} aria-hidden /> 在平台上打开
                </a>
              )}
            </div>
          </div>
        )}
      </Drawer>
    </div>
  )
}
