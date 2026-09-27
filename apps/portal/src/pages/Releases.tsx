import { Boxes, ChevronRight, Search } from 'lucide-react'
import { useState } from 'react'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, PageHeader, Pagination, SkeletonRows, SortHeader, Tabs, Timestamp } from '../components/ui'
import type { SortDirection, TabItem } from '../components/ui'
import { parseApiDate, shortDigest } from '../format'
import { href, matchesFilter, navigate } from '../router'
import type { ReleaseFilter } from '../router'
import { useTable } from '../table'
import type { Release, ReleaseState } from '../types'

type Column = 'created' | 'status' | 'author'

// Blocked first when sorting by status, because that is what needs attention.
const STATUS_ORDER: Record<ReleaseState, number> = { blocked: 0, warning: 1, evaluating: 2, evidence_pending: 3, approved: 4 }

const SORTERS: Record<Column, (release: Release) => string | number> = {
  created: (release) => parseApiDate(release.created_at).getTime(),
  status: (release) => -STATUS_ORDER[release.state],
  author: (release) => release.created_by.toLowerCase(),
}

const FILTERS: { value: ReleaseFilter; label: string; tone?: TabItem<ReleaseFilter>['tone'] }[] = [
  { value: 'all', label: 'All' },
  { value: 'approved', label: 'Approved', tone: 'success' },
  { value: 'warning', label: 'Needs review', tone: 'warning' },
  { value: 'blocked', label: 'Blocked', tone: 'danger' },
  { value: 'pending', label: 'Pending' },
]

type SortProps = { sort: { column: Column; direction: SortDirection }; onSort: (column: Column) => void }

export function ReleaseTable({ releases, caption, compact = false, sorting }: { releases: Release[]; caption: string; compact?: boolean; sorting?: SortProps }) {
  const extra = compact ? 'hide-always' : 'hide-sm'
  const header = (label: string, column: Column, className?: string) =>
    sorting ? <SortHeader label={label} column={column} sort={sorting.sort} onSort={sorting.onSort} className={className} /> : <th scope="col" className={className}>{label}</th>
  return (
    <div className="table-wrap">
      <table className="data-table data-table--interactive" aria-label={caption}>
        <thead>
          <tr>
            <th scope="col">Image</th>
            {header('Status', 'status')}
            <th scope="col">Commit</th>
            <th scope="col" className={extra}>Scan revision</th>
            {header('Author', 'author', extra)}
            {header('Created', 'created')}
            <th scope="col" className="cell-chevron"><span className="sr-only">Open</span></th>
          </tr>
        </thead>
        <tbody>
          {releases.map((release) => (
            <tr key={release.id} onClick={() => navigate(href.release(release.id))}>
              <td><a className="mono-link" href={href.release(release.id)} onClick={(event) => event.stopPropagation()} title={release.artifact_digest}>{shortDigest(release.artifact_digest)}</a></td>
              <td><StatusBadge state={release.state} /></td>
              <td><code className="code-chip">{release.commit_sha.slice(0, 7)}</code></td>
              <td className={`${extra} muted`}>{release.evidence_revision}</td>
              <td className={`${extra} muted truncate`}>{release.created_by}</td>
              <td className="muted nowrap"><Timestamp value={release.created_at} /></td>
              <td className="cell-chevron"><ChevronRight aria-hidden="true" /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function ReleasesPage({ releases, filter }: { releases: Release[] | null; filter: ReleaseFilter }) {
  const [query, setQuery] = useState('')
  const all = releases ?? []
  const needle = query.trim().toLowerCase()
  const visible = all
    .filter((release) => matchesFilter(release, filter))
    .filter((release) => !needle || [release.artifact_digest, release.commit_sha, release.created_by].some((value) => value.toLowerCase().includes(needle)))
  const table = useTable(visible, SORTERS, { column: 'created', direction: 'desc' }, 10)

  return (
    <>
      <PageHeader title="Releases" description="Every build submitted for release, with its security scan results and decision." />
      <section className="card card--flush card--fill" aria-label="Release list">
        <div className="card__tabs">
          <Tabs
            label="Filter by status"
            value={filter}
            items={FILTERS.map((option) => ({ ...option, count: all.filter((release) => matchesFilter(release, option.value)).length, href: href.releases(option.value) }))}
          />
        </div>
        <div className="card__toolbar">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search releases</span>
            <input type="search" placeholder="Search image, commit or author" value={query} onChange={(event) => { setQuery(event.target.value); table.resetPage() }} />
          </label>
        </div>
        {releases === null ? (
          <div className="card__body"><SkeletonRows rows={5} label="Loading releases" /></div>
        ) : all.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Boxes />} title="No releases yet">Use <strong>Run demo</strong> in the top bar to create your first release.</EmptyState></div>
        ) : visible.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching releases">Try another status or search term.</EmptyState></div>
        ) : (
          <>
            <ReleaseTable releases={table.rows} caption="Releases" sorting={{ sort: table.sort, onSort: table.onSort }} />
            <Pagination page={table.page} pageSize={table.pageSize} total={table.total} onPage={table.onPage} onPageSize={table.onPageSize} noun="releases" />
          </>
        )}
      </section>
    </>
  )
}
