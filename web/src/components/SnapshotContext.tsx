import { createContext, useContext, useEffect, useMemo, type ReactNode } from 'react'
import { useSnapshots } from '../api/hooks'
import { useUrlParams } from '../lib/url'
import type { SnapshotMeta } from '../api/types'

type SnapshotCtx = {
  snapshot: string | undefined
  setSnapshot: (id: string) => void
  snapshots: SnapshotMeta[]
  meta: SnapshotMeta | undefined
  isLoading: boolean
  error: unknown
}

const Ctx = createContext<SnapshotCtx | null>(null)

export function SnapshotProvider({ children }: { children: ReactNode }) {
  const { get, set } = useUrlParams()
  const { data, isLoading, error } = useSnapshots()
  const snapshots = useMemo(() => data ?? [], [data])
  const urlSnapshot = get('snapshot')

  const snapshot = urlSnapshot || snapshots[snapshots.length - 1]?.snapshot_id

  useEffect(() => {
    if (!urlSnapshot && snapshots.length > 0) {
      set({ snapshot: snapshots[snapshots.length - 1].snapshot_id }, { replace: true })
    }
  }, [urlSnapshot, snapshots, set])

  const meta = useMemo(
    () => snapshots.find((s) => s.snapshot_id === snapshot),
    [snapshots, snapshot],
  )

  const value: SnapshotCtx = {
    snapshot,
    setSnapshot: (id: string) => set({ snapshot: id, page: null, base: null }),
    snapshots,
    meta,
    isLoading,
    error,
  }
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useSnapshot() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useSnapshot 必须在 SnapshotProvider 内使用')
  return ctx
}
