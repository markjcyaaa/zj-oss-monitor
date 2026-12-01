import { useEffect, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { X } from 'lucide-react'
import { zh } from '../locales/zh'

/** 右侧抽屉（资产详情），宽 560 */
export function Drawer({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean
  onClose: () => void
  title: ReactNode
  children: ReactNode
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null
  return createPortal(
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-text-1 opacity-30" onClick={onClose} aria-hidden />
      <div
        className="absolute right-0 top-0 h-full w-full sm:w-[560px] bg-surface border-l border-line-subtle flex flex-col"
        role="dialog"
        aria-modal="true"
        aria-label={typeof title === 'string' ? title : zh.common.close}
      >
        <header className="flex items-center justify-between px-4 h-12 border-b border-line-subtle flex-shrink-0">
          <div className="text-h2 text-text-1 truncate">{title}</div>
          <button type="button" className="btn" onClick={onClose} aria-label={zh.common.close}>
            <X size={14} aria-hidden />
          </button>
        </header>
        <div className="overflow-y-auto px-4 py-3 flex-1">{children}</div>
      </div>
    </div>,
    document.body,
  )
}
