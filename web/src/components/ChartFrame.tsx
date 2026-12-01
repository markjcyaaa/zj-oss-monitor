import { useRef, useState, type ReactNode } from 'react'
import type { EChartsOption } from 'echarts'
import { Download, Table2, ImageDown } from 'lucide-react'
import { EChart, type EChartHandle } from './EChart'
import { FONT_SANS, C } from '../theme/zjoss'
import { downloadCsv, downloadDataUrl, type CsvCell } from '../lib/export'
import { zh } from '../locales/zh'

export type ChartDataTable = { headers: string[]; rows: CsvCell[][] }

type Props = {
  title: string
  subtitle?: string
  option: EChartsOption
  height?: number
  data?: ChartDataTable
  sourceNote?: string
  snapshotId?: string | null
  actions?: ReactNode
  className?: string
  legend?: ReactNode
  onClick?: (params: unknown) => void
}

/** 把标题、口径副标题、来源行一起绘进导出图片（2 倍像素、白底） */
async function exportChart(
  chart: NonNullable<ReturnType<EChartHandle['getInstance']>>,
  title: string,
  subtitle: string,
  source: string,
): Promise<string> {
  const scale = 2
  const pad = 24
  const headerH = subtitle ? 64 : 46
  const footerH = 28
  const w = chart.getWidth()
  const h = chart.getHeight()
  const raw = chart.getDataURL({ type: 'png', pixelRatio: 1, backgroundColor: C.surface })
  const img = new Image()
  await new Promise<void>((resolve, reject) => {
    img.onload = () => resolve()
    img.onerror = () => reject(new Error('图表图片生成失败'))
    img.src = raw
  })
  const canvas = document.createElement('canvas')
  canvas.width = (w + pad * 2) * scale
  canvas.height = (h + headerH + footerH + pad) * scale
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('无法创建画布')
  ctx.scale(scale, scale)
  ctx.fillStyle = C.surface
  ctx.fillRect(0, 0, w + pad * 2, h + headerH + footerH + pad)
  ctx.fillStyle = C.text1
  ctx.font = `600 14px ${FONT_SANS}`
  ctx.fillText(title, pad, 26)
  if (subtitle) {
    ctx.fillStyle = C.text2
    ctx.font = `12px ${FONT_SANS}`
    ctx.fillText(subtitle, pad, 46)
  }
  ctx.drawImage(img, pad, headerH, w, h)
  ctx.fillStyle = C.text3
  ctx.font = `12px ${FONT_SANS}`
  ctx.fillText(source, pad, headerH + h + 18)
  return canvas.toDataURL('image/png')
}

export function ChartFrame({
  title,
  subtitle,
  option,
  height = 300,
  data,
  sourceNote,
  snapshotId,
  actions,
  className,
  legend,
  onClick,
}: Props) {
  const chartRef = useRef<EChartHandle>(null)
  const [showData, setShowData] = useState(false)
  const [exporting, setExporting] = useState(false)

  const source = `${zh.chart.source} ｜ ${zh.chart.snapshot} ${snapshotId ?? '—'} ｜ ${
    sourceNote ?? zh.chart.n
  }`

  const onExportImage = async () => {
    const chart = chartRef.current?.getInstance()
    if (!chart) return
    setExporting(true)
    try {
      const url = await exportChart(chart, title, subtitle ?? '', source)
      downloadDataUrl(title.replace(/[\\/:*?"<>|]/g, '_'), url)
    } catch (e) {
      console.error(e)
    } finally {
      setExporting(false)
    }
  }

  return (
    <section className={'card ' + (className ?? '')}>
      <header className="flex items-start justify-between gap-2 px-4 pt-3 pb-1">
        <div className="min-w-0">
          <h2 className="text-h2 text-text-1">{title}</h2>
          {subtitle && <div className="text-small text-text-3 mt-0.5">{subtitle}</div>}
        </div>
        <div className="flex items-center gap-2 flex-shrink-0 no-print">
          {actions}
          {data && (
            <button
              type="button"
              className="btn"
              onClick={() => setShowData((v) => !v)}
              aria-pressed={showData}
            >
              <Table2 size={12} aria-hidden /> {zh.common.viewData}
            </button>
          )}
          <button type="button" className="btn" onClick={onExportImage} disabled={exporting}>
            <ImageDown size={12} aria-hidden /> {zh.common.exportImage}
          </button>
        </div>
      </header>
      <div className="px-2 pb-1">
        <EChart ref={chartRef} option={option} height={height} ariaLabel={title} onClick={onClick} />
      </div>
      {legend && <div className="px-4 pb-2 text-small text-text-3">{legend}</div>}
      {showData && data && (
        <div className="px-4 pb-2">
          <div className="flex justify-end mb-1">
            <button
              type="button"
              className="btn"
              onClick={() => downloadCsv(title, data.headers, data.rows)}
            >
              <Download size={12} aria-hidden /> {zh.common.exportCsv}
            </button>
          </div>
          <div className="overflow-auto max-h-[320px] border border-line-subtle rounded-tag">
            <table className="table-base">
              <thead>
                <tr>
                  {data.headers.map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r, i) => (
                  <tr key={i}>
                    {r.map((c, j) => (
                      <td key={j} className={typeof c === 'number' ? 'num' : undefined}>
                        {c === null || c === undefined ? '—' : String(c)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      <footer className="px-4 pb-2 text-small text-text-3 truncate" title={source}>
        {source}
      </footer>
    </section>
  )
}
