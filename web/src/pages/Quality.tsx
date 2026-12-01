import { useMemo } from 'react'
import { useSnapshot } from '../components/SnapshotContext'
import { useQuality } from '../api/hooks'
import { PageHeader } from '../components/PageHeader'
import { DataNote, NoticeBar } from '../components/DataNote'
import { ErrorState, EmptyState, Skeleton } from '../components/states'
import { PlatformTag } from '../components/tags'
import { fmtDate, fmtDateTime } from '../lib/format'
import { zh } from '../locales/zh'

function CheckRow({
  name,
  status,
  detail,
}: {
  name: string
  status: 'ok' | 'warn' | 'fail'
  detail: string
}) {
  const cls =
    status === 'ok'
      ? 'bg-ok-bg text-ok-fg'
      : status === 'warn'
        ? 'bg-warn-bg text-warn-fg'
        : 'bg-danger-bg text-danger-fg'
  const label = status === 'ok' ? '通过' : status === 'warn' ? '提示' : '未通过'
  return (
    <div className="flex items-start gap-2 py-1 border-b border-line-subtle last:border-0">
      <span className={`rounded-tag px-1 text-small whitespace-nowrap ${cls}`}>{label}</span>
      <div className="min-w-0">
        <div className="text-body text-text-1">{name}</div>
        <div className="text-small text-text-3">{detail}</div>
      </div>
    </div>
  )
}

