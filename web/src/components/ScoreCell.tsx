import { ProvenancePopover } from './ProvenancePopover'
import { fmtScore } from '../lib/format'
import { zh } from '../locales/zh'

type Props = {
  metricNo?: number | null
  entityId?: string | null
  snapshot?: string
  score: number | null | undefined
  nUsed?: number | null
  nTotal?: number | null
  label?: string
  definition?: string | null
  rawText?: string
  refText?: string
  fieldsText?: string
  /** 表格内紧凑样式 */
  compact?: boolean
}

/** 得分单元格：数字 + 迷你条 + n_used/n_total，点击打开依据浮层 */
export function ScoreCell({
  metricNo,
  entityId,
  snapshot,
  score,
  nUsed,
  nTotal,
  label,
  definition,
  rawText,
  refText,
  fieldsText,
  compact,
}: Props) {
  const hasScore = score !== null && score !== undefined && !Number.isNaN(score)
  const barWidth = hasScore ? Math.max(0, Math.min(100, score!)) : 0
  const title = label ?? '得分'

  return (
    <ProvenancePopover
      title={title}
      snapshot={snapshot}
      metricNo={metricNo ?? null}
      entityId={entityId ?? null}
      fallback={{ definition, raw: rawText, refText, fields: fieldsText }}
    >
      <button
        type="button"
        className="inline-flex flex-col items-start text-left w-full"
        title="点击查看得分依据"
      >
        {hasScore ? (
          <>
            <span className="num text-body text-text-1 w-full">{fmtScore(score)}</span>
            <span
              className="mt-0.5 h-1 rounded-full bg-accent-bg w-full overflow-hidden"
              aria-hidden
            >
              <span
                className="block h-1 rounded-full bg-accent"
                style={{ width: `${barWidth}%` }}
              />
            </span>
          </>
        ) : (
          <span className="text-small text-text-3">{zh.common.unavailable}</span>
        )}
        {!compact && nUsed !== null && nUsed !== undefined && (
          <span className="text-small text-text-3">
            {nUsed}/{nTotal ?? '—'}
          </span>
        )}
      </button>
    </ProvenancePopover>
  )
}
