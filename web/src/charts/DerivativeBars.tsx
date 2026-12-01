import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import { ChartFrame } from '../components/ChartFrame'
import { C } from '../theme/zjoss'
import { fmtInt, fmtShare } from '../lib/format'
import type { DerivativesData } from '../api/types'

type Props = {
  data: DerivativesData
  snapshot?: string
}

export function DerivativeBars({ data, snapshot }: Props) {
  const option = useMemo<EChartsOption>(() => {
    const rows = [...(data.sector_dist ?? [])].sort((a, b) => a.count - b.count)
    const total = rows.reduce((acc, r) => acc + r.count, 0)
    return {
      animation: false,
      backgroundColor: C.surface,
      grid: { left: 110, right: 90, top: 12, bottom: 28 },
      tooltip: { trigger: 'item' },
      xAxis: {
        type: 'value',
        axisLabel: { color: C.text2 },
        splitLine: { lineStyle: { color: C.lineSubtle } },
      },
      yAxis: {
        type: 'category',
        data: rows.map((r) => r.sector),
        axisLabel: { color: C.text2, fontSize: 12 },
        axisLine: { lineStyle: { color: C.line } },
        axisTick: { show: false },
      },
      series: [
        {
          type: 'bar',
          data: rows.map((r) => ({
            value: r.count,
            itemStyle: { color: r.sector === '其他' ? C.none : C.health1 },
          })),
          barMaxWidth: 16,
          label: {
            show: true,
            position: 'right',
            color: C.text2,
            fontSize: 11,
            formatter: () => '',
          },
        },
      ],
      graphic: [
        {
          type: 'text',
          right: 12,
          top: 4,
          style: {
            text: `非量化样本 ${fmtInt(total)} 条`,
            fill: C.text3,
            fontSize: 11,
          },
        },
      ],
    }
  }, [data.sector_dist])

  const quantShare = data.quantized_share === null ? null : data.quantized_share * 100
  const capped = data.capped_bases?.length ?? 0

  return (
    <div className="space-y-3">
      <ChartFrame
        title="外部衍生模型抽样（不计入省内自产模型坐标轴）"
        subtitle={`抽样 ${fmtInt(data.total)} 条去重衍生模型；量化版 ${fmtInt(data.quantized)} 条（${fmtShare(
          quantShare === null ? null : quantShare / 100,
        )}）；行业分布只统计非量化衍生模型`}
        option={option}
        height={Math.max(240, (data.sector_dist?.length ?? 0) * 34 + 60)}
        snapshotId={snapshot}
        data={{
          headers: ['行业', '非量化衍生模型数'],
          rows: (data.sector_dist ?? []).map((r) => [r.sector, r.count]),
        }}
        sourceNote={`${data.bases?.length ?? 0} 个基座，${capped} 个触及 200 条抽样上限`}
      />
      <div className="card p-3 text-small text-text-2 space-y-1">
        <div>
          抽样范围：15 个基座中的 14 个（剔除自身为 GGUF 量化变体的 Ling-3.0-tiny-GGUF），
          每个基座按下载量取前 200 条，经 hf-mirror 获取。
        </div>
        <div>
          偏差提示：Qwen 前 5 个基座中有 3 个视觉/多模态基座，DeepSeek-OCR 也是视觉基座，
          因此“视觉/多模态”占比明显受基座选择影响，不能直接外推为全部浙江基座衍生模型的结构。
        </div>
        <div>
          {capped} 个基座达到 200 条上限，其行业分布只代表“下载量前 200 条”，不是全量。
          量化版不进入行业分布，避免量化/格式转换淹没行业信号。
        </div>
      </div>
    </div>
  )
}
