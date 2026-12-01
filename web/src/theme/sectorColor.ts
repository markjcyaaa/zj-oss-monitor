/* 赛道取色（spec 13.3.1）。不得写死赛道 ID，仅 general_foundation / unclassified 例外。 */

export type SectorLike = { sector_id: string; cluster_4?: string | null }

/** 四大产业群 → 色相档位（来自 tokens.css） */
const CLUSTER_HUES: Record<string, string[]> = {
  新一代信息技术: ['--it-1', '--it-2'],
  高端装备: ['--equip-1', '--equip-2', '--equip-3'],
  现代消费与健康: ['--health-1', '--health-2'],
  绿色石化与新材料: ['--chem-1'],
}

/** CSS 变量名 → 十六进制（ECharts 画布需要真实色值） */
const TOKEN_HEX: Record<string, string> = {
  '--it-1': '#1F4E8C',
  '--it-2': '#3F7FD0',
  '--equip-1': '#0B6E66',
  '--equip-2': '#1F9488',
  '--equip-3': '#5E8F1F',
  '--health-1': '#8A3A88',
  '--health-2': '#B8559F',
  '--chem-1': '#B3540E',
  '--none': '#7B8494',
}

export type SectorColorEntry = { token: string; hex: string; hatch: boolean }

let warned = false

/** 依据接口返回的赛道清单生成稳定的取色表 */
export function buildSectorColorMap(sectors: SectorLike[]): Map<string, SectorColorEntry> {
  const map = new Map<string, SectorColorEntry>()
  const byCluster = new Map<string, SectorLike[]>()
  for (const s of sectors) {
    const c = s.cluster_4 || '未归类'
    const arr = byCluster.get(c) || []
    arr.push(s)
    byCluster.set(c, arr)
  }
  for (const [cluster, list] of byCluster) {
    const hues = CLUSTER_HUES[cluster] || ['--none']
    const sorted = [...list].sort((a, b) => a.sector_id.localeCompare(b.sector_id))
    sorted.forEach((s, i) => {
      if (s.sector_id === 'general_foundation') {
        map.set(s.sector_id, { token: '--it-1', hex: TOKEN_HEX['--it-1'], hatch: false })
        return
      }
      if (s.sector_id === 'unclassified') {
        map.set(s.sector_id, { token: '--none', hex: TOKEN_HEX['--none'], hatch: false })
        return
      }
      const token = hues[i % hues.length]
      const hatch = i >= hues.length
      if (hatch && !warned) {
        warned = true
        console.warn('[sectorColor] 同色相档位不足，已循环取色并叠加斜线纹理')
      }
      map.set(s.sector_id, { token, hex: TOKEN_HEX[token], hatch })
    })
  }
  return map
}

/** 兜底取色：未在映射表中的赛道按未分类处理 */
export function sectorHex(map: Map<string, SectorColorEntry>, sectorId: string): string {
  return (map.get(sectorId) || { hex: TOKEN_HEX['--none'] }).hex
}

/** 产业群主色（气泡图按主体所属产业群着色） */
export function clusterHex(cluster: string | null | undefined): string {
  return TOKEN_HEX[clusterToken(cluster)]
}

export function clusterToken(cluster: string | null | undefined): string {
  const name = cluster ?? ''
  if (CLUSTER_HUES[name]) return CLUSTER_HUES[name][0]
  // 主体的 cluster_4 可能是复合值，如“新一代信息技术 / 现代消费与健康”
  const hit = Object.keys(CLUSTER_HUES).find((k) => name.includes(k))
  return hit ? CLUSTER_HUES[hit][0] : '--none'
}

export function sectorToken(map: Map<string, SectorColorEntry>, sectorId: string): string {
  return (map.get(sectorId) || { token: '--none' }).token
}

/** 供 ECharts 使用的斜线纹理 */
export function hatchPattern(color: string) {
  return {
    color,
    type: 'pattern' as const,
    pattern: { symbol: 'rect', width: 6, height: 6, pathData: 'M0,6L6,0', color },
  }
}
