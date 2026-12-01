import { useId } from 'react'
import { AlertTriangle, ChevronDown } from 'lucide-react'
import type { MetricStatus } from '../api/types'
import { zh } from '../locales/zh'

/* 五种指标状态图形（spec 13.3.1） */
export function StatusGlyph({ status, size = 18 }: { status: MetricStatus; size?: number }) {
  const pid = useId().replace(/:/g, '')
  const h = 8
  if (status === 'missing') {
    return (
      <span
        className="inline-block text-text-3 text-small leading-none"
        style={{ width: size }}
        aria-hidden
      >
        —
      </span>
    )
  }
  if (status === 'scored') {
    return (
      <svg width={size} height={h} aria-hidden>
        <rect x={0} y={1} width={size} height={6} fill="var(--accent)" rx={1} />
      </svg>
    )
  }
  if (status === 'proxy') {
    return (
      <svg width={size} height={h} aria-hidden>
        <defs>
          <pattern id={`hatch-${pid}`} width={4} height={4} patternUnits="userSpaceOnUse">
            <path d="M0,4 L4,0" stroke="var(--accent)" strokeWidth={1} />
          </pattern>
        </defs>
        <rect
          x={0.5}
          y={0.5}
          width={size - 1}
          height={5}
          fill={`url(#hatch-${pid})`}
          stroke="var(--accent)"
          strokeWidth={1}
          strokeDasharray="3 2"
          rx={1}
        />
      </svg>
    )
  }
  if (status === 'external') {
    return (
      <svg width={size} height={h} aria-hidden>
        <rect
          x={0.5}
          y={0.5}
          width={size - 1}
          height={5}
          fill="none"
          stroke="var(--equip-1)"
          strokeWidth={1}
          rx={1}
        />
      </svg>
    )
  }
  // manual
  return (
    <svg width={size} height={h} aria-hidden>
      <rect
        x={0.5}
        y={0.5}
        width={size - 1}
        height={5}
        fill="none"
        stroke="var(--health-1)"
        strokeWidth={1}
        strokeDasharray="1 2"
        rx={1}
      />
    </svg>
  )
}

export function StatusTag({ status }: { status: MetricStatus }) {
  return (
    <span className="inline-flex items-center gap-1 text-small text-text-2 whitespace-nowrap">
      <StatusGlyph status={status} />
      <span>{zh.status[status]}</span>
    </span>
  )
}

export function ScaleTag({ scale }: { scale: 'share' | 'rank' | null | undefined }) {
  if (!scale) return <span className="text-small text-text-3">—</span>
  const label = zh.scale[scale]
  return (
    <span
      className="inline-flex items-center rounded-tag border border-line px-1 text-small text-text-2"
      title={scale === 'rank' ? zh.scale.rankHint : undefined}
    >
      {label}
    </span>
  )
}

export function SampleChip({ n, insufficient }: { n: number | null | undefined; insufficient?: boolean }) {
  const label = n === null || n === undefined ? 'n=—' : `n=${n}`
  const warn = insufficient ?? (n !== null && n !== undefined && n < 3)
  return (
    <span
      className={
        'inline-flex items-center rounded-tag px-1 text-small ' +
        (warn ? 'bg-warn-bg text-warn-fg' : 'bg-subtle text-text-3')
      }
      title={warn ? '样本不足 3，占比不计算或不参与比较' : undefined}
    >
      {label}
      {warn ? ' 样本不足' : ''}
    </span>
  )
}

export function GapFlag({ reason }: { reason: string | null }) {
  return (
    <span
      className="inline-flex items-center gap-1 text-small text-warn-fg bg-warn-bg rounded-tag px-1"
      title={reason ?? '供给密度低于阈值且政策点名'}
    >
      <AlertTriangle size={12} aria-hidden />
      {zh.common.gap}
    </span>
  )
}

export function ReviewTag({ status }: { status: string | null | undefined }) {
  if (!status) return null
  const map: Record<string, { label: string; cls: string }> = {
    auto: { label: zh.review.auto, cls: 'bg-info-bg text-info-fg' },
    confirmed: { label: zh.review.confirmed, cls: 'bg-ok-bg text-ok-fg' },
    pending: { label: zh.review.pending, cls: 'bg-warn-bg text-warn-fg' },
    rejected: { label: zh.review.rejected, cls: 'bg-danger-bg text-danger-fg' },
  }
  const item = map[status] ?? { label: status, cls: 'bg-subtle text-text-2' }
  return (
    <span className={`inline-flex items-center rounded-tag px-1 text-small ${item.cls}`}>
      {item.label}
    </span>
  )
}

export function PlatformTag({ platform }: { platform: string }) {
  const label =
    platform === 'modelscope' ? 'MS' : platform === 'huggingface' ? 'HF' : platform === 'github' ? 'GH' : platform
  return (
    <span className="inline-flex items-center rounded-tag border border-line px-1 text-small text-text-2 font-mono">
      {label}
    </span>
  )
}

export function SectorDot({
  name,
  token = '--none',
  hatch,
}: {
  name: string
  token?: string
  hatch?: boolean
}) {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap">
      <span
        aria-hidden
        className="inline-block rounded-full"
        style={{
          width: 8,
          height: 8,
          background: hatch
            ? `repeating-linear-gradient(45deg, var(${token}) 0 2px, transparent 2px 4px)`
            : `var(${token})`,
          border: `1px solid var(${token})`,
        }}
      />
      <span>{name}</span>
    </span>
  )
}

export function QualityFlag({ flag }: { flag: string | null | undefined }) {
  if (!flag) return null
  return (
    <span
      className="inline-flex items-center gap-1 rounded-tag bg-warn-bg px-1 text-small text-warn-fg"
      title={flag}
    >
      <AlertTriangle size={12} aria-hidden />
      <span className="truncate max-w-[140px]">{flag}</span>
    </span>
  )
}

/** 可展开说明 */
export function Hint({ text }: { text: string }) {
  return (
    <span className="inline-flex items-center text-text-3" title={text} aria-label={text}>
      <ChevronDown size={12} aria-hidden />
    </span>
  )
}
