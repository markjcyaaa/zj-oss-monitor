import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import { ChartFrame } from '../components/ChartFrame'
import { C } from '../theme/zjoss'
import type { FilingsData } from '../api/types'

type Props = {
  data: FilingsData
  snapshot?: string
}

export function FilingsOverview({ data, snapshot }: Props) {
  const yearOption = useMemo<EChartsOption>(() => {
    const rows = data.by_year ?? []
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 44, right: 24, top: 20, bottom: 32 },
      tooltip: { trigger: 'axis' },
      xAxis: {
        type: 'category',
        data: rows.map((r) => (r.year ? String(r.year) : '未识别')),
        axisLabel: { color: C.text2 },
        axisLine: { lineStyle: { color: C.line } },
        axisTick: { show: false },
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: C.text2 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
      },
      series: [
        {
          type: 'bar',
          data: rows.map((r) => r.count),
          barMaxWidth: 36,
          itemStyle: { color: C.accent },
          label: { show: true, position: 'top', color: C.text2, fontSize: 11 },
        },
      ],
    }
  }, [data.by_year])

  const cityOption = useMemo<EChartsOption>(() => {
    const rows = [...(data.by_city ?? [])].sort((a, b) => a.count - b.count)
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 90, right: 40, top: 12, bottom: 24 },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      xAxis: {
        type: 'value',
        axisLabel: { color: C.text2 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
      },
      yAxis: {
        type: 'category',
        data: rows.map((r) => r.city),
        axisLabel: { color: C.text2, fontSize: 12 },
        axisLine: { lineStyle: { color: C.line } },
        axisTick: { show: false },
      },
      series: [
        {
          type: 'bar',
          data: rows.map((r) => ({
            value: r.count,
            itemStyle: { color: r.city === '未识别' ? C.none : C.accent },
          })),
          barMaxWidth: 16,
          label: { show: true, position: 'right', color: C.text2, fontSize: 11 },
        },
      ],
    }
  }, [data.by_city])

  return (
    <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
      <ChartFrame
        title="备案/登记公告：按年份"
        subtitle={`共 ${data.total} 条；2024-2026 年浙江省网信办公告`}
        option={yearOption}
        height={260}
        snapshotId={snapshot}
        data={{
          headers: ['年份', '条数'],
          rows: (data.by_year ?? []).map((r) => [r.year ? String(r.year) : '未识别', r.count]),
        }}
        sourceNote={`n=${data.total} 条`}
      />
      <ChartFrame
        title="备案/登记公告：按城市"
        subtitle="按单位名称识别城市；“未识别”单列，不补 0"
        option={cityOption}
        height={Math.max(260, (data.by_city?.length ?? 0) * 24 + 40)}
        snapshotId={snapshot}
        data={{
          headers: ['城市', '条数'],
          rows: (data.by_city ?? []).map((r) => [r.city, r.count]),
        }}
        sourceNote={`n=${data.total} 条`}
      />
    </div>
  )
}
