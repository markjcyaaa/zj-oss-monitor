import type { ReactNode } from 'react'

export function SectionCard({
  title,
  subtitle,
  actions,
  children,
  className,
  id,
}: {
  title?: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  id?: string
}) {
  return (
    <section id={id} className={'card ' + (className ?? '')}>
      {(title || actions) && (
        <header className="flex items-start justify-between gap-2 px-4 pt-3 pb-2">
          <div className="min-w-0">
            {title && <h2 className="text-h2 text-text-1">{title}</h2>}
            {subtitle && <div className="text-small text-text-3 mt-0.5">{subtitle}</div>}
          </div>
          {actions && <div className="flex items-center gap-2 flex-shrink-0">{actions}</div>}
        </header>
      )}
      <div className="px-4 pb-4">{children}</div>
    </section>
  )
}
