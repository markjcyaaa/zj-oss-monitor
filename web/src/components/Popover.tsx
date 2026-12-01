import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { createPortal } from 'react-dom'

type PopoverProps = {
  trigger: ReactNode
  children: ReactNode
  width?: number
  label?: string
  className?: string
}

/** 轻量浮层：点击触发器打开，点击外部或按 Esc 关闭 */
export function Popover({ trigger, children, width = 340, label, className }: PopoverProps) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState({ top: 0, left: 0 })
  const triggerRef = useRef<HTMLSpanElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)

  const place = () => {
    const el = triggerRef.current
    if (!el) return
    const r = el.getBoundingClientRect()
    let left = r.left
    if (left + width > window.innerWidth - 8) left = Math.max(8, window.innerWidth - width - 8)
    const top = Math.min(r.bottom + 4, Math.max(8, window.innerHeight - 280))
    setPos({ top, left })
  }

  useLayoutEffect(() => {
    if (!open) return
    place()
    const onResize = () => place()
    window.addEventListener('resize', onResize)
    window.addEventListener('scroll', onResize, true)
    return () => {
      window.removeEventListener('resize', onResize)
      window.removeEventListener('scroll', onResize, true)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node
      if (triggerRef.current?.contains(t)) return
      if (panelRef.current?.contains(t)) return
      setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <>
      <span
        ref={triggerRef}
        className={className}
        role="button"
        tabIndex={0}
        onClick={(e) => {
          e.stopPropagation()
          setOpen((v) => !v)
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            setOpen((v) => !v)
          }
        }}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={label}
      >
        {trigger}
      </span>
      {open &&
        createPortal(
          <div
            ref={panelRef}
            role="dialog"
            className="fixed z-50 card shadow-popover p-3 text-body"
            style={{ top: pos.top, left: pos.left, width }}
          >
            {children}
          </div>,
          document.body,
        )}
    </>
  )
}
