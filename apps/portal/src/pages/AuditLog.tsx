import { Download, FileClock, LoaderCircle, Search, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError, exportAudit, getAuditStats, listAudit, verifyAuditChain } from '../api'
import { EmptyState, PageHeader, Pagination, Select, SkeletonRows, SortHeader, Tabs } from '../components/ui'
import type { SortDirection } from '../components/ui'
import { useDebounced } from '../hooks'
import { eventLabel, formatDateTime, formatShortDateTime, relativeTime, targetLabel } from '../format'
import type { AuditChain, AuditEvent, AuditStats, Page, TenantContext } from '../types'

type Outcome = 'all' | 'success' | 'failure'

// Event families; the API matches an exact action or everything under a prefix.
const CATEGORIES: { value: string; label: string }[] = [
  { value: '', label: 'Every kind of event' },
  { value: 'auth', label: 'Sign-ins and passwords' },
  { value: 'release', label: 'Releases and decisions' },
  { value: 'evidence', label: 'Security scans' },
  { value: 'deployment', label: 'Deployments' },
  { value: 'rollout', label: 'Rollouts' },
  { value: 'monitoring', label: 'Monitoring and alerts' },
  { value: 'project', label: 'Projects and ownership' },
  { value: 'team', label: 'Teams' },
  { value: 'user', label: 'Members' },
  { value: 'organization', label: 'Organizations' },
]

const PROBLEMS: Record<AuditChain['problems'][number]['problem'], string> = {
  modified: 'An event was edited',
  missing_before: 'Events are missing just before',
  out_of_order: 'Events are out of order',
  relinked: 'An event was re-linked',
  head_mismatch: 'Events were removed from the end, ending',
}

