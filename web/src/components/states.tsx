import { AlertCircle, RotateCw, Inbox } from 'lucide-react'
import { zh } from '../locales/zh'
import { ApiError } from '../api/client'

export function ErrorState({
  error,
  onRetry,
  compact,
}: {
  error: unknown
  onRetry?: () => void
  compact?: boolean
}) {
  const status = error instanceof ApiError ? error.status : undefined
  const msg = error instanceof Error ? error.message : String(error)
  return (
    <div
      className={
        'flex flex-col items-center justify-center gap-2 text-center ' + (compact ? 'py-4' : 'py-10')
      }
      role="alert"
    >
      <AlertCircle size={20} className="text-danger-fg" aria-hidden />
      <div className="text-body text-text-1">{zh.error.title}</div>
      <div className="text-small text-text-3 max-w-[420px]">
        {status ? `状态码 ${status}。` : ''}
        {msg ? `${msg} ` : ''}
        {zh.error.desc}
      </div>
      {onRetry && (
        <button className="btn btn-primary mt-1" onClick={onRetry} type="button">
          <RotateCw size={12} aria-hidden /> {zh.common.retry}
        </button>
      )}
    </div>
  )
}

export function EmptyState({
  title = zh.empty.title,
  desc = zh.empty.desc,
  action,
}: {
  title?: string
  desc?: string
  action?: React.ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-10 text-center">
      <Inbox size={20} className="text-text-3" aria-hidden />
      <div className="text-body text-text-1">{title}</div>
      <div className="text-small text-text-3">{desc}</div>
      {action}
    </div>
  )
}

export function Skeleton({ rows = 4, height = 16 }: { rows?: number; height?: number }) {
  return (
    <div className="flex flex-col gap-2" aria-busy="true" aria-label={zh.common.loading}>
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="animate-pulse rounded-tag bg-subtle"
          style={{ height, width: i === rows - 1 ? '60%' : '100%' }}
        />
      ))}
    </div>
  )
}

export function SkeletonCards({ n = 6 }: { n?: number }) {
  return (
    <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
      {Array.from({ length: n }).map((_, i) => (
        <div key={i} className="card p-4">
          <Skeleton rows={2} height={14} />
        </div>
      ))}
    </div>
  )
}
