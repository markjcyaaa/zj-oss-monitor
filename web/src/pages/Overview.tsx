import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { useSnapshot } from '../components/SnapshotContext'
import { useEntities, useFilings, useOverview, useQuality, useSectors } from '../api/hooks'
import { PageHeader } from '../components/PageHeader'
import { StatCard } from '../components/StatCard'
import { DataNote } from '../components/DataNote'
import { ErrorState, EmptyState, Skeleton, SkeletonCards } from '../components/states'
import { ScoreCell } from '../components/ScoreCell'
import { SectorBars } from '../charts/SectorBars'
import { FilingsOverview } from '../charts/FilingsOverview'
import { buildSectorColorMap } from '../theme/sectorColor'
import { fmtBig, fmtInt } from '../lib/format'
import { buildPath } from '../lib/url'
import { zh } from '../locales/zh'
import type { MetricStatus } from '../api/types'

function MetricStatusCard({ counts }: { counts: Partial<Record<MetricStatus, number>> }) {
  const order: MetricStatus[] = ['scored', 'proxy', 'missing']
  return (
    <div className="flex flex-col gap-0.5 text-small">
      {order.map((s) => (
        <div key={s} className="flex items-center justify-between gap-2">
          <span className="text-text-3">{zh.status[s]}</span>
          <span className="num text-text-1">{fmtInt(counts[s] ?? 0)} 格</span>
        </div>
      ))}
      <div className="flex items-center justify-between gap-2 pt-0.5 border-t border-line-subtle">
        <span className="text-text-3">研究边界外</span>
        <span className="num text-text-3">9 项</span>
      </div>
    </div>
  )
}