export function AuditLogPage({ context, version, onUnauthorized }: { context: TenantContext; version: number; onUnauthorized: () => void }) {
  const [query, setQuery] = useState('')
  const search = useDebounced(query.trim())
  const [outcome, setOutcome] = useState<Outcome>('all')
  const [category, setCategory] = useState('')
  const [direction, setDirection] = useState<SortDirection>('desc')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const [data, setData] = useState<Page<AuditEvent> | null>(null)
  const [stats, setStats] = useState<AuditStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [chain, setChain] = useState<AuditChain | null>(null)
  const [checking, setChecking] = useState(false)
  const [exporting, setExporting] = useState<'json' | 'csv' | null>(null)
  const [refetch, setRefetch] = useState(0)

  const scopeKey = `${outcome}|${category}|${search}|${direction}|${pageSize}`
  const [lastScope, setLastScope] = useState(scopeKey)
  if (lastScope !== scopeKey) {
    setLastScope(scopeKey)
    setPage(1)
  }

  useEffect(() => {
    let cancelled = false
    const scope = { q: search || null, action: category || null }
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true)
    Promise.all([
      listAudit(context, { ...scope, outcome: outcome === 'all' ? null : outcome, order: direction === 'asc' ? 'oldest' : 'newest', limit: pageSize, offset: (page - 1) * pageSize }),
      getAuditStats(context, scope),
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
        setError(reason instanceof ApiError ? reason.message : 'The audit log could not be loaded.')
      })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [context, outcome, category, search, direction, page, pageSize, version, refetch, onUnauthorized])

  async function checkIntegrity() {
    setChecking(true)
    try {
      setChain(await verifyAuditChain(context))
      // Verification seals pending events and records itself, so the list has changed.
      setRefetch((value) => value + 1)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The audit trail could not be verified.')
    } finally {
      setChecking(false)
    }
  }

  async function download(format: 'json' | 'csv') {
    setExporting(format)
    try {
      await exportAudit(context, format, { q: search || null, action: category || null, outcome: outcome === 'all' ? null : outcome })
      setRefetch((value) => value + 1)
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'The export could not be created.')
    } finally {
      setExporting(null)
    }
  }

  const scoped = Boolean(search || category || outcome !== 'all')

  return (
    <>
      <PageHeader
        title="Audit log"
        description="A permanent record of who did what in your organization, and when. Every entry is sealed into a hash chain, so any later edit or deletion is detectable."
        actions={<>
          <button type="button" className="button button--secondary" onClick={() => void checkIntegrity()} disabled={checking}>{checking ? <LoaderCircle className="spin" /> : <ShieldCheck />} Verify integrity</button>
          <button type="button" className="button button--secondary" onClick={() => void download('json')} disabled={exporting !== null} title="Includes the chain hashes; verify it offline with python -m verideploy.security.audit_chain verify">{exporting === 'json' ? <LoaderCircle className="spin" /> : <Download />} Export JSON</button>
          <button type="button" className="button button--ghost" onClick={() => void download('csv')} disabled={exporting !== null}>{exporting === 'csv' ? <LoaderCircle className="spin" /> : <Download />} CSV</button>
        </>}
      />
      {chain && (chain.valid ? (
        <p className="inline-alert inline-alert--success page-alert" role="status">
          <ShieldCheck aria-hidden="true" />
          <span><strong>The audit trail is intact.</strong> {chain.sealed_events} sealed events verified; chain head <code className="code-chip">{chain.head_hash.slice(0, 12)}</code> at #{chain.head_sequence}.{chain.unsealed_events ? ` ${chain.unsealed_events} newer event${chain.unsealed_events === 1 ? ' is' : 's are'} waiting to be sealed.` : ''}</span>
        </p>
      ) : (
        <div className="inline-alert inline-alert--danger page-alert" role="alert">
          <ShieldAlert aria-hidden="true" />
          <div>
            <strong>The audit trail has been altered.</strong>
            <ul className="chain-problems">
              {chain.problems.map((problem, index) => <li key={index}>{PROBLEMS[problem.problem]} at event #{problem.sequence}</li>)}
            </ul>
            <span>Export the trail and compare it with an earlier export to see what changed.</span>
          </div>
        </div>
      ))}
      <section className="card card--flush card--fill" aria-label="Audit events">
        <div className="card__tabs">
          <Tabs
            label="Filter by outcome"
            value={outcome}
            onChange={setOutcome}
            items={[
              { value: 'all', label: 'All events', count: stats?.all },
              { value: 'success', label: 'Succeeded', count: stats?.success, tone: 'success' },
              { value: 'failure', label: 'Failed', count: stats?.failure, tone: 'danger' },
            ]}
          />
        </div>
        <div className="card__toolbar card__toolbar--split">
          <label className="search">
            <Search aria-hidden="true" />
            <span className="sr-only">Search audit events</span>
            <input type="search" placeholder="Search event, person or item" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <Select value={category} onChange={setCategory} label="Filter by kind of event" className="select--sm">
            {CATEGORIES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </Select>
        </div>
        {error ? (
          <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error}</p></div>
        ) : data === null ? (
          <div className="card__body"><SkeletonRows rows={6} label="Loading audit events" /></div>
        ) : data.total === 0 && !scoped ? (
          <div className="card__body"><EmptyState icon={<FileClock />} title="No audit events yet">Sign-ins, releases, policy checks and deployments are recorded here.</EmptyState></div>
        ) : data.total === 0 ? (
          <div className="card__body"><EmptyState icon={<Search />} title="No matching events">Try another search term, kind of event or outcome.</EmptyState></div>
        ) : (
          <div className={`table-page ${loading ? 'is-refreshing' : ''}`} aria-busy={loading}>
            <div className="table-wrap">
              <table className="data-table" aria-label="Audit events">
                <thead>
                  <tr>
                    <th scope="col">Event</th>
                    <th scope="col">Person</th>
                    <th scope="col" className="hide-sm">Item</th>
                    <th scope="col">Result</th>
                    <th scope="col" className="hide-sm">Seal</th>
                    <SortHeader label="Time" column="time" sort={{ column: 'time', direction }} onSort={() => setDirection((value) => (value === 'desc' ? 'asc' : 'desc'))} />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((event) => (
                    <tr key={event.id}>
                      <td><strong title={event.action}>{eventLabel(event.action)}</strong></td>
                      <td className="truncate">{event.actor_id}</td>
                      <td className="hide-sm muted nowrap">{targetLabel(event.target_type)} <code className="code-chip" title={event.target_id}>{event.target_id.slice(0, 8)}</code></td>
                      <td>{event.outcome === 'success' ? <span className="pill pill--success">Succeeded</span> : <span className="pill pill--danger">Failed</span>}</td>
                      <td className="hide-sm muted nowrap">{event.sequence ? <span title={event.event_hash ?? undefined}>#{event.sequence}</span> : <span title="Sealed within seconds by the background task">Pending</span>}</td>
                      <td className="muted nowrap"><time dateTime={event.occurred_at} title={`${formatDateTime(event.occurred_at)} (${relativeTime(event.occurred_at)})`}>{formatShortDateTime(event.occurred_at)}</time></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={pageSize} total={data.total} onPage={setPage} onPageSize={setPageSize} noun="events" />
          </div>
        )}
      </section>
    </>
  )
}
