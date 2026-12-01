import { useEffect, useImperativeHandle, useRef, forwardRef } from 'react'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { CHART_THEME, registerChartTheme } from '../theme/zjoss'

export type EChartHandle = { getInstance: () => echarts.ECharts | null }

type Props = {
  option: EChartsOption
  height: number
  ariaLabel?: string
  onClick?: (params: unknown) => void
}

/** ECharts 容器：统一主题、关闭动画、随容器尺寸重绘 */
export const EChart = forwardRef<EChartHandle, Props>(function EChart(
  { option, height, ariaLabel, onClick },
  ref,
) {
  const elRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<echarts.ECharts | null>(null)
  const clickRef = useRef(onClick)
  clickRef.current = onClick

  useEffect(() => {
    registerChartTheme()
    if (!elRef.current) return
    const chart = echarts.init(elRef.current, CHART_THEME, { renderer: 'canvas' })
    chartRef.current = chart
    chart.on('click', (p) => clickRef.current?.(p))
    const ro = new ResizeObserver(() => chart.resize())
    ro.observe(elRef.current)
    return () => {
      ro.disconnect()
      chart.dispose()
      chartRef.current = null
    }
  }, [])

  useEffect(() => {
    chartRef.current?.setOption(option, true)
  }, [option])

  useImperativeHandle(
    ref,
    () => ({ getInstance: () => chartRef.current }),
    [],
  )

  return <div ref={elRef} style={{ height, width: '100%' }} role="img" aria-label={ariaLabel} />
})
