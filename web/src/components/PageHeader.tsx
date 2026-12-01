import type { ReactNode } from 'react'

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string
  subtitle?: ReactNode
  actions?: ReactNode
}) {
  return (
    <div className="flex items-start justify-between gap-3 flex-wrap">
      <div className="min-w-0">
        <h1 className="text-h1 text-text-1">{title}</h1>
        {subtitle && <div className="text-small text-text-3 mt-0.5">{subtitle}</div>}
      </div>
      {actions && <div className="flex items-center gap-2 no-print">{actions}</div>}
    </div>
  )
}

export function FilterBar({ children }: { children: ReactNode }) {
  return (
    <div className="card px-3 py-2 flex flex-wrap items-center gap-3 text-small no-print">
      {children}
    </div>
  )
}

export function FilterItem({
  label,
  children,
}: {
  label: string
  children: ReactNode
}) {
  return (
    <label className="inline-flex items-center gap-1 text-text-3">
      <span>{label}</span>
      {children}
    </label>
  )
}
