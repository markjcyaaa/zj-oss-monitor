import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  LayoutDashboard,
  Users,
  Layers,
  ListChecks,
  Database,
  GitCompareArrows,
  ShieldCheck,
  Menu,
  X,
  AlertTriangle,
  CircleCheck,
} from 'lucide-react'
import { useSnapshot } from './SnapshotContext'
import { zh } from '../locales/zh'
import { fmtDate } from '../lib/format'
import { buildPath } from '../lib/url'

const navItems = [
  { to: '/', key: 'overview', icon: LayoutDashboard },
  { to: '/entities', key: 'entities', icon: Users },
  { to: '/sectors', key: 'sectors', icon: Layers },
  { to: '/metrics24', key: 'metrics24', icon: ListChecks },
  { to: '/assets', key: 'assets', icon: Database },
  { to: '/compare', key: 'compare', icon: GitCompareArrows },
  { to: '/quality', key: 'quality', icon: ShieldCheck, divider: true },
] as const

function QualityBadge() {
  const { meta, snapshot } = useSnapshot()
  const qaFail = meta?.qa_status === 'fail'
  const hints = (meta?.n_pending_sectors ?? 0) + ((meta?.offset_days ?? 0) > 0 ? 1 : 0)
  const to = buildPath('/quality', { snapshot })
  if (qaFail) {
    return (
      <Link
        to={to}
        className="inline-flex items-center gap-1 rounded-tag bg-danger-bg px-2 py-0.5 text-small text-danger-fg"
      >
        <AlertTriangle size={12} aria-hidden /> 未通过
      </Link>
    )
  }
  if (hints > 0) {
    return (
      <Link
        to={to}
        className="inline-flex items-center gap-1 rounded-tag bg-warn-bg px-2 py-0.5 text-small text-warn-fg"
      >
        <AlertTriangle size={12} aria-hidden /> 有 {hints} 项提示
      </Link>
    )
  }
  return (
    <Link
      to={to}
      className="inline-flex items-center gap-1 rounded-tag bg-ok-bg px-2 py-0.5 text-small text-ok-fg"
    >
      <CircleCheck size={12} aria-hidden /> 通过
    </Link>
  )
}

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col py-2">
      {navItems.map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            onClick={onNavigate}
            className={({ isActive }) =>
              [
                'flex items-center gap-2 px-3 h-9 text-body transition-fast',
                'divider' in item && item.divider ? 'mt-3 border-t border-line-subtle pt-3' : '',
                isActive
                  ? 'text-accent bg-accent-bg border-r-2 border-accent'
                  : 'text-text-2 hover:bg-subtle',
              ].join(' ')
            }
            title={zh.nav[item.key]}
          >
            <Icon size={16} aria-hidden />
            <span className="hidden lg:inline">{zh.nav[item.key]}</span>
          </NavLink>
        )
      })}
    </nav>
  )
}

export function AppShell() {
  const { snapshot, setSnapshot, snapshots, meta, isLoading } = useSnapshot()
  const [drawer, setDrawer] = useState(false)
  const location = useLocation()
  const offset = meta?.offset_days ?? 0

  return (
    <div className="min-h-screen">
      <header className="fixed top-0 inset-x-0 h-12 z-30 bg-surface border-b border-line-subtle no-print">
        <div className="flex h-full items-center gap-3 px-3 lg:px-6">
          <button
            type="button"
            className="btn md:hidden"
            onClick={() => setDrawer(true)}
            aria-label="打开导航"
          >
            <Menu size={16} aria-hidden />
          </button>
          <Link to={buildPath('/', { snapshot })} className="text-h2 text-text-1 whitespace-nowrap">
            {zh.appTitle}
          </Link>

          <div className="flex items-center gap-1 ml-2">
            <label htmlFor="snapshot-select" className="text-small text-text-3 hidden sm:inline">
              {zh.common.snapshot}
            </label>
            <select
              id="snapshot-select"
              className="select"
              value={snapshot ?? ''}
              onChange={(e) => setSnapshot(e.target.value)}
              disabled={isLoading || snapshots.length === 0}
            >
              {snapshots.length === 0 && <option value="">—</option>}
              {snapshots.map((s) => (
                <option key={s.snapshot_id} value={s.snapshot_id}>
                  {s.snapshot_id}
                </option>
              ))}
            </select>
            {meta?.crawl_end && (
              <span className="text-small text-text-3 hidden md:inline">
                采集于 {fmtDate(meta.crawl_end)}
              </span>
            )}
            {offset > 0 && (
              <span className="inline-flex items-center rounded-tag bg-warn-bg px-1 text-small text-warn-fg">
                {zh.notes.delay(offset)}
              </span>
            )}
          </div>

          <div className="ml-auto flex items-center gap-2">
            <QualityBadge />
          </div>
        </div>
      </header>

      <div className="flex pt-12">
        <aside className="hidden md:block w-[56px] lg:w-[200px] flex-shrink-0 border-r border-line-subtle bg-surface sticky top-12 h-[calc(100vh-48px)] overflow-y-auto no-print">
          <SideNav />
        </aside>

        {drawer && (
          <div className="fixed inset-0 z-40 md:hidden no-print">
            <div
              className="absolute inset-0 bg-text-1 opacity-30"
              onClick={() => setDrawer(false)}
              aria-hidden
            />
            <div className="absolute left-0 top-0 h-full w-[220px] bg-surface border-r border-line-subtle">
              <div className="flex items-center justify-between px-3 h-12 border-b border-line-subtle">
                <span className="text-body text-text-1">{zh.appTitle}</span>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setDrawer(false)}
                  aria-label="关闭导航"
                >
                  <X size={14} aria-hidden />
                </button>
              </div>
              <SideNav onNavigate={() => setDrawer(false)} />
            </div>
          </div>
        )}

        <main className="flex-1 min-w-0">
          <div className="page-container py-6 space-y-4">
            {meta?.qa_status === 'fail' && (
              <div className="rounded-card border border-danger-fg bg-danger-bg px-3 py-2 text-small text-danger-fg">
                {zh.notes.qaFail}
              </div>
            )}
            <div key={location.pathname}>
              <Outlet />
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}
