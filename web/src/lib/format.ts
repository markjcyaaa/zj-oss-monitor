/* 数字与文本格式（spec 13.8） */

export const MISSING = '—'
export const NOT_APPLICABLE = '不适用'

/** 大数：满 1 亿用“亿”，满 1 万用“万”，保留 1 位小数 */
export function fmtBig(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  const abs = Math.abs(v)
  if (abs >= 1e8) return `${(v / 1e8).toFixed(1)} 亿`
  if (abs >= 1e4) return `${(v / 1e4).toFixed(1)} 万`
  return fmtInt(v)
}

/** 完整数字，用于悬停提示 */
export function fullNumber(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  return v.toLocaleString('zh-CN')
}

export function fmtInt(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  return String(Math.round(v))
}

/** 得分：1 位小数 */
export function fmtScore(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  return v.toFixed(1)
}

/** 已经是百分比数值（0–100）：1 位小数 */
export function fmtPct(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  return `${v.toFixed(1)}%`
}

/** 比例（0–1）转百分比 */
export function fmtShare(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  return `${(v * 100).toFixed(1)}%`
}

/**
 * 后端占比字段口径不一：有的存 0–1，有的存 0–100。
 * 按数值大小归一：≤1 视为比例，>1 视为已是百分比。
 */
export function fmtShareAuto(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  const pct = Math.abs(v) <= 1 ? v * 100 : v
  return `${pct.toFixed(1)}%`
}

/** 参数量：以 B 为单位，不足 1B 用 M */
export function fmtParams(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  if (v >= 1) return `${v.toFixed(1)}B`
  return `${(v * 1000).toFixed(0)}M`
}

/** 差值：+3.2 / −1.5 */
export function fmtDelta(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return MISSING
  const sign = v > 0 ? '+' : v < 0 ? '−' : ''
  return `${sign}${Math.abs(v).toFixed(digits)}`
}

/** 日期按北京时间显示为 YYYY-MM-DD */
export function fmtDate(v: string | null | undefined): string {
  if (!v) return MISSING
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v).slice(0, 10)
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(d)
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? ''
  return `${get('year')}-${get('month')}-${get('day')}`
}

export function fmtDateTime(v: string | null | undefined): string {
  if (!v) return MISSING
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(d)
}

/** 布尔型分项：true/false/不适用 */
export function fmtBool(v: boolean | null | undefined): string {
  if (v === null || v === undefined) return NOT_APPLICABLE
  return v ? '是' : '否'
}

/** 协议类别 */
export function fmtLicenseClass(v: string | null | undefined): string {
  if (!v) return MISSING
  const map: Record<string, string> = {
    permissive: '宽松',
    restricted: '受限',
    undeclared: '未声明',
  }
  return map[v] ?? v
}

export const PLATFORM_LABEL: Record<string, string> = {
  modelscope: 'MS',
  huggingface: 'HF',
  github: 'GH',
}

export function platformLabel(p: string | null | undefined): string {
  if (!p) return MISSING
  return PLATFORM_LABEL[p] ?? p.slice(0, 2).toUpperCase()
}

export const ASSET_TYPE_LABEL: Record<string, string> = {
  model: '模型',
  dataset: '数据集',
  repo: '仓库',
  space: '应用',
}

export function assetTypeLabel(t: string | null | undefined): string {
  if (!t) return MISSING
  return ASSET_TYPE_LABEL[t] ?? t
}

/** 稳定的中位数 */
export function median(values: number[]): number | null {
  const arr = values.filter((v) => Number.isFinite(v)).sort((a, b) => a - b)
  if (arr.length === 0) return null
  const mid = Math.floor(arr.length / 2)
  return arr.length % 2 ? arr[mid] : (arr[mid - 1] + arr[mid]) / 2
}

/** 展示用的名称：优先短名 */
export function shortName(name: string | null | undefined): string {
  return name || MISSING
}
