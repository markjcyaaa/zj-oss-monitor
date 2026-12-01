import type { ReactNode } from 'react'

export function StatCard({
  title,
  value,
  hint,
  footer,
}: {
  title: string
  value: ReactNode
  hint?: ReactNode
  footer?: ReactNode
}) {
  return (
    <div className="card p-4 flex flex-col gap-1">
      <div className="text-small text-text-3">{title}</div>
      <div className="text-display text-text-1 leading-none">{value}</div>
      {hint && <div className="text-small text-text-3">{hint}</div>}
      {footer && <div className="mt-auto">{footer}</div>}
    </div>
  )
}
