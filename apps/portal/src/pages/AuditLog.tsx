import { FileClock, Search } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, PageHeader, Pagination, SkeletonRows, SortHeader, Tabs } from '../components/ui'
import { eventLabel, formatDateTime, formatShortDateTime, parseApiDate, relativeTime, targetLabel } from '../format'
import { useTable } from '../table'
import type { AuditEvent } from '../types'

type Outcome = 'all' | 'success' | 'failure'
type Column = 'time' | 'event' | 'actor'

const SORTERS: Record<Column, (event: AuditEvent) => string | number> = {
  time: (event) => parseApiDate(event.occurred_at).getTime(),
  event: (event) => eventLabel(event.action).toLowerCase(),
  actor: (event) => event.actor_id.toLowerCase(),
}

export function AuditLogPage({ audit }: { audit: AuditEvent[] | null }) {
  const [query, setQuery] = useState('')
  const [outcome, setOutcome] = useState<Outcome>('all')
  const all = audit ?? []
  const needle = query.trim().toLowerCase()
  const failed = all.filter((event) => event.outcome !== 'success').length
  const events = all.filter((event) =>
    (outcome === 'all' || (outcome === 'success') === (event.outcome === 'success')) &&
    (!needle || [eventLabel(event.action), event.action, event.actor_id, targetLabel(event.target_type), event.target_id].some((value) => value.toLowerCase().includes(needle))),
  )
  const table = useTable(events, SORTERS, { column: 'time', direction: 'desc' })

  return (
    <>
      <PageHeader title="Audit log" description="A permanent record of who did what in your organization, and when. Entries cannot be edited." />
      <section className="card card--flush card--fill" aria-label="Audit events">
        <div className="card__tabs">
          <Tabs
            label="Filter by outcome"
            value={outcome}
            onChange={(value) => { setOutcome(value); table.resetPage() }}
            items={[
              { value: 'all', label: 'All events', count: all.length },
              { value: 'success', label: 'Succeeded', count: all.length - failed, tone: 'success' },
              { value: 'failure', label: 'Failed', count: failed, tone: 'danger' },
            ]}
          />
        </div>
        <div className="card__toolbar">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search audit events</span>
            <input type="search" placeholder="Search event, person or item" value={query} onChange={(event) => { setQuery(event.target.value); table.resetPage() }} />
          </label>
        </div>
        {audit === null ? (
          <div className="card__body"><SkeletonRows rows={6} label="Loading audit events" /></div>
        ) : all.length === 0 ? (
          <div className="card__body"><EmptyState icon={<FileClock />} title="No audit events yet">Sign-ins, releases, policy checks and deployments are recorded here.</EmptyState></div>
        ) : events.length === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching events">Try another search term or outcome.</EmptyState></div>
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table" aria-label="Audit events">
                <thead>
                  <tr>
                    <SortHeader label="Event" column="event" sort={table.sort} onSort={table.onSort} />
                    <SortHeader label="Person" column="actor" sort={table.sort} onSort={table.onSort} />
                    <th scope="col" className="hide-sm">Item</th>
                    <th scope="col">Result</th>
                    <SortHeader label="Time" column="time" sort={table.sort} onSort={table.onSort} />
                  </tr>
                </thead>
                <tbody>
                  {table.rows.map((event) => (
                    <tr key={event.id}>
                      <td><strong title={event.action}>{eventLabel(event.action)}</strong></td>
                      <td className="truncate">{event.actor_id}</td>
                      <td className="hide-sm muted nowrap">{targetLabel(event.target_type)} <code className="code-chip" title={event.target_id}>{event.target_id.slice(0, 8)}</code></td>
                      <td>{event.outcome === 'success' ? <span className="pill pill--success">Succeeded</span> : <span className="pill pill--danger">Failed</span>}</td>
                      <td className="muted nowrap"><time dateTime={event.occurred_at} title={`${formatDateTime(event.occurred_at)} (${relativeTime(event.occurred_at)})`}>{formatShortDateTime(event.occurred_at)}</time></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={table.page} pageSize={table.pageSize} total={table.total} onPage={table.onPage} onPageSize={table.onPageSize} noun="events" />
          </>
        )}
      </section>
    </>
  )
}
