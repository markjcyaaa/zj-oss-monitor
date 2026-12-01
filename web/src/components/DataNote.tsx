import { ChevronDown, ChevronRight, Info } from 'lucide-react'
import { useState } from 'react'
import { zh } from '../locales/zh'

/** 口径提示条：全站统一为监测范围说明，可展开查看完整口径（spec 13.4） */
export function DataNote({ note }: { note?: string | null }) {
  const [open, setOpen] = useState(false)
  const text = zh.notes.scope
  return (
    <div className="border border-line-subtle bg-accent-bg rounded-card px-3 py-2 text-small text-info-fg">
      <button
        type="button"
        className="flex w-full items-center gap-1 text-left"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {open ? <ChevronDown size={12} aria-hidden /> : <ChevronRight size={12} aria-hidden />}
        <Info size={12} aria-hidden />
        <span>口径提示</span>
      </button>
      <div className={open ? 'mt-1 text-text-2 whitespace-pre-wrap' : 'mt-1 text-text-2 line-clamp-1'}>
        {text}
        {open && note ? `\n${note}` : ''}
      </div>
    </div>
  )
}

/** 常驻警告条 */
export function NoticeBar({
  tone = 'warn',
  children,
}: {
  tone?: 'warn' | 'danger' | 'info'
  children: React.ReactNode
}) {
  const cls =
    tone === 'danger'
      ? 'bg-danger-bg text-danger-fg border-danger-fg'
      : tone === 'info'
        ? 'bg-info-bg text-info-fg border-info-fg'
        : 'bg-warn-bg text-warn-fg border-warn-fg'
  return (
    <div className={`rounded-card border px-3 py-2 text-small ${cls}`} role="status">
      {children}
    </div>
  )
}
