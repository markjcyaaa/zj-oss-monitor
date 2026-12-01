import { useState } from 'react'
import {
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type OnChangeFn,
  type SortingState,
  type VisibilityState,
} from '@tanstack/react-table'
import { Columns3, Download, ChevronLeft, ChevronRight } from 'lucide-react'
import { Popover } from './Popover'
import { EmptyState } from './states'
import { zh } from '../locales/zh'

type Props<T> = {
  data: T[]
  columns: ColumnDef<T, unknown>[]
  rowKey: (row: T) => string
  pageSize?: number
  sorting?: SortingState
  onSortingChange?: OnChangeFn<SortingState>
  manualPagination?: boolean
  total?: number
  page?: number
  onPageChange?: (page: number) => void
  onRowClick?: (row: T) => void
  onExport?: (rows: T[]) => void
  emptyAction?: React.ReactNode
  className?: string
}

export function DataTable<T>({
  data,
  columns,
  rowKey,
  pageSize = 50,
  sorting,
  onSortingChange,
  manualPagination = false,
  total,
  page = 1,
  onPageChange,
  onRowClick,
  onExport,
  emptyAction,
  className,
}: Props<T>) {
  const [internalSorting, setInternalSorting] = useState<SortingState>([])
  const [columnVisibility, setColumnVisibility] = useState<VisibilityState>({})

  const table = useReactTable({
    data,
    columns,
    state: {
      sorting: sorting ?? internalSorting,
      columnVisibility,
    },
    onSortingChange: onSortingChange ?? setInternalSorting,
    onColumnVisibilityChange: setColumnVisibility,
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: manualPagination ? undefined : getPaginationRowModel(),
    manualPagination,
    pageCount: manualPagination && total ? Math.max(1, Math.ceil(total / pageSize)) : undefined,
    getRowId: (row) => rowKey(row),
    initialState: { pagination: { pageSize, pageIndex: 0 } },
  })

  const rows = table.getRowModel().rows
  const totalRows = manualPagination ? (total ?? data.length) : table.getFilteredRowModel().rows.length
  const pageCount = manualPagination
    ? Math.max(1, Math.ceil((total ?? 0) / pageSize))
    : table.getPageCount()
  const currentPage = manualPagination ? page : table.getState().pagination.pageIndex + 1

  const exportRows = manualPagination
    ? data
    : table.getPrePaginationRowModel().rows.map((r) => r.original)

  return (
    <div className={className}>
      <div className="flex items-center justify-between gap-2 mb-2 no-print">
        <div className="text-small text-text-3">
          {zh.common.total} {totalRows} {zh.common.rows}
        </div>
        <div className="flex items-center gap-2">
          {onExport && (
            <button type="button" className="btn" onClick={() => onExport(exportRows)}>
              <Download size={12} aria-hidden /> {zh.common.exportCsv}
            </button>
          )}
          <Popover
            width={240}
            label="显示列"
            trigger={
              <span className="btn">
                <Columns3 size={12} aria-hidden /> 显示列
              </span>
            }
          >
            <div className="flex flex-col gap-1">
              {table.getAllLeafColumns().map((col) => (
                <label key={col.id} className="flex items-center gap-2 text-small">
                  <input
                    type="checkbox"
                    checked={col.getIsVisible()}
                    onChange={col.getToggleVisibilityHandler()}
                  />
                  <span>
                    {typeof col.columnDef.header === 'string' ? col.columnDef.header : col.id}
                  </span>
                </label>
              ))}
            </div>
          </Popover>
        </div>
      </div>

      <div className="overflow-auto border border-line-subtle rounded-tag max-h-[70vh]">
        <table className="table-base table-sticky-first">
          <thead>
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((h) => {
                  const canSort = h.column.getCanSort()
                  return (
                    <th
                      key={h.id}
                      className={h.column.columnDef.meta && (h.column.columnDef.meta as { num?: boolean }).num ? 'num' : undefined}
                      aria-sort={
                        h.column.getIsSorted() === 'asc'
                          ? 'ascending'
                          : h.column.getIsSorted() === 'desc'
                            ? 'descending'
                            : 'none'
                      }
                    >
                      {canSort ? (
                        <button
                          type="button"
                          className="inline-flex items-center gap-1 text-small text-text-2"
                          onClick={h.column.getToggleSortingHandler()}
                        >
                          {flexRender(h.column.columnDef.header, h.getContext())}
                          <span className="text-text-3">
                            {h.column.getIsSorted() === 'asc'
                              ? '↑'
                              : h.column.getIsSorted() === 'desc'
                                ? '↓'
                                : ''}
                          </span>
                        </button>
                      ) : (
                        flexRender(h.column.columnDef.header, h.getContext())
                      )}
                    </th>
                  )
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={r.id}
                onClick={onRowClick ? () => onRowClick(r.original) : undefined}
                className={onRowClick ? 'cursor-pointer' : undefined}
              >
                {r.getVisibleCells().map((cell) => {
                  const meta = cell.column.columnDef.meta as { num?: boolean } | undefined
                  return (
                    <td key={cell.id} className={meta?.num ? 'num' : undefined}>
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <EmptyState action={emptyAction} />}
      </div>

      <div className="flex items-center justify-between gap-2 mt-2 no-print">
        <div className="text-small text-text-3">
          {zh.common.page} {currentPage} / {pageCount}
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            className="btn"
            disabled={currentPage <= 1}
            onClick={() => {
              if (manualPagination) onPageChange?.(currentPage - 1)
              else table.previousPage()
            }}
          >
            <ChevronLeft size={12} aria-hidden /> {zh.common.prev}
          </button>
          <button
            type="button"
            className="btn"
            disabled={currentPage >= pageCount}
            onClick={() => {
              if (manualPagination) onPageChange?.(currentPage + 1)
              else table.nextPage()
            }}
          >
            {zh.common.next} <ChevronRight size={12} aria-hidden />
          </button>
        </div>
      </div>
    </div>
  )
}