export function Overview() {
  const { snapshot } = useSnapshot()
  const overview = useOverview(snapshot)
  const sectors = useSectors(snapshot)
  const entities = useEntities(snapshot)
  const quality = useQuality(snapshot)
  const filings = useFilings(snapshot)

  const colorMap = useMemo(() => buildSectorColorMap(sectors.data ?? []), [sectors.data])

  const alerts = useMemo(() => {
    const list: string[] = []
    for (const s of sectors.data ?? []) {
      if (s.gap_flag) list.push(`${s.display_name}：供给缺口`)
      else if (s.low_sample) list.push(`${s.display_name}：样本不足`)
    }
    return list
  }, [sectors.data])

  const failed = quality.data?.data.failures?.length ?? 0
  const truncated = quality.data?.data.truncated_accounts?.length ?? 0
  const pending = quality.data?.data.n_pending_sectors ?? 0

  const ov = overview.data?.data

  return (
    <div className="space-y-4">
      <PageHeader title="总览" subtitle="断面口径与采集时间见数据质量页" />
      {overview.data?.data_note && <DataNote note={overview.data.data_note} />}

      {overview.isLoading ? (
        <SkeletonCards />
      ) : overview.error ? (
        <div className="card p-4">
          <ErrorState error={overview.error} onRetry={() => overview.refetch()} />
        </div>
      ) : ov ? (
        <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
          <StatCard
            title="纳入主体数"
            value={fmtInt(ov.n_entities)}
            hint="均为经核验的开源直测主体"
          />
          <StatCard title="开源模型数" value={fmtInt(ov.n_models)} hint="去重，不含变体" />
          <StatCard title="开源数据集数" value={fmtInt(ov.n_datasets)} hint="去重" />
          <StatCard
            title="魔搭创空间数"
            value={fmtInt(ov.n_spaces_ms ?? ov.n_spaces ?? 0)}
            hint={
              ov.n_spaces_ms_records && ov.n_spaces_ms_records !== ov.n_spaces_ms
                ? `${ov.n_spaces_ms_records} 条采集记录，按空间 ID 去重后 ${ov.n_spaces_ms} 个`
                : '公开创空间，单独计数，不并入模型数'
            }
          />
          <StatCard
            title="各平台下载量"
            value={
              <div className="text-h2 space-y-0.5">
                {(ov.downloads_by_platform ?? []).map((d) => (
                  <div key={d.platform} className="flex items-center justify-between gap-2">
                    <span className="text-small text-text-3">
                      {d.platform === 'huggingface' ? 'HF' : d.platform === 'modelscope' ? 'MS' : d.platform}
                    </span>
                    <span className="num">{fmtBig(d.value)}</span>
                  </div>
                ))}
                {(ov.downloads_by_platform ?? []).length === 0 && (
                  <span className="text-small text-text-3">—</span>
                )}
              </div>
            }
            hint="各平台口径分别标注，不相加"
            footer={
              <div className="text-small text-text-3">
                {(ov.downloads_by_platform ?? [])
                  .map((d) => `${d.platform === 'huggingface' ? 'HF' : 'MS'}：${d.window === '30d' ? '近 30 天' : '累计'}`)
                  .join('；') || '—'}
              </div>
            }
          />
          <StatCard
            title="各平台点赞"
            value={
              <div className="text-h2 space-y-0.5">
                {(ov.likes_by_platform ?? []).map((d) => (
                  <div key={d.platform} className="flex items-center justify-between gap-2">
                    <span className="text-small text-text-3">
                      {d.platform === 'huggingface' ? 'HF' : d.platform === 'modelscope' ? 'MS' : d.platform}
                    </span>
                    <span className="num">{fmtBig(d.value)}</span>
                  </div>
                ))}
                {(ov.likes_by_platform ?? []).length === 0 && (
                  <span className="text-small text-text-3">—</span>
                )}
              </div>
            }
            hint="各平台口径分别标注，不相加"
          />
          <StatCard
            title="指标可测情况（15 项）"
            value={<MetricStatusCard counts={ov.metric_status_counts ?? {}} />}
            hint="按主体×指标计；边界外 9 项见 24 项指标页"
          />
        </div>
      ) : (
        <EmptyState />
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-8">
          {sectors.isLoading ? (
            <div className="card p-4">
              <Skeleton rows={4} height={24} />
            </div>
          ) : sectors.error ? (
            <div className="card p-4">
              <ErrorState error={sectors.error} onRetry={() => sectors.refetch()} />
            </div>
          ) : (sectors.data ?? []).length === 0 ? (
            <div className="card p-4">
              <EmptyState />
            </div>
          ) : (
            <SectorBars sectors={sectors.data ?? []} mode="primary" colorMap={colorMap} snapshot={snapshot} />
          )}
        </div>

        <section className="xl:col-span-4 card p-4">
          <h2 className="text-h2 text-text-1 mb-2">需要关注</h2>
          {alerts.length === 0 && failed === 0 && truncated === 0 && pending === 0 ? (
            <div className="text-small text-text-3">{zh.notes.noAlerts}</div>
          ) : (
            <ul className="space-y-1.5 text-small">
              {alerts.map((a) => (
                <li key={a} className="text-text-2">
                  · {a}
                </li>
              ))}
              <li className="text-text-2">· 待确认赛道标签：{pending} 个</li>
              <li className="text-text-2">· 采集失败记录：{failed} 条</li>
              <li className="text-text-2">· 清单被截断的账号：{truncated} 个</li>
            </ul>
          )}
          <div className="mt-3">
            <Link className="btn" to={buildPath('/quality', { snapshot })}>
              查看数据质量
            </Link>
          </div>
        </section>
      </div>

      <section className="space-y-3">
        <div className="flex items-end justify-between">
          <div>
            <h2 className="text-h2 text-text-1">备案概览</h2>
            <div className="text-small text-text-3">
              浙江省网信办生成式 AI 备案/登记公告；仅作公开来源参照，不计入维度得分。
            </div>
          </div>
        </div>
        {filings.isLoading ? (
          <div className="card p-4">
            <Skeleton rows={4} height={24} />
          </div>
        ) : filings.error ? (
          <div className="card p-4 text-small text-text-3">本期未采集</div>
        ) : filings.data ? (
          <FilingsOverview data={filings.data} snapshot={snapshot} />
        ) : null}
      </section>

      <section className="card">
        <header className="flex items-center justify-between px-4 pt-3 pb-2">
          <h2 className="text-h2 text-text-1">主体一览</h2>
          <Link className="btn" to={buildPath('/entities', { snapshot })}>
            查看全部
          </Link>
        </header>
        <div className="px-4 pb-4 overflow-auto">
          <table className="table-base table-sticky-first">
            <thead>
              <tr>
                <th>主体</th>
                <th className="num">产业链自主可控</th>
                <th className="num">技术创新能力</th>
                <th className="num">创新生态成熟度</th>
                <th className="num">模型数</th>
              </tr>
            </thead>
            <tbody>
              {(entities.data ?? []).slice(0, 10).map((e) => (
                <tr key={e.entity_id}>
                  <td>
                    <Link to={buildPath(`/entities/${e.entity_id}`, { snapshot })}>{e.entity_name}</Link>
                  </td>
                  {['产业链自主可控', '技术创新能力', '创新生态成熟度'].map((dim) => {
                    const s = e.scores?.[dim]
                    return (
                      <td key={dim}>
                        <ScoreCell
                          snapshot={snapshot}
                          entityId={e.entity_id}
                          score={s?.score ?? null}
                          nUsed={s?.n_used ?? null}
                          nTotal={s?.n_total ?? null}
                          label={`${e.entity_name} · ${dim}`}
                        />
                      </td>
                    )
                  })}
                  <td className="num">{fmtInt(e.n_models)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
