import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import type { EntityRow } from '../api/types'
import { ChartFrame } from '../components/ChartFrame'
import { clusterHex } from '../theme/sectorColor'
import { C } from '../theme/zjoss'
import { median } from '../lib/format'

export type AxisKey = 'dim1' | 'dim2' | 'dim3' | 'models' | 'datasets' | 'recent'

export const AXIS_LABELS: Record<AxisKey, string> = {
  dim1: '产业链自主可控',
  dim2: '技术创新能力',
  dim3: '创新生态成熟度',
  models: '模型数',
  datasets: '数据集数',
  recent: '近 90 天发布数',
}

const COUNT_KEYS: AxisKey[] = ['models', 'datasets', 'recent']

export function axisValue(e: EntityRow, key: AxisKey): number | null {
  switch (key) {
    case 'models':
      return e.n_models ?? 0
    case 'datasets':
      return e.n_datasets ?? 0
    case 'recent':
      return e.n_recent_90d ?? 0
    default: {
      const s = e.scores?.[AXIS_LABELS[key]]
      return s && s.score !== null && s.score !== undefined ? s.score : null
    }
  }
}

type Props = {
  entities: EntityRow[]
  xKey: AxisKey
  yKey: AxisKey
  sizeKey?: AxisKey
  snapshot?: string
  onPick?: (entityId: string) => void
}

export function ScatterEntities({ entities, xKey, yKey, sizeKey = 'models', snapshot, onPick }: Props) {
  const xCount = COUNT_KEYS.includes(xKey)
  const yCount = COUNT_KEYS.includes(yKey)

  const points = useMemo(() => {
    return entities
      .map((e) => {
        const x = axisValue(e, xKey)
        const y = axisValue(e, yKey)
        if (x === null || y === null) return null
        if (xCount && x <= 0) return null
        if (yCount && y <= 0) return null
        const size = axisValue(e, sizeKey) ?? 0
        return { e, x, y, size }
      })
      .filter((p): p is { e: EntityRow; x: number; y: number; size: number } => p !== null)
  }, [entities, xKey, yKey, sizeKey, xCount, yCount])

  const maxSize = Math.max(1, ...points.map((p) => p.size))
  const medX = median(points.map((p) => p.x))
  const medY = median(points.map((p) => p.y))

  const option = useMemo<EChartsOption>(() => {
    const data = points.map((p) => ({
      name: p.e.entity_name,
      value: [p.x, p.y, p.size, p.e.entity_id, p.e.cluster_4 ?? '未归类'],
      itemStyle: { color: clusterHex(p.e.cluster_4), opacity: 0.75 },
      label: {
        show: true,
        position: 'right' as const,
        formatter: p.e.entity_name,
        fontSize: 11,
        color: C.text2,
      },
    }))
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 56, right: 24, top: 24, bottom: 44 },
      tooltip: {
        trigger: 'item',
        formatter: (params: unknown) => {
          const p = params as { data: { value: [number, number, number, string, string] } }
          const v = p.data.value
          return [
            `<b>${v[3]}</b>`,
            `${AXIS_LABELS[xKey]}：${v[0]}`,
            `${AXIS_LABELS[yKey]}：${v[1]}`,
            `模型数：${v[2]}`,
            `产业群：${v[4]}`,
          ].join('<br/>')
        },
      },      xAxis: {
        type: xCount ? 'log' : 'value',
        name: xCount ? `${AXIS_LABELS[xKey]}（对数）` : AXIS_LABELS[xKey],
        nameLocation: 'middle',
        nameGap: 28,
        nameTextStyle: { color: C.text2, fontSize: 12 },
        min: xCount ? undefined : 0,
        max: xCount ? undefined : 100,
        axisLabel: { color: C.text2, fontSize: 12 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
        axisLine: { lineStyle: { color: C.line } },
      },
      yAxis: {
        type: yCount ? 'log' : 'value',
        name: yCount ? `${AXIS_LABELS[yKey]}（对数）` : AXIS_LABELS[yKey],
        nameLocation: 'middle',
        nameGap: 40,
        nameTextStyle: { color: C.text2, fontSize: 12 },
        min: yCount ? undefined : 0,
        max: yCount ? undefined : 100,
        axisLabel: { color: C.text2, fontSize: 12 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
        axisLine: { lineStyle: { color: C.line } },
      },
      series: [
        {
          type: 'scatter',
          data,
          symbolSize: (val: unknown) => {
            const arr = val as number[]
            return 8 + Math.sqrt(arr[2] / maxSize) * 28
          },
          emphasis: { scale: 1.2 },
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { type: 'dashed', color: C.none, width: 1 },
            label: { show: false },
            data: [
              ...(medX !== null ? [{ xAxis: medX }] : []),
              ...(medY !== null ? [{ yAxis: medY }] : []),
            ],
          },
        },
      ],
    }
  }, [points, xKey, yKey, xCount, yCount, maxSize, medX, medY])

  const table = useMemo(
    () => ({
      headers: ['主体', AXIS_LABELS[xKey], AXIS_LABELS[yKey], AXIS_LABELS[sizeKey], '产业群'],
      rows: points.map((p) => [
        p.e.entity_name,
        Number(p.x.toFixed(1)),
        Number(p.y.toFixed(1)),
        p.size,
        p.e.cluster_4 ?? '未归类',
      ]),
    }),
    [points, xKey, yKey, sizeKey],
  )

  const missing = entities
    .filter((e) => {
      const x = axisValue(e, xKey)
      const y = axisValue(e, yKey)
      return x === null || y === null || (xCount && x <= 0) || (yCount && y <= 0)
    })
    .map((e) => e.entity_name)

  return (
    <div className="space-y-2">
      <ChartFrame
        title="主体位置"
        subtitle={`横轴：${AXIS_LABELS[xKey]}　纵轴：${AXIS_LABELS[yKey]}　气泡：${AXIS_LABELS[sizeKey]}　颜色：产业群　虚线：中位数`}
        option={option}
        height={420}
        data={table}
        snapshotId={snapshot}
        sourceNote={`n=${points.length}`}
        onClick={(params) => {
          const p = params as { data?: { value?: unknown[] } }
          const v = p.data?.value
          if (v && typeof v[3] === 'string' && onPick) onPick(v[3])
        }}
      />
      {missing.length > 0 && (
        <div className="text-small text-text-3">
          以下主体缺少所选坐标的可测项，未画入图中：
          {missing.join('、')}
          <span>（可测项不足）</span>
        </div>
      )}
    </div>
  )
}
