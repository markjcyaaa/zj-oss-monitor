import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import type { SectorRow } from '../api/types'
import { ChartFrame } from '../components/ChartFrame'
import type { SectorColorEntry } from '../theme/sectorColor'
import { C } from '../theme/zjoss'
import { fmtShare } from '../lib/format'

const CLUSTER_ORDER = ['新一代信息技术', '高端装备', '现代消费与健康', '绿色石化与新材料']

type Props = {
  sectors: SectorRow[]
  mode: 'primary' | 'multi'
  colorMap: Map<string, SectorColorEntry>
  snapshot?: string
}

export function SectorBars({ sectors, mode, colorMap, snapshot }: Props) {
  const rows = useMemo(() => {
    const val = (s: SectorRow) => (mode === 'primary' ? s.n_primary ?? 0 : s.n_multi ?? 0)
    const total = sectors.reduce((acc, s) => acc + val(s), 0)
    const sorted = [...sectors].sort((a, b) => {
      const ca = CLUSTER_ORDER.indexOf(a.cluster_4 ?? '')
      const cb = CLUSTER_ORDER.indexOf(b.cluster_4 ?? '')
      const oa = ca < 0 ? 99 : ca
      const ob = cb < 0 ? 99 : cb
      if (oa !== ob) return oa - ob
      return val(b) - val(a)
    })
    // 样本不足的赛道排最后
    const normal = sorted.filter((s) => !s.low_sample)
    const low = sorted.filter((s) => s.low_sample)
    const ordered = [...normal, ...low]
    return ordered.map((s, i) => {
      const v = val(s)
      const first = i === 0 || ordered[i - 1].cluster_4 !== s.cluster_4
      return { s, v, share: total > 0 ? v / total : 0, first }
    })
  }, [sectors, mode])

  const option = useMemo<EChartsOption>(() => {
    const reversed = [...rows].reverse()
    const categories = reversed.map((r) => r.s.display_name)
    const data = reversed.map((r) => {
      const entry = colorMap.get(r.s.sector_id)
      const color = entry?.hex ?? C.none
      const parts = [`${r.v} 个`, fmtShare(r.share), `${r.s.n_entities ?? '—'} 家`]
      if (r.s.low_sample) parts.push('样本不足')
      if (r.s.gap_flag) parts.push('供给缺口')
      return {
        value: r.v,
        itemStyle: {
          color: r.s.low_sample ? C.accentBg : color,
          borderColor: color,
          borderWidth: 1,
          decal: r.s.low_sample
            ? {
                symbol: 'rect',
                symbolSize: 1,
                color: color,
                dashArrayX: [1, 0],
                dashArrayY: [2, 4],
                rotation: Math.PI / 4,
              }
            : undefined,
        },
        label: { show: true, position: 'right' as const, formatter: parts.join(' · '), fontSize: 11, color: C.text2 },
      }
    })
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 150, right: 220, top: 12, bottom: 28 },
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const { dataIndex } = p as { dataIndex: number }
          const r = reversed[dataIndex]
          if (!r) return ''
          return [
            `<b>${r.s.display_name}</b>`,
            `产业群：${r.s.cluster_4 ?? '—'}`,
            `模型数：${r.v}`,
            `占比：${fmtShare(r.share)}`,
            `涉及主体：${r.s.n_entities ?? '—'} 家`,
          ].join('<br/>')
        },
      },
      xAxis: {
        type: 'value',
        axisLabel: { color: C.text2, fontSize: 12 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
      },
      yAxis: {
        type: 'category',
        data: categories,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: C.line } },
        axisLabel: {
          interval: 0,
          fontSize: 12,
          color: C.text2,
          rich: {
            group: { fontSize: 12, fontWeight: 600, color: C.text1, lineHeight: 18 },
            name: { fontSize: 12, color: C.text2, lineHeight: 16 },
          },
          formatter: (_value: string, index: number) => {
            const r = reversed[index]
            if (!r) return ''
            if (r.first) return `{group|${r.s.cluster_4 ?? '未归类'}}\n{name|${r.s.display_name}}`
            return `{name|　${r.s.display_name}}`
          },
        },
      },
      series: [
        {
          type: 'bar',
          data,
          barMaxWidth: 14,
        },
      ],
    }
  }, [rows, colorMap])

  const table = useMemo(
    () => ({
      headers: ['产业群', '赛道', '模型数', '占比', '涉及主体数', '样本不足', '供给缺口'],
      rows: rows.map((r) => [
        r.s.cluster_4 ?? '—',
        r.s.display_name,
        r.v,
        fmtShare(r.share),
        r.s.n_entities ?? null,
        r.s.low_sample ? '是' : '否',
        r.s.gap_flag ? '是' : '否',
      ]),
    }),
    [rows],
  )

  const height = Math.max(240, rows.length * 34 + 40)

  return (
    <ChartFrame
      title={mode === 'primary' ? '赛道供给（主赛道）' : '赛道供给（含副赛道）'}
      subtitle="条末标注模型数、占比、涉及主体数；斜线纹理为样本不足"
      option={option}
      height={height}
      data={table}
      snapshotId={snapshot}
      sourceNote={`n=${rows.length} 个赛道`}
    />
  )
}