export function Quality() {
  const { snapshot } = useSnapshot()
  const quality = useQuality(snapshot)
  const env = quality.data
  const data = env?.data

  const { totalOk, totalFail, failPlatforms } = useMemo(() => {
    const stats = data?.fetch_stats ?? []
    return {
      totalOk: stats.reduce((a, s) => a + (s.ok ?? 0), 0),
      totalFail: stats.reduce((a, s) => a + (s.fail ?? 0), 0),
      failPlatforms: stats.filter((s) => (s.fail ?? 0) > 0),
    }
  }, [data])

  if (quality.isLoading) {
    return (
      <div className="space-y-4">
        <PageHeader title="数据质量" />
        <div className="card p-4">
          <Skeleton rows={8} />
        </div>
      </div>
    )
  }
  if (quality.error) {
    return (
      <div className="space-y-4">
        <PageHeader title="数据质量" />
        <div className="card p-4">
          <ErrorState error={quality.error} onRetry={() => quality.refetch()} />
        </div>
      </div>
    )
  }
  if (!data) {
    return (
      <div className="space-y-4">
        <PageHeader title="数据质量" />
        <div className="card p-4">
          <EmptyState />
        </div>
      </div>
    )
  }

  const meta = data.meta
  const accountCount = (status: string) =>
    data.account_status.find((a) => a.status === status)?.n ?? 0
  const qaFail = meta?.qa_status === 'fail'

  return (
    <div className="space-y-4">
      <PageHeader title="数据质量" subtitle="断面口径、校验结果、采集日志与人工环节" />

      {qaFail && <NoticeBar tone="danger">{zh.notes.qaFail}</NoticeBar>}
      {env?.data_note && <DataNote note={env.data_note} />}

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">断面信息</h2>
        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1 text-small">
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">断面</dt>
            <dd className="mono">{meta?.snapshot_id ?? '—'}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">断面参照时间</dt>
            <dd>{fmtDateTime(meta?.snapshot_ref_ts)}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">实际采集起止</dt>
            <dd>
              {fmtDateTime(meta?.crawl_start)} → {fmtDateTime(meta?.crawl_end)}
            </dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">晚于断面天数</dt>
            <dd>{meta?.offset_days ?? 0} 天</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">代码版本</dt>
            <dd className="mono">{meta?.code_version ?? '—'}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">名单版本</dt>
            <dd className="mono">{meta?.seed_version ?? '—'}</dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">配置哈希</dt>
            <dd className="mono truncate max-w-[240px]" title={meta?.config_hash ?? ''}>
              {meta?.config_hash ?? '—'}
            </dd>
          </div>
          <div className="flex justify-between gap-2">
            <dt className="text-text-3">校验状态</dt>
            <dd>{meta?.qa_status ?? '—'}</dd>
          </div>
        </dl>
        {meta?.note && <div className="text-small text-text-3 mt-2">备注：{meta.note}</div>}
      </section>

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">校验项</h2>
        <CheckRow
          name="采集完整性"
          status={totalFail > 0 ? 'warn' : 'ok'}
          detail={`成功 ${totalOk} 条，失败 ${totalFail} 条${
            failPlatforms.length > 0 ? `（${failPlatforms.map((p) => p.platform).join('、')}）` : ''
          }`}
        />
        <CheckRow
          name="断面校验状态"
          status={qaFail ? 'fail' : 'ok'}
          detail={qaFail ? '本断面未通过质量校验' : '未记录失败'}
        />
        <CheckRow
          name="赛道标签确认"
          status={data.n_pending_sectors > 0 ? 'warn' : 'ok'}
          detail={`待确认 ${data.n_pending_sectors} 个资产，暂计入未分类`}
        />
        <CheckRow
          name="魔搭清单截断"
          status={data.truncated_accounts.length > 0 ? 'warn' : 'ok'}
          detail={
            data.truncated_accounts.length > 0
              ? `${data.truncated_accounts.length} 个账号的清单可能不全`
              : '未发现截断'
          }
        />
      </section>

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">账号核验</h2>
        <div className="flex flex-wrap gap-3 text-small mb-2">
          <span className="rounded-tag bg-ok-bg px-2 py-0.5 text-ok-fg">已核验 {accountCount('verified')}</span>
          <span className="rounded-tag bg-warn-bg px-2 py-0.5 text-warn-fg">未核验 {accountCount('unverified')}</span>
          <span className="rounded-tag bg-danger-bg px-2 py-0.5 text-danger-fg">无效 {accountCount('invalid')}</span>
        </div>
        <div className="overflow-auto max-h-[320px] border border-line-subtle rounded-tag">
          <table className="table-base">
            <thead>
              <tr>
                <th>主体</th>
                <th>状态</th>
                <th>证据类型</th>
                <th>证据链接</th>
              </tr>
            </thead>
            <tbody>
              {data.accounts.slice(0, 100).map((a, i) => (
                <tr key={`${a.entity_id}-${i}`}>
                  <td className="mono text-small">{a.entity_id}</td>
                  <td>{a.status}</td>
                  <td>{a.evidence_type ?? '—'}</td>
                  <td>
                    {a.evidence_url ? (
                      <a href={a.evidence_url} target="_blank" rel="noreferrer">
                        查看
                      </a>
                    ) : (
                      '—'
                    )}
                  </td>
                </tr>
              ))}
              {data.accounts.length === 0 && (
                <tr>
                  <td colSpan={4}>
                    <EmptyState title="暂无账号记录" />
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {data.accounts.length > 100 && (
          <div className="text-small text-text-3 mt-1">仅显示前 100 条，共 {data.accounts.length} 条。</div>
        )}
      </section>

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">赛道确认</h2>
        <div className="text-small text-text-2">
          待确认：{data.n_pending_sectors} 个资产。
          <span className="text-text-3 ml-2">接口未提供自动、已确认的分项计数。</span>
        </div>
        {data.n_pending_sectors > 0 && (
          <div className="text-small text-warn-fg mt-1">待确认标签在统计中按未分类处理。</div>
        )}
      </section>

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">采集日志</h2>
        <table className="table-base">
          <thead>
            <tr>
              <th>平台</th>
              <th className="num">成功</th>
              <th className="num">失败</th>
              <th className="num">重试次数</th>
            </tr>
          </thead>
          <tbody>
            {data.fetch_stats.map((s) => (
              <tr key={s.platform}>
                <td>
                  <PlatformTag platform={s.platform} />
                </td>
                <td className="num">{s.ok ?? 0}</td>
                <td className="num">{s.fail ?? 0}</td>
                <td className="num">{s.attempts ?? 0}</td>
              </tr>
            ))}
            {data.fetch_stats.length === 0 && (
              <tr>
                <td colSpan={4}>
                  <EmptyState title="暂无采集日志" />
                </td>
              </tr>
            )}
          </tbody>
        </table>

        {data.failures.length > 0 && (
          <details className="mt-2">
            <summary className="text-small text-text-2 cursor-pointer">
              失败明细（{data.failures.length} 条）
            </summary>
            <div className="overflow-auto max-h-[260px] mt-1 border border-line-subtle rounded-tag">
              <table className="table-base">
                <thead>
                  <tr>
                    <th>平台</th>
                    <th>URL</th>
                    <th className="num">状态码</th>
                    <th>错误</th>
                  </tr>
                </thead>
                <tbody>
                  {data.failures.map((f, i) => (
                    <tr key={`${f.url}-${i}`}>
                      <td>
                        <PlatformTag platform={f.platform} />
                      </td>
                      <td className="mono text-small max-w-[360px] truncate" title={f.url}>
                        {f.url}
                      </td>
                      <td className="num">{f.http_status ?? '—'}</td>
                      <td className="text-small text-text-2">{f.error ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        )}

        {data.truncated_accounts.length > 0 && (
          <div className="mt-2 text-small text-warn-fg">
            清单被截断的账号：
            {data.truncated_accounts.map((t) => `${t.entity_id}（${t.platform}）`).join('、')}
          </div>
        )}
      </section>

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">人工环节</h2>
        <ul className="text-small text-text-2 space-y-1">
          <li>账号核验：{accountCount('unverified') > 0 ? `尚有 ${accountCount('unverified')} 个待核验` : '全部有结论'}</li>
          <li>赛道确认：{data.n_pending_sectors > 0 ? `尚有 ${data.n_pending_sectors} 个待确认` : '全部有结论'}</li>
          <li>抽检归并：尚未完成</li>
          <li>抽检通用基座：尚未完成</li>
        </ul>
      </section>

      <section className="card p-4">
        <h2 className="text-h2 text-text-1 mb-2">口径说明</h2>
        <div className="text-small text-text-2 whitespace-pre-wrap">
          {env?.data_note || '接口未返回口径说明。'}
        </div>
        <div className="text-small text-text-3 mt-2">
          下载量按平台各自口径；断面参照时间 {fmtDate(meta?.snapshot_ref_ts)}；占比类得分为绝对值，
          名次类得分为相对值；跨平台只比较分位数，不相加。
        </div>
      </section>
    </div>
  )
}
