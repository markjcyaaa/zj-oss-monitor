import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import { ChartFrame } from '../components/ChartFrame'
import { SERIES_COLORS, C } from '../theme/zjoss'

export type TrendSeries = {
  name: string
  points: Array<[string, number | null]>
}

type Props = {
  title: string
  subtitle?: string
  series: TrendSeries[]
  yName?: string
  height?: number
  snapshot?: string
  sourceNote?: string
  xName?: string
}

/** 通用折线图：关闭动画，只保留横向网格线 */
export function TrendLine({
  title,
  subtitle,
  series,
  yName,
  height = 280,
  snapshot,
  sourceNote,
  xName,
}: Props) {
  const categories = useMemo(
    () => Array.from(new Set(series.flatMap((s) => s.points.map((p) => p[0])))),
    [series],
  )

  const option = useMemo<EChartsOption>(() => {
    const data = series.map((s, idx) => ({
      name: s.name,
      type: 'line' as const,
      smooth: false,
      connectNulls: false,
      symbol: 'circle',
      symbolSize: 5,
      lineStyle: { width: 1.5, color: SERIES_COLORS[idx % SERIES_COLORS.length] },
      itemStyle: { color: SERIES_COLORS[idx % SERIES_COLORS.length] },
      data: categories.map((c) => {
        const hit = s.points.find((p) => p[0] === c)
        return hit ? hit[1] : null
      }),
    }))
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 48, right: 24, top: 28, bottom: 40 },
      legend: series.length > 1 ? { top: 0, textStyle: { color: C.text2, fontSize: 12 } } : undefined,
      tooltip: { trigger: 'axis', axisPointer: { type: 'line' } },
      xAxis: {
        type: 'category',
        data: categories,
        name: xName,
        nameLocation: 'middle',
        nameGap: 26,
        nameTextStyle: { color: C.text2, fontSize: 12 },
        axisLabel: { color: C.text2, fontSize: 12 },
        axisLine: { lineStyle: { color: C.line } },
      },
      yAxis: {
        type: 'value',
        name: yName,
        nameTextStyle: { color: C.text2, fontSize: 12 },
        axisLabel: { color: C.text2, fontSize: 12 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
      },
      series: data,
    }
  }, [series, categories, yName, xName])

  const table = useMemo(
    () => ({
      headers: [xName ?? '分类', ...series.map((s) => s.name)],
      rows: categories.map((c) => [
        c,
        ...series.map((s) => {
          const hit = s.points.find((p) => p[0] === c)
          return hit ? hit[1] : null
        }),
      ]),
    }),
    [categories, series, xName],
  )

  return (
    <ChartFrame
      title={title}
      subtitle={subtitle}
      option={option}
      height={height}
      data={table}
      snapshotId={snapshot}
      sourceNote={sourceNote}
    />
  )
}
