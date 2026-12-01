import { useMemo } from 'react'
import { useParams, Link } from 'react-router-dom'
import type { ColumnDef } from '@tanstack/react-table'
import { useSnapshot } from '../components/SnapshotContext'
import { useEntityDetail, useManifest } from '../api/hooks'
import { PageHeader } from '../components/PageHeader'
import { ErrorState, Skeleton } from '../components/states'
import { NoticeBar } from '../components/DataNote'
import { DataTable } from '../components/DataTable'
import { ScoreCell } from '../components/ScoreCell'
import { PlatformTag, StatusTag, ScaleTag } from '../components/tags'
import { ProvenancePopover } from '../components/ProvenancePopover'
import { fmtBig, fmtDate, fmtInt, fmtLicenseClass, fmtScore } from '../lib/format'
import { downloadCsv } from '../lib/export'
import { buildPath, useUrlParams } from '../lib/url'
import { zh } from '../locales/zh'
import type { AssetRow, MetricEntityRow, RepoHealthRow } from '../api/types'

const DIMS = ['产业链自主可控', '技术创新能力', '创新生态成熟度']

// 研究边界内 15 项指标（5 直测 + 10 代理），边界外 9 项不在主体详情展示
const IN_SCOPE = new Set([3, 5, 7, 10, 12, 13, 15, 16, 17, 18, 19, 21, 22, 23, 24])

const TABS = [
  { key: 'metrics', label: zh.entity.tabs.metrics },
  { key: 'assets', label: zh.entity.tabs.assets },
  { key: 'repos', label: zh.entity.tabs.repos },
  { key: 'benchmarks', label: '榜单成绩' },
  { key: 'derivatives', label: '衍生模型' },
  { key: 'mirrors', label: '国内平台镜像' },
  { key: 'filings', label: '备案记录' },
] as const

