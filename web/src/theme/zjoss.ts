import * as echarts from 'echarts'

/* 统一 ECharts 主题（spec 13.10）：浅色、无动画、只留横向网格线 */

export const CHART_THEME = 'zjoss'

/** 图表用色板：唯一色值来源（与 tokens.css 一致），组件不得另行写死色值 */
export const C = {
  text1: '#1B2330',
  text2: '#556070',
  text3: '#636D7D',
  line: '#C9CFD8',
  lineSubtle: '#E4E7EC',
  accent: '#1F4E8C',
  accentBg: '#EAF1FA',
  none: '#7B8494',
  surface: '#FFFFFF',
  subtle: '#F0F2F5',
  warnFg: '#7A4F00',
  warnBg: '#FFF4D6',
  ok: '#1E6B4A',
  danger: '#9B2C2C',
  equip1: '#0B6E66',
  health1: '#8A3A88',
} as const

export const SERIES_COLORS = [
  '#1F4E8C',
  '#3F7FD0',
  '#0B6E66',
  '#1F9488',
  '#5E8F1F',
  '#8A3A88',
  '#B8559F',
  '#B3540E',
  '#7B8494',
]

export const SEQ_COLORS = ['#EEF3FA', '#C9DAF0', '#93B7E2', '#3F74B5', '#1F4E8C']

const theme = {
  color: SERIES_COLORS,
  backgroundColor: C.surface,
  textStyle: {
    fontFamily:
      '-apple-system, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Segoe UI", sans-serif',
    fontSize: 12,
    color: C.text2,
  },
  title: { textStyle: { color: C.text1, fontSize: 14, fontWeight: 600 } },
  legend: { textStyle: { color: C.text2, fontSize: 12 } },
  tooltip: {
    backgroundColor: C.surface,
    borderColor: C.line,
    borderWidth: 1,
    textStyle: { color: C.text1, fontSize: 12 },
  },
  categoryAxis: {
    axisLine: { lineStyle: { color: C.line } },
    axisTick: { show: false },
    axisLabel: { color: C.text2, fontSize: 12 },
    splitLine: { show: false },
  },
  valueAxis: {
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: C.text2, fontSize: 12 },
    splitLine: { lineStyle: { color: C.lineSubtle } },
  },
}

let registered = false
export function registerChartTheme() {
  if (registered) return
  echarts.registerTheme(CHART_THEME, theme)
  registered = true
}

export const FONT_SANS =
  '-apple-system, "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", "Segoe UI", sans-serif'

/** 图表基础配置：关闭动画、白底、统一字号 */
export function baseChartOption() {
  return {
    animation: false,
    backgroundColor: C.surface,
    textStyle: { fontFamily: FONT_SANS, fontSize: 12, color: C.text2, lineHeight: 18 },
  }
}
