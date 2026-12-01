import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import { ChartFrame } from '../components/ChartFrame'
import { C } from '../theme/zjoss'
import { fmtShare } from '../lib/format'
import type { SectorRow } from '../api/types'

type Props = {
  sectors: SectorRow[]
  snapshot?: string
}

const GROUPS = [
  { key: 'foundation', name: '通用基座', color: C.accent },
  { key: 'midstream', name: '通用能力组件', color: C.equip1 },
  { key: 'vertical', name: '415X 垂直赛道', color: C.ok },
] as const

function GroupChart({
  title,
  rows,
  total,
  color,
  snapshot,
}: {
  title: string
  rows: SectorRow[]
  total: number
  color: string
  snapshot?: string
}) {
  const option = useMemo<EChartsOption>(() => {
    const reversed = [...rows].reverse()
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 138, right: 120, top: 8, bottom: 24 },
      tooltip: { trigger: 'item' },
      xAxis: {
        type: 'value',
        axisLabel: { color: C.text2 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
      },
      yAxis: {
        type: 'category',
        data: reversed.map((r) => r.display_name),
        axisLabel: { color: C.text2, fontSize: 12 },
        axisLine: { lineStyle: { color: C.line } },
        axisTick: { show: false },
      },
      series: [
        {
          type: 'bar',
          data: reversed.map((r) => r.n_primary ?? 0),
          barMaxWidth: 14,
          itemStyle: { color },
          label: {
            show: true,
            position: 'right',
            color: C.text2,
            fontSize: 11,
            formatter: (p: { dataIndex: number }) => {
              const r = reversed[p.dataIndex]
              return `${r.n_primary ?? 0} 个`
            },
          },
        },
      ],
    }
  }, [rows, color])

  const sum = rows.reduce((acc, r) => acc + (r.n_primary ?? 0), 0)
  return (
    <ChartFrame
      title={title}
      subtitle={`${sum} 个模型，占全部 ${fmtShare(total ? sum / total : null)}`}
      option={option}
      height={Math.max(200, rows.length * 30 + 50)}
      snapshotId={snapshot}
      data={{
        headers: ['赛道', '模型数'],
        rows: rows.map((r) => [r.display_name, r.n_primary ?? 0]),
      }}
      sourceNote={`n=${sum} 个模型`}
    />
  )
}

export function LayerBars({ sectors, snapshot }: Props) {
  const total = useMemo(
    () => sectors.reduce((acc, r) => acc + (r.n_primary ?? 0), 0),
    [sectors],
  )
  const grouped = useMemo(() => {
    const map: Record<string, SectorRow[]> = {}
    for (const s of sectors) {
      const key = s.layer ?? 'vertical'
      ;(map[key] ??= []).push(s)
    }
    for (const k of Object.keys(map)) map[k].sort((a, b) => (b.n_primary ?? 0) - (a.n_primary ?? 0))
    return map
  }, [sectors])

  const unclassified = grouped.unclassified ?? []
  const unclassifiedN = unclassified.reduce((acc, r) => acc + (r.n_primary ?? 0), 0)

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        {GROUPS.map((g) => {
          const rows = (grouped[g.key] ?? []).filter((r) => (r.n_primary ?? 0) > 0)
          return (
            <GroupChart
              key={g.key}
              title={g.name}
              rows={rows}
              total={total}
              color={g.color}
              snapshot={snapshot}
            />
          )
        })}
      </div>
      <div className="card p-3 text-small text-text-2">
        未细分：<span className="num text-text-1">{unclassifiedN}</span> 个模型（
        {fmtShare(total ? unclassifiedN / total : null)}）。这部分包含论文实验微调、任务型小模型，
        以及现有中游子类无法归口的数据分析组件；不计入通用基座或 415X 赛道。
      </div>
    </div>
  )
}
