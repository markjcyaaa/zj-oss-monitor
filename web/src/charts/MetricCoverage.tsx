import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import type { MetricStatus } from '../api/types'
import { ChartFrame } from '../components/ChartFrame'
import { StatusGlyph } from '../components/tags'
import { C } from '../theme/zjoss'
import { zh } from '../locales/zh'

export type CoverageItem = {
  metric_no: number
  name: string
  dim1: string
  status: MetricStatus
}

const DIMS = ['产业链自主可控', '技术创新能力', '创新生态成熟度']

const STATUS_COLOR: Record<
  MetricStatus,
  { fill: string; border: string; borderType: 'solid' | 'dashed' | 'dotted'; text: string }
> = {
  scored: { fill: C.accent, border: C.accent, borderType: 'solid', text: C.surface },
  proxy: { fill: C.accentBg, border: C.accent, borderType: 'dashed', text: C.accent },
  external: { fill: 'transparent', border: C.equip1, borderType: 'solid', text: C.text1 },
  manual: { fill: 'transparent', border: C.health1, borderType: 'dotted', text: C.text1 },
  missing: { fill: C.subtle, border: C.subtle, borderType: 'solid', text: C.text3 },
}

/** 24 项指标可测情况：三行（三维度）× 24 列 */
export function MetricCoverage({
  items,
  snapshot,
  sourceNote,
}: {
  items: CoverageItem[]
  snapshot?: string
  sourceNote?: string
}) {
  const option = useMemo<EChartsOption>(() => {
    const x = Array.from({ length: 24 }, (_, i) => String(i + 1))
    const data = items.map((it) => {
      const yi = DIMS.indexOf(it.dim1)
      const st = STATUS_COLOR[it.status] ?? STATUS_COLOR.missing
      return {
        value: [it.metric_no - 1, yi >= 0 ? yi : 0, it.metric_no],
        itemStyle: {
          color: st.fill,
          borderColor: st.border,
          borderWidth: 1,
          borderType: st.borderType,
          decal:
            it.status === 'proxy'
              ? {
                  symbol: 'rect',
                  symbolSize: 1,
                  color: C.accent,
                  dashArrayX: [1, 0],
                  dashArrayY: [2, 3],
                  rotation: Math.PI / 4,
                }
              : undefined,
        },
        label: {
          color: st.text,
          formatter: it.status === 'missing' ? '—' : String(it.metric_no),
        },
      }
    })
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 130, right: 16, top: 8, bottom: 24 },
      tooltip: {
        formatter: (p: unknown) => {
          const v = (p as { data: { value: number[] } }).data.value
          const it = items.find((m) => m.metric_no === v[2])
          if (!it) return ''
          return `${it.metric_no}　${it.name}<br/>维度：${it.dim1}<br/>状态：${zh.status[it.status]}`
        },
      },
      xAxis: {
        type: 'category',
        data: x,
        axisLabel: { color: C.text3, fontSize: 11 },
        axisLine: { lineStyle: { color: C.line } },
        axisTick: { show: false },
      },
      yAxis: {
        type: 'category',
        data: DIMS,
        axisLabel: { color: C.text2, fontSize: 12 },
        axisLine: { lineStyle: { color: C.line } },
        axisTick: { show: false },
      },
      series: [
        {
          type: 'heatmap',
          data,
          label: { show: true, fontSize: 10 },
          itemStyle: { borderColor: C.lineSubtle, borderWidth: 1 },
        },
      ],
    }
  }, [items])

  const table = useMemo(
    () => ({
      headers: ['序号', '指标', '维度', '状态'],
      rows: items.map((it) => [it.metric_no, it.name, it.dim1, zh.status[it.status]]),
    }),
    [items],
  )

  const legend = (
    <div className="flex flex-wrap items-center gap-4">
      {(['scored', 'proxy', 'missing'] as MetricStatus[]).map((s) => (
        <span key={s} className="inline-flex items-center gap-1">
          <StatusGlyph status={s} />
          {zh.status[s]}
        </span>
      ))}
    </div>
  )

  return (
    <ChartFrame
      title="24 项指标可测情况"
      subtitle="横轴为指标序号；图形区分直测、代理、缺失"
      option={option}
      height={170}
      data={table}
      snapshotId={snapshot}
      sourceNote={sourceNote ?? `n=${items.length}`}
      legend={legend}
    />
  )
}
