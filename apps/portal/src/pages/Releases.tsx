import { Boxes, ChevronRight, Search, X, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError, getReleaseStats, listReleases, listTeams } from '../api'
import type { ReleaseQuery } from '../api'
import { StatusBadge } from '../components/StatusBadge'
import { EmptyState, PageHeader, Pagination, Select, SkeletonRows, SortHeader, Tabs, Timestamp } from '../components/ui'
import type { SortDirection, TabItem } from '../components/ui'
import { shortDigest } from '../format'
import { useDebounced } from '../hooks'
import { href, navigate } from '../router'
import type { ReleaseFilter } from '../router'
import type { Page, ReleaseListItem, ReleaseStats, Team, TenantContext } from '../types'

type Column = 'created' | 'status' | 'author'

const FILTERS: { value: ReleaseFilter; label: string; tone?: TabItem<ReleaseFilter>['tone'] }[] = [
  { value: 'all', label: 'All' },
  { value: 'approved', label: 'Approved', tone: 'success' },
  { value: 'warning', label: 'Needs review', tone: 'warning' },
  { value: 'blocked', label: 'Blocked', tone: 'danger' },
  { value: 'pending', label: 'Pending' },
]

type SortProps = { sort: { column: Column; direction: SortDirection }; onSort: (column: Column) => void }

export function ReleaseTable({ releases, caption, compact = false, sorting }: { releases: ReleaseListItem[]; caption: string; compact?: boolean; sorting?: SortProps }) {
  const extra = compact ? 'hide-always' : 'hide-sm'
  const header = (label: string, column: Column, className?: string) =>
    sorting ? <SortHeader label={label} column={column} sort={sorting.sort} onSort={sorting.onSort} className={className} /> : <th scope="col" className={className}>{label}</th>
  return (
    <div className="table-wrap">
      <table className="data-table data-table--interactive" aria-label={caption}>
        <thead>
          <tr>
            <th scope="col">Service</th>
            <th scope="col" className={compact ? 'hide-sm' : undefined}>Image</th>
            {header('Status', 'status')}
            <th scope="col" className={extra}>Commit</th>
            {header('Author', 'author', extra)}
            {header('Created', 'created')}
            <th scope="col" className="cell-chevron"><span className="sr-only">Open</span></th>
          </tr>
        </thead>
        <tbody>
          {releases.map((release) => (
            <tr key={release.id} onClick={() => navigate(href.release(release.id))}>
              <td>
                <a className="service-link" href={href.release(release.id)} onClick={(event) => event.stopPropagation()}>
                  <strong>{release.workload_name}</strong>
                  <small className="muted">{release.team_name ?? 'Shared'}</small>
                </a>
              </td>
              <td className={compact ? 'hide-sm' : undefined}><span className="mono-link" title={release.artifact_digest}>{shortDigest(release.artifact_digest)}</span></td>
              <td><StatusBadge state={release.state} /></td>
              <td className={extra}><code className="code-chip">{release.commit_sha.slice(0, 7)}</code></td>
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

function sortParam(sort: { column: Column; direction: SortDirection }): ReleaseQuery['sort'] {
  if (sort.column === 'status') return 'status'
  if (sort.column === 'author') return 'author'
  return sort.direction === 'asc' ? 'oldest' : 'newest'
}

export function ReleasesPage({ context, filter, team, workload, version, onUnauthorized }: { context: TenantContext; filter: ReleaseFilter; team: string | null; workload: string | null; version: number; onUnauthorized: () => void }) {
  const [query, setQuery] = useState('')
  const search = useDebounced(query.trim())
  const [sort, setSort] = useState<{ column: Column; direction: SortDirection }>({ column: 'created', direction: 'desc' })
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [data, setData] = useState<Page<ReleaseListItem> | null>(null)
  const [stats, setStats] = useState<ReleaseStats | null>(null)
  const [teams, setTeams] = useState<Team[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listTeams(context).then(setTeams).catch(() => setTeams([]))
  }, [context])

  // Any change of filter starts again from the first page.
  const scopeKey = `${filter}|${team}|${workload}|${search}|${sort.column}|${sort.direction}|${pageSize}`
  const [lastScope, setLastScope] = useState(scopeKey)
  if (lastScope !== scopeKey) {
    setLastScope(scopeKey)
    setPage(1)
  }

  useEffect(() => {
    let cancelled = false
    const scope = { team_id: team, workload_id: workload, q: search || null }
    // The previous page stays on screen, dimmed, while the next one loads.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true)
    Promise.all([
      listReleases(context, { ...scope, state: filter === 'all' ? null : filter, sort: sortParam(sort), limit: pageSize, offset: (page - 1) * pageSize }),
      getReleaseStats(context, scope),
    ])
      .then(([nextPage, nextStats]) => {
        if (cancelled) return
        setData(nextPage)
        setStats(nextStats)
        setError(null)
      })
      .catch((reason) => {
        if (cancelled) return
        if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
        setError(reason instanceof ApiError ? reason.message : 'Releases could not be loaded.')
      })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [context, filter, team, workload, search, sort, page, pageSize, version, onUnauthorized])

  const items = data?.items ?? []
  const serviceName = workload ? items.find((item) => item.workload_id === workload)?.workload_name ?? 'one service' : null
  const scoped = Boolean(team || workload || search)

  return (
    <>
      <PageHeader title="Releases" description="Every build submitted for release, with the service and team it belongs to, its security scan results and its decision." />
      <section className="card card--flush card--fill" aria-label="Release list">
        <div className="card__tabs">
          <Tabs
            label="Filter by status"
            value={filter}
            items={FILTERS.map((option) => ({ ...option, count: stats ? stats[option.value] : undefined, href: href.releases(option.value, { team, workload }) }))}
          />
        </div>
        <div className="card__toolbar card__toolbar--split">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search releases</span>
            <input type="search" placeholder="Search service, image, commit or author" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <div className="toolbar-filters">
            {workload && (
              <span className="filter-chip">
                Service: {serviceName}
                <a href={href.releases(filter, { team })} aria-label="Show releases of every service"><X aria-hidden="true" /></a>
              </span>
            )}
            <Select value={team ?? ''} onChange={(value) => navigate(href.releases(filter, { team: value || null, workload }))} label="Filter by team" className="select--sm">
              <option value="">All teams</option>
              {teams.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              <option value="shared">Shared</option>
            </Select>
          </div>
        </div>
        {error ? (
          <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p></div>
        ) : data === null ? (
          <div className="card__body"><SkeletonRows rows={5} label="Loading releases" /></div>
        ) : data.total === 0 && !scoped && filter === 'all' ? (
          <div className="card__body"><EmptyState icon={<Boxes />} title="No releases yet">Use <strong>Run demo</strong> in the top bar to create your first release.</EmptyState></div>
        ) : data.total === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching releases">Try another status, team or search term.</EmptyState></div>
        ) : (
          <div className={`table-page ${loading ? 'is-refreshing' : ''}`} aria-busy={loading}>
            <ReleaseTable
              releases={items}
              caption="Releases"
              sorting={{
                sort,
                onSort: (column) => setSort((current) => ({ column, direction: current.column === column && current.direction === 'desc' ? 'asc' : 'desc' })),
              }}
            />
            <Pagination page={page} pageSize={pageSize} total={data.total} onPage={setPage} onPageSize={setPageSize} noun="releases" />
          </div>
        )}
      </section>
    </>
  )
}
