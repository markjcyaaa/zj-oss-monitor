import type { ReactNode } from 'react'
import { useProvenance } from '../api/hooks'
import { Popover } from './Popover'
import { Skeleton } from './states'
import { fmtBig, fmtScore } from '../lib/format'
import { zh } from '../locales/zh'

type Fallback = {
  definition?: string | null
  raw?: string
  refText?: string
  fields?: string
}

type Props = {
  title: string
  snapshot?: string
  metricNo?: number | null
  entityId?: string | null
  fallback?: Fallback
  children: ReactNode
  width?: number
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="mb-2 last:mb-0">
      <div className="text-small text-text-3 mb-0.5">{label}</div>
      <div className="text-small text-text-1 whitespace-pre-wrap">{children}</div>
    </div>
  )
}

/** 得分依据浮层：固定四段（spec 13.5） */
export function ProvenancePopover({
  title,
  snapshot,
  metricNo,
  entityId,
  fallback,
  children,
  width = 340,
}: Props) {
  const enabled = metricNo !== null && metricNo !== undefined && Boolean(entityId)
  const { data, isLoading, error } = useProvenance(
    snapshot,
    enabled ? metricNo! : null,
    enabled ? (entityId ?? null) : null,
  )

  const definition = data?.definition ?? fallback?.definition ?? null
  const rawText =
    data != null
      ? data.raw_value === null || data.raw_value === undefined
        ? '—'
        : `${fmtBig(data.raw_value)}（原始值 ${data.raw_value}）`
      : fallback?.raw ?? '—'
  const refText =
    data != null
      ? data.n_applicable !== null && data.n_applicable !== undefined
        ? `适用资产数 ${data.n_applicable}`
        : fallback?.refText ?? '接口未返回适用资产数。'
      : fallback?.refText ?? '—'
  const fieldsText =
    data?.source_mode
      ? `来源方式：${data.source_mode}；字段：${data.name}`
      : fallback?.fields ?? zh.provenance.none

  return (
    <Popover
      width={width}
      label={`${title} 的得分依据`}
      trigger={children}
    >
      <div className="text-body text-text-1 font-semibold mb-2">{zh.provenance.title}</div>
      {isLoading && enabled ? (
        <Skeleton rows={4} height={12} />
      ) : (
        <>
          {error && enabled && (
            <div className="text-small text-danger-fg mb-2">依据接口未返回，以下为界面内已知信息。</div>
          )}
          <div className="text-small text-text-3 mb-2">{title}</div>
          <Row label={zh.provenance.definition}>{definition ?? zh.provenance.none}</Row>
          <Row label={zh.provenance.raw}>{rawText}</Row>
          <Row label={zh.provenance.ref}>{refText}</Row>
          <Row label={zh.provenance.fields}>{fieldsText}</Row>
          {data?.note && <div className="text-small text-warn-fg mt-1">备注：{data.note}</div>}
          {data?.score !== null && data?.score !== undefined && (
            <div className="text-small text-text-2 mt-1">得分：{fmtScore(data.score)}</div>
          )}
        </>
      )}
    </Popover>
  )
}
