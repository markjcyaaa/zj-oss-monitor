import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

export type ParamPatch = Record<string, string | number | boolean | string[] | null | undefined>

/** 所有筛选 / 排序 / 分页 / 断面状态都写进地址（spec 13.6） */
export function useUrlParams() {
  const [params, setSearchParams] = useSearchParams()

  const set = useCallback(
    (patch: ParamPatch, opts?: { replace?: boolean; resetPage?: boolean }) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          for (const [k, v] of Object.entries(patch)) {
            if (v === null || v === undefined || v === '' || (Array.isArray(v) && v.length === 0)) {
              next.delete(k)
            } else if (Array.isArray(v)) {
              next.set(k, v.join(','))
            } else {
              next.set(k, String(v))
            }
          }
          if (opts?.resetPage) next.delete('page')
          return next
        },
        { replace: opts?.replace ?? true },
      )
    },
    [setSearchParams],
  )

  const get = useCallback(
    (key: string, fallback = '') => params.get(key) ?? fallback,
    [params],
  )

  const getMulti = useCallback(
    (key: string): string[] => {
      const raw = params.get(key)
      return raw ? raw.split(',').filter(Boolean) : []
    },
    [params],
  )

  return { params, set, get, getMulti }
}

/** 生成带参数的站内链接 */
export function buildPath(path: string, extra?: Record<string, string | number | undefined>) {
  const qs = new URLSearchParams()
  if (extra) {
    for (const [k, v] of Object.entries(extra)) {
      if (v !== undefined && v !== '') qs.set(k, String(v))
    }
  }
  const s = qs.toString()
  return s ? `${path}?${s}` : path
}

export function parseNumber(v: string | null, fallback: number): number {
  if (!v) return fallback
  const n = Number(v)
  return Number.isFinite(n) ? n : fallback
}
