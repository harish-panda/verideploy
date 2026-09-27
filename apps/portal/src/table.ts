import { useMemo, useState } from 'react'
import type { SortDirection } from './components/ui'

/** Client-side sorting and paging for tables whose full data set is already loaded. */
export function useTable<T, K extends string>(rows: T[], sorters: Record<K, (row: T) => string | number>, initial: { column: NoInfer<K>; direction: SortDirection }, initialPageSize = 25) {
  const [sort, setSort] = useState<{ column: K; direction: SortDirection }>(initial)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(initialPageSize)

  const sorted = useMemo(() => {
    const key = sorters[sort.column]
    const factor = sort.direction === 'asc' ? 1 : -1
    return [...rows].sort((a, b) => {
      const left = key(a)
      const right = key(b)
      return left < right ? -factor : left > right ? factor : 0
    })
  }, [rows, sorters, sort])

  const pages = Math.max(1, Math.ceil(sorted.length / pageSize))
  // Clamp rather than reset in an effect, so shrinking a filtered list never shows an empty page.
  const current = Math.min(page, pages)

  return {
    rows: sorted.slice((current - 1) * pageSize, current * pageSize),
    total: sorted.length,
    sort,
    page: current,
    pageSize,
    onSort: (column: K) => {
      setSort((value) => ({ column, direction: value.column === column && value.direction === 'desc' ? 'asc' : 'desc' }))
      setPage(1)
    },
    onPage: setPage,
    onPageSize: (size: number) => { setPageSize(size); setPage(1) },
    resetPage: () => setPage(1),
  }
}
