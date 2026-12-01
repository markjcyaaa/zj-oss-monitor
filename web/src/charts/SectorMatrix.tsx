import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import type { EntityRow, MatrixCell, SectorRow } from '../api/types'
import { ChartFrame } from '../components/ChartFrame'
import { SEQ_COLORS, C } from '../theme/zjoss'

type Props = {
  sectors: SectorRow[]
  cells: MatrixCell[]
  entities: EntityRow[]
  snapshot?: string
  onCellClick?: (sectorId: string, entityId: string) => void
}

export function SectorMatrix({ sectors, cells, entities, snapshot, onCellClick }: Props) {
  const { matrix, ySectors, xEntities } = useMemo(() => {
    const totals = new Map<string, number>()
    for (const c of cells) totals.set(c.entity_id, (totals.get(c.entity_id) ?? 0) + c.n_primary)
    const entName = new Map(entities.map((e) => [e.entity_id, e.entity_name]))
    const xEntities = [...totals.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([id]) => ({ id, name: entName.get(id) ?? id }))

    const sectorTotals = new Map<string, number>()
    for (const s of sectors) sectorTotals.set(s.sector_id, s.n_primary ?? 0)
    const ySectors = [...sectors]
      .filter((s) => (sectorTotals.get(s.sector_id) ?? 0) > 0)
      .sort((a, b) => {
        const ca = a.cluster_4 ?? ''
        const cb = b.cluster_4 ?? ''
        if (ca !== cb) return ca.localeCompare(cb, 'zh')
        return (b.n_primary ?? 0) - (a.n_primary ?? 0)
      })

    const key = (s: string, e: string) => `${s}||${e}`
    const matrix = new Map<string, number>()
    for (const c of cells) matrix.set(key(c.sector_id, c.entity_id), c.n_primary)
    return { matrix, ySectors, xEntities }
  }, [cells, sectors, entities])

  const maxV = Math.max(0, ...[...matrix.values()])

  const { pieces, thresholds } = useMemo(() => {
    const positives = [...matrix.values()].filter((v) => v > 0).sort((a, b) => a - b)
    if (positives.length === 0) return { pieces: [], thresholds: [] as number[] }
    const q = (p: number) => positives[Math.min(positives.length - 1, Math.floor(p * positives.length))]
    const bounds = [1, q(0.2), q(0.4), q(0.6), q(0.8), maxV]
    const uniq = Array.from(new Set(bounds)).sort((a, b) => a - b)
    const pcs = [] as Array<{ min: number; max: number; color: string; label: string }>
    const colors = SEQ_COLORS.slice(0, Math.max(1, uniq.length - 1))
    for (let i = 0; i < uniq.length - 1; i++) {
      const min = uniq[i]
      const max = uniq[i + 1]
      pcs.push({
        min,
        max,
        color: colors[Math.min(i, colors.length - 1)],
        label: min === max ? String(min) : `${min}–${max}`,
      })
    }
    return { pieces: pcs, thresholds: uniq }
  }, [matrix, maxV])

  const option = useMemo<EChartsOption>(() => {
    const yCats = ySectors.map((s) => s.display_name)
    const xCats = xEntities.map((e) => e.name)
    const heat: Array<{ value: [number, number, number]; label: { color: string } }> = []
    const zeros: Array<{ value: [number, number] }> = []
    ySectors.forEach((s, yi) => {
      xEntities.forEach((e, xi) => {
        const v = matrix.get(`${s.sector_id}||${e.id}`) ?? 0
        if (v > 0) {
          const binIdx = Math.max(
            0,
            thresholds.findIndex((t, i) => i < thresholds.length - 1 && v >= t && v < thresholds[i + 1]),
          )
          const labelColor = binIdx >= 3 ? C.surface : C.text1
          heat.push({ value: [xi, yi, v], label: { color: labelColor } })
        } else {
          zeros.push({ value: [xi, yi] })
        }
      })
    })
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 150, right: 24, top: 28, bottom: 96 },
      tooltip: {
        formatter: (p: unknown) => {
          const d = p as { data: { value: [number, number, number?] } }
          const [xi, yi, v] = d.data.value
          return `${xCats[xi]} × ${yCats[yi]}<br/>模型数：${v ?? 0}`
        },
      },
      xAxis: {
        type: 'category',
        data: xCats,
        axisLabel: { color: C.text2, fontSize: 12, rotate: 30, interval: 0 },
        axisLine: { lineStyle: { color: C.line } },
        splitArea: { show: false },
      },
      yAxis: {
        type: 'category',
        data: yCats,
        axisLabel: { color: C.text2, fontSize: 12, interval: 0 },
        axisLine: { lineStyle: { color: C.line } },
        splitArea: { show: false },
      },
      visualMap: {
        type: 'piecewise',
        dimension: 2,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        textStyle: { color: C.text3, fontSize: 12 },
        pieces: pieces.map((p) => ({ ...p, color: p.color })),
        itemWidth: 16,
        itemHeight: 10,
      },
      series: [
        {
          type: 'heatmap',
          data: heat,
          label: { show: true, fontSize: 11, formatter: (p: unknown) => String((p as { value: number[] }).value[2]) },
          itemStyle: { borderColor: C.surface, borderWidth: 1 },
          emphasis: { itemStyle: { borderColor: C.text1, borderWidth: 1 } },
        },
        {
          type: 'scatter',
          data: zeros,
          symbolSize: 5,
          itemStyle: { color: C.lineSubtle },
          silent: false,
          tooltip: { show: false },
        },
      ],
    }
  }, [matrix, ySectors, xEntities, pieces, thresholds])

  const table = useMemo(() => {
    const rows: Array<Array<string | number>> = []
    for (const s of ySectors) {
      for (const e of xEntities) {
        const v = matrix.get(`${s.sector_id}||${e.id}`) ?? 0
        if (v > 0) rows.push([e.name, s.display_name, v])
      }
    }
    return { headers: ['主体', '赛道', '主赛道模型数'], rows }
  }, [matrix, ySectors, xEntities])

  const height = Math.max(300, ySectors.length * 26 + 120)

  return (
    <ChartFrame
      title="赛道 × 主体矩阵"
      subtitle="格内为主赛道模型数；0 显示为浅灰圆点；色阶按分位数分档；点击单元格查看资产"
      option={option}
      height={height}
      data={table}
      snapshotId={snapshot}
      sourceNote={`n=${ySectors.length} 赛道 × ${xEntities.length} 主体`}
      legend={
        pieces.length > 0 ? `色阶（模型数）：${pieces.map((p) => p.label).join(' / ')}` : undefined
      }
      onClick={(params) => {
        const p = params as { data?: { value?: unknown[] } }
        const v = p.data?.value
        if (!v || v.length < 2) return
        const xi = Number(v[0])
        const yi = Number(v[1])
        const ent = xEntities[xi]
        const sec = ySectors[yi]
        if (ent && sec && onCellClick) onCellClick(sec.sector_id, ent.id)
      }}
    />
  )
}