export function EntityDetail() {
  const { entityId } = useParams<{ entityId: string }>()
  const { snapshot } = useSnapshot()
  const { get, set } = useUrlParams()
  const detail = useEntityDetail(entityId, snapshot)
  const manifest = useManifest(snapshot)
  const tab = get('tab', 'metrics')

  const data = detail.data

  const usedByDim = useMemo(() => {
    const map: Record<string, MetricEntityRow[]> = {}
    for (const m of data?.metrics24 ?? []) {
      if (m.status === 'scored' || m.status === 'proxy') {
        ;(map[m.dim1] ||= []).push(m)
      }
    }
    return map
  }, [data])

  const metricColumns = useMemo<ColumnDef<MetricEntityRow, unknown>[]>(
    () => [
      { id: 'metric_no', header: '序号', accessorKey: 'metric_no', meta: { num: true } },
      {
        id: 'name',
        header: '指标',
        accessorKey: 'name',
        cell: ({ row }) => (
          <span>
            {row.original.name}
            {row.original.status === 'proxy' && (
              <span className="text-small text-text-3 ml-1">（代理）</span>
            )}
          </span>
        ),
      },
      { id: 'attr', header: '原文属性', accessorKey: 'attr' },
      {
        id: 'status',
        header: '状态',
        accessorKey: 'status',
        cell: ({ row }) => (row.original.status ? <StatusTag status={row.original.status} /> : '—'),
      },
      {
        id: 'scale',
        header: '标度',
        accessorFn: (r) => r.scale,
        cell: ({ row }) => <ScaleTag scale={row.original.scale} />,
      },
      {
        id: 'raw_value',
        header: '原始值',
        accessorFn: (r) => r.raw_value ?? -1,
        cell: ({ row }) => (
          <span className="num" title={String(row.original.raw_value ?? '')}>
            {row.original.raw_value === null || row.original.raw_value === undefined
              ? '—'
              : fmtBig(row.original.raw_value)}
          </span>
        ),
        meta: { num: true },
      },
      {
        id: 'score',
        header: '得分',
        accessorFn: (r) => r.score ?? -1,
        cell: ({ row }) =>
          row.original.status === 'external' || row.original.status === 'manual' ? (
            <span className="text-small text-text-3">{zh.common.notInDimScore}</span>
          ) : (
            <ScoreCell
              snapshot={snapshot}
              entityId={entityId}
              metricNo={row.original.metric_no}
              score={row.original.score}
              nUsed={row.original.n_applicable}
              nTotal={row.original.n_applicable}
              compact
              label={`${row.original.name}（${row.original.dim1}）`}
              definition={row.original.definition}
            />
          ),
        meta: { num: true },
      },
    ],
    [snapshot, entityId],
  )

  const assetColumns = useMemo<ColumnDef<AssetRow, unknown>[]>(
    () => [
      {
        id: 'asset_id',
        header: '名称',
        accessorKey: 'asset_id',
        cell: ({ row }) => <span className="mono text-small">{row.original.asset_id}</span>,
      },
      { id: 'asset_type', header: '类型', accessorKey: 'asset_type' },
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
        header: '下载量（平台口径）',
        accessorFn: (r) => r.downloads ?? -1,
        cell: ({ row }) => (
          <span className="num" title={`${row.original.downloads ?? '—'}（${row.original.downloads_window ?? '口径未知'}）`}>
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
        id: 'updated_at',
        header: '更新时间',
        accessorFn: (r) => r.updated_at,
        cell: ({ row }) => fmtDate(row.original.updated_at),
      },
    ],
    [],
  )

  const repoColumns = useMemo<ColumnDef<RepoHealthRow, unknown>[]>(
    () => [
      { id: 'repo', header: '仓库', accessorKey: 'repo', cell: ({ row }) => <span className="mono text-small">{row.original.repo}</span> },
      {
        id: 'openrank_latest',
        header: 'OpenRank（最新）',
        accessorFn: (r) => r.openrank_latest ?? -1,
        cell: ({ row }) => (row.original.openrank_latest === null ? '—' : fmtScore(row.original.openrank_latest)),
        meta: { num: true },
      },
      { id: 'activity_latest', header: 'Activity', accessorFn: (r) => r.activity_latest ?? -1, cell: ({ row }) => (row.original.activity_latest === null ? '—' : fmtScore(row.original.activity_latest)), meta: { num: true } },
      { id: 'contributors_3m', header: '近 3 月贡献者', accessorFn: (r) => r.contributors_3m ?? -1, cell: ({ row }) => fmtInt(row.original.contributors_3m), meta: { num: true } },
      { id: 'stars', header: 'Star', accessorFn: (r) => r.stars ?? -1, cell: ({ row }) => fmtBig(row.original.stars), meta: { num: true } },
      { id: 'last_push', header: '最近推送', accessorFn: (r) => r.last_push, cell: ({ row }) => fmtDate(row.original.last_push) },
      {
        id: 'od_status',
        header: 'OpenDigger',
        accessorKey: 'od_status',
        cell: ({ row }) =>
          row.original.od_status === 'not_found' ? (
            <span className="text-small text-warn-fg">未收录</span>
          ) : (
            (row.original.od_status ?? '—')
          ),
      },
    ],
    [],
  )

  if (detail.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton rows={4} />
        <div className="card p-4">
          <Skeleton rows={6} />
        </div>
      </div>
    )
  }
  if (detail.error) {
    return (
      <div className="card p-4">
        <ErrorState error={detail.error} onRetry={() => detail.refetch()} />
      </div>
    )
  }
  if (!data) return null

  const e = data.entity
  const effectiveTab = tab
  const tabs = TABS
  const missingModules = ['benchmarks', 'derivatives', 'mirrors', 'filings'].filter(
    (m) => manifest.data?.modules?.[m] === false,
  )

  return (
    <div className="space-y-4">
      <PageHeader
        title={e.entity_name}
        subtitle={
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span>所属集群：{e.cluster_4 ?? '—'} / {e.cluster_15 ?? '—'}</span>
            <span>备案号：{e.filing_no ?? '—'}</span>
            <span className="inline-flex items-center gap-1">
              平台账号：
              {data.accounts.length === 0 && '—'}
              {data.accounts.map((a) => (
                <span key={`${a.platform}-${a.account_id}`} className="inline-flex items-center gap-1">
                  <PlatformTag platform={a.platform} />
                  <span className="mono">{a.account_id}</span>
                  {a.evidence_url ? (
                    <a href={a.evidence_url} target="_blank" rel="noreferrer" title={`${a.status} / ${a.evidence_type ?? ''}`}>
                      证据
                    </a>
                  ) : (
                    <span className="text-text-3">{a.status}</span>
                  )}
                </span>
              ))}
            </span>
          </span>
        }
        actions={
          <Link className="btn" to={buildPath('/entities', { snapshot })}>
            返回主体对比
          </Link>
        }
      />

      {missingModules.length > 0 && (
        <NoticeBar tone="info">
          本期未采集：{missingModules.map((m) => ({
            benchmarks: '榜单成绩',
            derivatives: '衍生模型',
            mirrors: '国内平台镜像',
            filings: '备案记录',
          }[m])).join('、')}
        </NoticeBar>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {DIMS.map((dim) => {
            const s = data.scores.find((x) => x.dim1 === dim)
            const used = usedByDim[dim] ?? []
            return (
              <div key={dim} className="card p-4">
                <div className="text-small text-text-3">{dim}</div>
                <div className="flex items-end gap-2 mt-1">
                  {s && s.score !== null ? (
                    <>
                      <span className="text-display text-text-1">{fmtScore(s.score)}</span>
                      <span className="text-small text-text-3 mb-1">
                        {s.n_used ?? '—'}/{s.n_total ?? '—'} 项
                      </span>
                    </>
                  ) : (
                    <span className="text-body text-text-3">{zh.common.unavailable}</span>
                  )}
                </div>
                <div className="mt-2 text-small text-text-3">
                  所用指标：
                  {used.length > 0 ? (
                    <ProvenancePopover
                      title={`${e.entity_name} · ${dim}`}
                      fallback={{
                        definition: `${dim}维度得分为该维度下直测与代理指标得分的算术平均。`,
                        raw: '维度得分为汇总值。',
                        refText: `使用 ${s?.n_used ?? 0} / ${s?.n_total ?? 0} 项指标`,
                        fields: used.map((m) => `#${m.metric_no} ${m.name}`).join('；'),
                      }}
                    >
                      <button type="button" className="underline decoration-dotted">
                        {used.map((m) => m.name).join('、') || '—'}
                      </button>
                    </ProvenancePopover>
                  ) : (
                    '—'
                  )}
                </div>
              </div>
            )
          })}
        </div>

      <div className="flex items-center gap-1 border-b border-line-subtle no-print">
        {tabs.map((t) => (
          <button
            key={t.key}
            type="button"
            className={
              'px-3 h-9 text-body border-b-2 ' +
              (effectiveTab === t.key ? 'border-accent text-accent' : 'border-transparent text-text-2')
            }
            onClick={() => set({ tab: t.key })}
          >
            {t.label}
          </button>
        ))}
      </div>

      {effectiveTab === 'metrics' && (
        <section className="card p-4">
          <DataTable
            data={data.metrics24.filter((m) => IN_SCOPE.has(m.metric_no))}
            columns={metricColumns}
            rowKey={(r) => String(r.metric_no)}
            onExport={(rows) =>
              downloadCsv(
                `metrics_${e.entity_id}_${snapshot}`,
                ['序号', '指标', '维度', '原文属性', '状态', '标度', '原始值', '得分', '备注'],
                rows.map((r) => [
                  r.metric_no,
                  r.name,
                  r.dim1,
                  r.attr ?? '',
                  r.status ?? '',
                  r.scale ?? '',
                  r.raw_value ?? '',
                  r.score ?? '',
                  r.note ?? '',
                ]),
              )
            }
          />
          <div className="text-small text-text-3 mt-2">
            指标 7 与 19 数据来源相近，高度相关，分属不同维度，各算各的。研究边界外 9 项见「24 项指标」页末说明。
          </div>
        </section>
      )}

      {effectiveTab === 'assets' && (
        <section className="card p-4">
          <DataTable
            data={data.assets}
            columns={assetColumns}
            rowKey={(r) => `${r.platform}-${r.asset_id}`}
            onExport={(rows) =>
              downloadCsv(
                `assets_${e.entity_id}_${snapshot}`,
                ['名称', '平台', '类型', '协议类别', '下载量', '下载口径', '下载分位', '点赞', '更新时间'],
                rows.map((r) => [r.asset_id, r.platform, r.asset_type, r.license_class ?? '', r.downloads ?? '', r.downloads_window ?? '', r.pct_downloads ?? '', r.likes ?? '', r.updated_at ?? '']),
              )
            }
          />
        </section>
      )}

      {effectiveTab === 'repos' && (
        <section className="card p-4">
          <div className="text-small text-text-3 mb-2">
            接口仅返回 OpenRank 最新值，未提供月度序列，因此不画月度折线；OpenDigger 未收录的仓库在状态列标明。
          </div>
          <DataTable
            data={data.repo_health}
            columns={repoColumns}
            rowKey={(r) => r.repo}
            onExport={(rows) =>
              downloadCsv(
                `repos_${e.entity_id}_${snapshot}`,
                ['仓库', 'OpenRank', 'Activity', '贡献者', 'Star', '最近推送', 'OpenDigger 状态'],
                rows.map((r) => [r.repo, r.openrank_latest ?? '', r.activity_latest ?? '', r.contributors_3m ?? '', r.stars ?? '', r.last_push ?? '', r.od_status ?? '']),
              )
            }
          />
        </section>
      )}

      {effectiveTab === 'benchmarks' && (
        <section className="card p-4">
          <div className="text-small text-text-3 mb-2">
            OpenCompass 公开榜单，单一来源；只作参考，不计入维度得分。
          </div>
          <table className="table-base">
            <thead>
              <tr>
                <th>指标</th>
                <th>模型</th>
                <th className="num">得分</th>
                <th>评测日期</th>
                <th>榜单</th>
                <th>来源</th>
              </tr>
            </thead>
            <tbody>
              {(data.benchmarks ?? []).filter((r) => r.is_primary).length === 0 && (
                <tr>
                  <td colSpan={6} className="text-small text-text-3">榜单未收录</td>
                </tr>
              )}
              {(data.benchmarks ?? [])
                .filter((r) => r.is_primary)
                .map((r, i) => (
                  <tr key={i}>
                    <td>指标 {String(r.metric_no)}</td>
                    <td>{String(r.model_name ?? '—')}</td>
                    <td className="num">{r.score === null || r.score === undefined ? '—' : Number(r.score).toFixed(2)}</td>
                    <td>{String(r.eval_date ?? '—')}</td>
                    <td className="text-small text-text-3">{String(r.leaderboard ?? '—')}</td>
                    <td>
                      {r.source_url ? (
                        <a href={String(r.source_url)} target="_blank" rel="noreferrer">原始链接</a>
                      ) : '—'}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </section>
      )}

      {effectiveTab === 'derivatives' && (
        <section className="card p-4 space-y-3">
          <div className="text-small text-text-3">
            外部开发者基于该主体基座的衍生模型抽样；每个基座按下载量取前 200 条，量化版不进入行业分布。
          </div>
          <table className="table-base">
            <thead>
              <tr>
                <th>基座</th>
                <th className="num">衍生数</th>
                <th className="num">其中量化</th>
                <th>是否触及 200 条上限</th>
              </tr>
            </thead>
            <tbody>
              {(data.derivatives ?? []).length === 0 && (
                <tr><td colSpan={4} className="text-small text-text-3">本期未采集</td></tr>
              )}
              {(data.derivatives ?? []).map((r) => (
                <tr key={r.base_model}>
                  <td className="mono text-small">{r.base_model}</td>
                  <td className="num">{fmtInt(r.n)}</td>
                  <td className="num">{fmtInt(r.n_quantized)}</td>
                  <td>{r.capped ? '是' : '否'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="text-small text-text-3">下载量最高的衍生模型（前 100 条）：</div>
          <div className="overflow-auto max-h-[380px]">
            <table className="table-base">
              <thead>
                <tr>
                  <th>衍生模型</th>
                  <th>基座</th>
                  <th>类型</th>
                  <th>行业</th>
                  <th className="num">下载量</th>
                  <th>链接</th>
                </tr>
              </thead>
              <tbody>
                {(data.derivative_rows ?? []).map((r) => (
                  <tr key={r.derivative_id}>
                    <td className="mono text-small">{r.name ?? r.derivative_id}</td>
                    <td className="text-small text-text-3">{r.base_model}</td>
                    <td>{r.derivative_type ?? '—'}</td>
                    <td>{r.sector ?? '—'}</td>
                    <td className="num">{fmtBig(r.downloads)}</td>
                    <td>{r.source_url ? <a href={r.source_url} target="_blank" rel="noreferrer">HF</a> : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {effectiveTab === 'mirrors' && (
        <section className="card p-4">
          <div className="text-small text-text-3 mb-2">
            Gitee 官方组织仓库，仅作国内平台镜像参照；不计入仓库总数，不计算 OpenRank。
          </div>
          <table className="table-base">
            <thead>
              <tr>
                <th>组织</th>
                <th>仓库</th>
                <th>GitHub 镜像</th>
                <th>AI 相关</th>
                <th className="num">Star</th>
                <th>证据</th>
              </tr>
            </thead>
            <tbody>
              {(data.mirrors ?? []).length === 0 && (
                <tr><td colSpan={6} className="text-small text-text-3">未找到带证据的官方组织</td></tr>
              )}
              {(data.mirrors ?? []).map((r) => (
                <tr key={`${r.org}/${r.repo}`}>
                  <td>{r.org}</td>
                  <td className="mono text-small">{r.repo}</td>
                  <td>{r.is_github_mirror ? '是' : '否'}</td>
                  <td>{r.is_ai_related ? '是' : '否'}</td>
                  <td className="num">{fmtBig(r.stars)}</td>
                  <td>{r.evidence_url ? <a href={r.evidence_url} target="_blank" rel="noreferrer">打开</a> : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {effectiveTab === 'filings' && (
        <section className="card p-4">
          <div className="text-small text-text-3 mb-2">
            浙江省网信办生成式 AI 备案/登记公告；只作公开来源参照，不计入维度得分。
          </div>
          <table className="table-base">
            <thead>
              <tr>
                <th>年份</th>
                <th>城市</th>
                <th>类型</th>
                <th>单位</th>
                <th>名称</th>
                <th>公告</th>
              </tr>
            </thead>
            <tbody>
              {(data.filings ?? []).length === 0 && (
                <tr><td colSpan={6} className="text-small text-text-3">未在浙江清单中匹配到</td></tr>
              )}
              {(data.filings ?? []).map((r, i) => (
                <tr key={i}>
                  <td className="num">{r.year ?? '—'}</td>
                  <td>{r.city ?? '—'}</td>
                  <td>{r.record_type ?? '—'}</td>
                  <td className="text-small">{r.unit_name ?? '—'}</td>
                  <td>{r.record_name ?? '—'}</td>
                  <td>{r.announcement_url ? <a href={r.announcement_url} target="_blank" rel="noreferrer">公告</a> : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

    </div>
  )
}
