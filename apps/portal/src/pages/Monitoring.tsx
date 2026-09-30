import { Activity, BellRing, CheckCircle2, LoaderCircle, Radar, RotateCcw, Search, Table2, TriangleAlert, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { acknowledgeAlert, ApiError, configureMonitoring, getServiceMonitoring, listMonitorAlerts, listMonitoredServices, monitorRuntimeLab } from '../api'
import { WorkloadTypePill } from '../components/Catalog'
import { HealthBadge, SeverityBadge } from '../components/Health'
import { Sparkline, TimeSeriesChart } from '../components/TimeSeriesChart'
import type { ChartMarker, ChartPoint } from '../components/TimeSeriesChart'
import { Card, EmptyState, PageHeader, Select, SkeletonRows, Tabs, Timestamp } from '../components/ui'
import { ALERT_KIND_LABELS, formatMb, formatMs, formatPercent, formatRate, formatShortDateTime, relativeTime, shortDigest } from '../format'
import { canManageMembers } from '../roles'
import { href } from '../router'
import type { MonitorAlert, MonitoringWindow, MonitorTargetUpdate, PortalRole, ServiceHealth, ServiceHealthEntry, ServiceMonitoringDetail, TenantContext } from '../types'

const REFRESH_MS = 30_000
const CAN_ACT: PortalRole[] = ['platform_admin', 'tenant_admin', 'developer', 'approver']
const CAN_CONFIGURE: PortalRole[] = ['platform_admin', 'tenant_admin', 'developer']
const dash = (value: number | null, format: (value: number) => string) => (value === null ? '—' : format(value))

/** Poll while the page is open; a refetch keeps the previous render on screen. */
function usePolling(load: () => Promise<void>) {
  useEffect(() => {
    // Fetching server state is the intended external synchronization for this page.
    void load()
    const timer = window.setInterval(() => { if (document.visibilityState !== 'hidden') void load() }, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [load])
}

function errorText(reason: unknown, fallback: string) {
  return reason instanceof ApiError ? reason.message : fallback
}

type HealthFilter = 'all' | ServiceHealth | 'attention'

export function MonitoringPage({ context, view, onUnauthorized }: { context: TenantContext; view: 'services' | 'alerts'; onUnauthorized: () => void }) {
  const [services, setServices] = useState<ServiceHealthEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [updatedAt, setUpdatedAt] = useState<string | null>(null)
  const [filter, setFilter] = useState<HealthFilter>('all')
  const [team, setTeam] = useState('')
  const [query, setQuery] = useState('')
  const [registering, setRegistering] = useState(false)

  const load = useCallback(async () => {
    try {
      setServices(await listMonitoredServices(context))
      setUpdatedAt(new Date().toISOString())
      setError(null)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError(errorText(reason, 'Monitoring data could not be loaded.'))
    }
  }, [context, onUnauthorized])
  usePolling(load)

  async function registerRuntimeLab() {
    setRegistering(true)
    try {
      setServices(await monitorRuntimeLab(context))
      setError(null)
    } catch (reason) {
      setError(errorText(reason, 'The runtime lab could not be registered.'))
    } finally {
      setRegistering(false)
    }
  }

  const all = services ?? []
  const count = (status: HealthFilter) => all.filter((item) => matches(item, status)).length
  const teams = [...new Map(all.filter((item) => item.workload.team_id).map((item) => [item.workload.team_id!, item.workload.team_name!])).entries()]
  const needle = query.trim().toLowerCase()
  const visible = all
    .filter((item) => matches(item, filter))
    .filter((item) => !team || (team === 'shared' ? item.workload.team_id === null : item.workload.team_id === team))
    .filter((item) => !needle || [item.workload.name, item.workload.project_name, item.workload.team_name ?? ''].some((value) => value.toLowerCase().includes(needle)))
  const activeAlerts = all.reduce((sum, item) => sum + item.open_alerts, 0)
  const admin = canManageMembers(context.role)

  return (
    <>
      <PageHeader
        title="Monitoring"
        description="How every released service is performing, checked against its objectives. Problems that start right after a deploy point back to the release that caused them."
        meta={updatedAt ? <span className="meta-item" aria-live="polite">Refreshes every 30 seconds · updated {relativeTime(updatedAt)}</span> : undefined}
        actions={admin ? <button type="button" className="button button--secondary" onClick={() => void registerRuntimeLab()} disabled={registering}>{registering ? <LoaderCircle className="spin" /> : <Radar />} Monitor the runtime lab</button> : undefined}
      />
      <section className="kpi-grid" aria-label="Monitoring summary">
        <Tile label="Monitored services" value={services ? String(all.length) : '—'} detail="With objectives set" icon={<Activity />} tone="neutral" />
        <Tile label="Healthy" value={services ? String(count('healthy')) : '—'} detail="Meeting every objective" icon={<CheckCircle2 />} tone="success" />
        <Tile label="Need attention" value={services ? String(count('attention')) : '—'} detail="Degraded or down" icon={<TriangleAlert />} tone={count('attention') ? 'danger' : 'neutral'} />
        <Tile label="Active alerts" value={services ? String(activeAlerts) : '—'} detail="Open or acknowledged" icon={<BellRing />} tone={activeAlerts ? 'warning' : 'neutral'} />
      </section>
      <div className="section-tabs">
        <Tabs
          label="Monitoring view"
          value={view}
          items={[
            { value: 'services', label: 'Services', count: services ? all.length : undefined, href: href.monitoring('services') },
            { value: 'alerts', label: 'Alerts', count: services ? activeAlerts : undefined, tone: 'warning', href: href.monitoring('alerts') },
          ]}
        />
      </div>
      {error && <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p>}
      {view === 'alerts' ? (
        <AlertsView context={context} onUnauthorized={onUnauthorized} onChange={() => void load()} />
      ) : (
        <section className="card card--flush" aria-label="Monitored services">
          <div className="card__tabs">
            <Tabs<HealthFilter>
              label="Filter by health"
              value={filter}
              onChange={setFilter}
              items={[
                { value: 'all', label: 'All', count: count('all') },
                { value: 'attention', label: 'Need attention', count: count('attention'), tone: 'danger' },
                { value: 'healthy', label: 'Healthy', count: count('healthy'), tone: 'success' },
                { value: 'no_data', label: 'No data', count: count('no_data') },
              ]}
            />
          </div>
          <div className="card__toolbar card__toolbar--split">
            <label className="search">
              <Search aria-hidden="true" />
              <span className="sr-only">Search services</span>
              <input type="search" placeholder="Search service, project or team" value={query} onChange={(event) => setQuery(event.target.value)} />
            </label>
            <Select value={team} onChange={setTeam} label="Filter by team" className="select--sm">
              <option value="">All teams</option>
              {teams.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              <option value="shared">Shared</option>
            </Select>
          </div>
          {services === null && !error ? (
            <div className="card__body"><SkeletonRows rows={4} label="Loading monitored services" /></div>
          ) : all.length === 0 ? (
            <div className="card__body">
              <EmptyState
                icon={<Radar />}
                title="No services are monitored yet"
                action={admin ? <button type="button" className="button button--primary" onClick={() => void registerRuntimeLab()} disabled={registering}><Radar /> Monitor the runtime lab</button> : undefined}
              >
                Deployed demo releases report here automatically. Teams can also add a health and metrics URL to any service, or push measurements from their pipeline.
              </EmptyState>
            </div>
          ) : visible.length === 0 ? (
            <div className="card__body"><EmptyState icon={<Search />} title="No matching services">Try another health filter, team or search term.</EmptyState></div>
          ) : (
            <div className="table-wrap">
              <table className="data-table" aria-label="Service health">
                <thead>
                  <tr>
                    <th scope="col">Service</th>
                    <th scope="col">Health</th>
                    <th scope="col" className="num">Availability</th>
                    <th scope="col" className="num">p95 latency</th>
                    <th scope="col" className="num hide-sm">Errors</th>
                    <th scope="col" className="num hide-sm">Traffic</th>
                    <th scope="col" className="hide-md">Last hour</th>
                    <th scope="col" className="hide-md">Running release</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((item) => (
                    <tr key={item.workload.id}>
                      <td>
                        <a className="service-link" href={href.service(item.workload.id)}>
                          <strong>{item.workload.name}</strong>
                          <small className="muted">{item.workload.team_name ?? 'Shared'} · {item.workload.project_name}</small>
                        </a>
                      </td>
                      <td>
                        <span className="health-cell"><HealthBadge status={item.status} />{item.open_alerts > 0 && <small className="muted">{item.open_alerts} alert{item.open_alerts === 1 ? '' : 's'}</small>}</span>
                      </td>
                      <td className="num">{dash(item.summary.availability_percent, (value) => formatPercent(value))}</td>
                      <td className="num">{dash(item.summary.p95_latency_ms, formatMs)}</td>
                      <td className="num hide-sm">{dash(item.summary.error_rate_percent, (value) => formatPercent(value))}</td>
                      <td className="num hide-sm">{formatRate(item.summary.requests_per_minute)}</td>
                      <td className="hide-md"><Sparkline values={item.sparkline} label={`Latency trend for ${item.workload.name} over the last hour`} /></td>
                      <td className="hide-md">
                        {item.current_release
                          ? <a className="mono-link" href={href.release(item.current_release.release_id)} title={item.current_release.artifact_digest}>{shortDigest(item.current_release.artifact_digest)}</a>
                          : <span className="muted">Not deployed</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </>
  )
}

function matches(item: ServiceHealthEntry, filter: HealthFilter) {
  if (filter === 'all') return true
  if (filter === 'attention') return item.status === 'degraded' || item.status === 'down'
  return item.status === filter
}

function Tile({ label, value, detail, icon, tone }: { label: string; value: string; detail: ReactNode; icon: ReactNode; tone: string }) {
  return (
    <div className={`kpi kpi--${tone} kpi--static`}>
      <span className="kpi__label"><span className="kpi__icon" aria-hidden="true">{icon}</span>{label}</span>
      <strong className="kpi__value">{value}</strong>
      <small>{detail}</small>
    </div>
  )
}

function AlertsView({ context, onUnauthorized, onChange }: { context: TenantContext; onUnauthorized: () => void; onChange: () => void }) {
  const [state, setState] = useState<'active' | 'resolved'>('active')
  const [alerts, setAlerts] = useState<MonitorAlert[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setAlerts(await listMonitorAlerts(context, state))
      setError(null)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError(errorText(reason, 'Alerts could not be loaded.'))
    }
  }, [context, state, onUnauthorized])
  usePolling(load)

  return (
    <section className="card card--flush" aria-label="Alerts">
      <div className="card__tabs">
        <Tabs label="Filter alerts" value={state} onChange={(value) => { setAlerts(null); setState(value) }} items={[{ value: 'active', label: 'Active' }, { value: 'resolved', label: 'Resolved' }]} />
      </div>
      {error ? (
        <div className="card__body"><p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error} <button className="text-button" onClick={() => void load()}>Retry</button></p></div>
      ) : alerts === null ? (
        <div className="card__body"><SkeletonRows rows={3} label="Loading alerts" /></div>
      ) : alerts.length === 0 ? (
        <div className="card__body"><EmptyState icon={<CheckCircle2 />} title={state === 'active' ? 'No active alerts' : 'No resolved alerts yet'}>{state === 'active' ? 'Every monitored service is meeting its objectives.' : 'Alerts move here when their service recovers.'}</EmptyState></div>
      ) : (
        <AlertTable context={context} alerts={alerts} showService onAcknowledged={(alert) => { setAlerts((current) => (current ?? []).map((item) => (item.id === alert.id ? alert : item))); onChange() }} />
      )}
    </section>
  )
}

function AlertTable({ context, alerts, showService, onAcknowledged }: { context: TenantContext; alerts: MonitorAlert[]; showService: boolean; onAcknowledged: (alert: MonitorAlert) => void }) {
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const canAct = context.role ? CAN_ACT.includes(context.role) : false

  async function acknowledge(alert: MonitorAlert) {
    setBusy(alert.id)
    setError(null)
    try {
      onAcknowledged(await acknowledgeAlert(context, alert.id))
    } catch (reason) {
      setError(errorText(reason, 'The alert could not be acknowledged.'))
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      {error && <p className="inline-alert inline-alert--danger card__notice" role="alert"><XCircle aria-hidden="true" />{error}</p>}
      <div className="table-wrap">
        <table className="data-table" aria-label="Monitoring alerts">
          <thead>
            <tr>
              <th scope="col">Severity</th>
              <th scope="col">What happened</th>
              {showService && <th scope="col" className="hide-sm">Service</th>}
              <th scope="col" className="hide-sm">Opened</th>
              <th scope="col">State</th>
              <th scope="col"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {alerts.map((alert) => (
              <tr key={alert.id}>
                <td><SeverityBadge severity={alert.severity} /></td>
                <td className="alert-cell">
                  <strong>{ALERT_KIND_LABELS[alert.kind]}</strong>
                  <span>{alert.summary}</span>
                  {alert.release_id && (
                    <span className="alert-cell__release">
                      <a href={href.release(alert.release_id)}>Open the release</a>
                      {alert.rollback_recommended && <span className="pill pill--danger"><RotateCcw aria-hidden="true" />Rollback recommended</span>}
                    </span>
                  )}
                </td>
                {showService && (
                  <td className="hide-sm">
                    <a href={href.service(alert.workload_id)}>{alert.workload_name ?? 'Service'}</a>
                    <small className="cell-sub">{alert.team_name ?? 'Shared'}</small>
                  </td>
                )}
                <td className="hide-sm muted nowrap"><Timestamp value={alert.opened_at} /></td>
                <td>
                  {alert.state === 'open' && <span className="pill pill--danger">Open</span>}
                  {alert.state === 'acknowledged' && <span className="pill pill--warning" title={alert.acknowledged_by ? `Acknowledged by ${alert.acknowledged_by}` : undefined}>Acknowledged</span>}
                  {alert.state === 'resolved' && <span className="pill pill--success">Resolved</span>}
                </td>
                <td className="cell-actions">
                  {alert.state === 'open' && canAct && (
                    <button type="button" className="button button--ghost button--sm" disabled={busy === alert.id} onClick={() => void acknowledge(alert)}>
                      {busy === alert.id ? <LoaderCircle className="spin" /> : null}Acknowledge
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

const WINDOWS: { value: MonitoringWindow; label: string }[] = [
  { value: '1h', label: 'Last hour' },
  { value: '6h', label: '6 hours' },
  { value: '24h', label: '24 hours' },
  { value: '7d', label: '7 days' },
]

export function ServiceMonitoringPage({ context, id, onUnauthorized }: { context: TenantContext; id: string; onUnauthorized: () => void }) {
  const [range, setRange] = useState<MonitoringWindow>('1h')
  const [detail, setDetail] = useState<ServiceMonitoringDetail | null>(null)
  const [error, setError] = useState<{ message: string; missing: boolean } | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [showTable, setShowTable] = useState(false)

  const load = useCallback(async () => {
    setRefreshing(true)
    try {
      setDetail(await getServiceMonitoring(context, id, range))
      setError(null)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError({ message: errorText(reason, 'Monitoring data could not be loaded.'), missing: reason instanceof ApiError && reason.status === 404 })
    } finally {
      setRefreshing(false)
    }
  }, [context, id, range, onUnauthorized])
  usePolling(load)

  if (error && !detail) {
    return (
      <>
        <PageHeader title="Service monitoring" />
        <Card>
          {error.missing
            ? <EmptyState icon={<Radar />} title="Service not found" action={<a className="button button--secondary" href={href.monitoring()}>Back to monitoring</a>}>It may belong to another organization.</EmptyState>
            : <p className="inline-alert inline-alert--danger" role="alert"><XCircle aria-hidden="true" />{error.message} <button className="text-button" onClick={() => void load()}>Retry</button></p>}
        </Card>
      </>
    )
  }
  if (detail === null) return <><PageHeader title="Service monitoring" /><Card><SkeletonRows rows={6} label="Loading service monitoring" /></Card></>

  const { summary, slo, target } = detail
  const stepMinutes = detail.step_seconds / 60
  const chart = (pick: (point: ServiceMonitoringDetail['series'][number]) => number | null): ChartPoint[] => detail.series.map((point) => ({ t: point.t, value: pick(point) }))
  const markers: ChartMarker[] = detail.releases.map((marker) => ({
    t: marker.deployed_at,
    label: 'Deploy',
    detail: `Deployed ${shortDigest(marker.artifact_digest)} (${marker.strategy.replace('_', '-')})`,
    href: href.release(marker.release_id),
  }))
  const culprit = detail.alerts.find((alert) => alert.state !== 'resolved' && alert.rollback_recommended)
  const objectiveAvailability = target?.slo_availability_percent ?? slo.availability_target
  const objectiveLatency = target?.slo_p95_latency_ms ?? 500
  const objectiveErrors = target?.slo_error_rate_percent ?? 1
  const tone = (value: number | null, good: (value: number) => boolean) => (value === null ? 'neutral' : good(value) ? 'success' : 'danger')

  return (
    <>
      <PageHeader
        title={detail.workload.name}
        description={<>{detail.workload.team_id ? <a href={href.team(detail.workload.team_id)}>{detail.workload.team_name}</a> : 'Shared'} · {detail.workload.project_name}</>}
        meta={<>
          <HealthBadge status={detail.status} />
          <WorkloadTypePill type={detail.workload.workload_type} />
          {detail.current_release && <span className="meta-item">Running <a className="mono-link" href={href.release(detail.current_release.release_id)}>{shortDigest(detail.current_release.artifact_digest)}</a></span>}
          <span className="meta-item">{detail.last_seen_at ? <>Last data <Timestamp value={detail.last_seen_at} /></> : 'No data received yet'}</span>
        </>}
      />
      {culprit && (
        <div className="inline-alert inline-alert--danger page-alert rollback-banner" role="alert">
          <RotateCcw aria-hidden="true" />
          <div>
            <strong>Rollback recommended</strong>
            <span>{culprit.summary}</span>
          </div>
          {culprit.release_id && <a className="button button--danger button--sm" href={href.release(culprit.release_id)}>Review the release</a>}
        </div>
      )}
      {error && <p className="inline-alert inline-alert--warning page-alert" role="status"><TriangleAlert aria-hidden="true" />Showing the last data received. {error.message}</p>}

      <div className="filter-row">
        <Tabs label="Time range" value={range} onChange={setRange} items={WINDOWS} />
        {refreshing && <span className="muted small" aria-live="polite">Refreshing…</span>}
      </div>

      <section className="kpi-grid" aria-label="Objectives">
        <Tile
          label="Availability"
          value={dash(summary.availability_percent, (value) => formatPercent(value, 3))}
          detail={<>Objective {objectiveAvailability}% · {slo.error_budget_remaining_percent === null ? 'no budget data' : `${slo.error_budget_remaining_percent}% error budget left over ${slo.window_days} days`}</>}
          icon={<CheckCircle2 />}
          tone={tone(summary.availability_percent, (value) => value >= objectiveAvailability)}
        />
        <Tile label="p95 latency" value={dash(summary.p95_latency_ms, formatMs)} detail={`Objective ${formatMs(objectiveLatency)}`} icon={<Activity />} tone={tone(summary.p95_latency_ms, (value) => value <= objectiveLatency)} />
        <Tile label="Error rate" value={dash(summary.error_rate_percent, (value) => formatPercent(value))} detail={`Objective ${objectiveErrors}%`} icon={<TriangleAlert />} tone={tone(summary.error_rate_percent, (value) => value <= objectiveErrors)} />
        <Tile label="Traffic" value={formatRate(summary.requests_per_minute)} detail={`Average over ${WINDOWS.find((item) => item.value === range)!.label.toLowerCase()}`} icon={<Radar />} tone="neutral" />
      </section>

      <div className={`chart-grid ${refreshing ? 'is-refreshing' : ''}`}>
        <TimeSeriesChart title="p95 latency" description="95% of requests finished faster than this" points={chart((point) => point.p95_latency_ms)} stepSeconds={detail.step_seconds} format={formatMs} threshold={{ value: objectiveLatency, label: `Objective ${formatMs(objectiveLatency)}` }} markers={markers} />
        <TimeSeriesChart title="Error rate" description="Share of requests that failed with a server error" points={chart((point) => point.error_rate_percent)} stepSeconds={detail.step_seconds} format={(value) => formatPercent(value)} threshold={{ value: objectiveErrors, label: `Objective ${objectiveErrors}%` }} markers={markers} />
        <TimeSeriesChart title="Availability" description="Health checks, or successful requests when there are none" points={chart((point) => point.availability_percent)} stepSeconds={detail.step_seconds} format={(value) => formatPercent(value)} threshold={{ value: objectiveAvailability, label: `Objective ${objectiveAvailability}%` }} markers={markers} floor="fit" ceiling={100} />
        <TimeSeriesChart title="Traffic" description="Requests per minute" points={chart((point) => (point.availability_percent === null ? null : point.requests / stepMinutes))} stepSeconds={detail.step_seconds} format={formatRate} markers={markers} />
        <TimeSeriesChart title="CPU" description="Process CPU use; 100% is one full core" points={chart((point) => point.cpu_percent)} stepSeconds={detail.step_seconds} format={(value) => formatPercent(value, 1)} markers={markers} />
        <TimeSeriesChart title="Memory" description="Resident memory of the process" points={chart((point) => point.memory_mb)} stepSeconds={detail.step_seconds} format={formatMb} markers={markers} />
        <TimeSeriesChart title="Health check response" description="Average time to answer the health URL" points={chart((point) => point.probe_latency_ms)} stepSeconds={detail.step_seconds} format={formatMs} markers={markers} />
      </div>
      <div className="table-toggle">
        <button type="button" className="button button--ghost button--sm" aria-expanded={showTable} onClick={() => setShowTable((value) => !value)}><Table2 /> {showTable ? 'Hide' : 'Show'} the data as a table</button>
      </div>
      {showTable && <SeriesTable detail={detail} />}

      <Card id="service-alerts" title="Alerts" description="The latest alerts for this service. Alerts resolve on their own when the objective is met again." flush>
        {detail.alerts.length === 0
          ? <div className="card__body"><EmptyState icon={<CheckCircle2 />} title="No alerts yet">This service has not broken an objective.</EmptyState></div>
          : <AlertTable context={context} alerts={detail.alerts} showService={false} onAcknowledged={() => void load()} />}
      </Card>
      <MonitorSettings context={context} detail={detail} onSaved={() => void load()} />
    </>
  )
}

function stepLabel(seconds: number) {
  if (seconds === 60) return 'minute'
  return seconds >= 3600 ? `${seconds / 3600} hours` : `${seconds / 60} minutes`
}

function SeriesTable({ detail }: { detail: ServiceMonitoringDetail }) {
  const rows = detail.series.filter((point) => point.requests || point.availability_percent !== null)
  return (
    <Card title="Measurements" description={`One row per ${stepLabel(detail.step_seconds)} that has data.`} flush>
      {rows.length === 0 ? <div className="card__body muted">No measurements in this time range.</div> : (
        <div className="table-wrap table-wrap--scroll">
          <table className="data-table data-table--compact" aria-label="Measurements">
            <thead><tr><th scope="col">Time</th><th scope="col" className="num">Requests</th><th scope="col" className="num">Errors</th><th scope="col" className="num">p95</th><th scope="col" className="num">Availability</th><th scope="col" className="num">CPU</th><th scope="col" className="num">Memory</th></tr></thead>
            <tbody>
              {rows.map((point) => (
                <tr key={point.t}>
                  <td className="nowrap">{formatShortDateTime(point.t)}</td>
                  <td className="num">{point.requests}</td>
                  <td className="num">{point.errors}</td>
                  <td className="num">{dash(point.p95_latency_ms, formatMs)}</td>
                  <td className="num">{dash(point.availability_percent, (value) => formatPercent(value))}</td>
                  <td className="num">{dash(point.cpu_percent, (value) => formatPercent(value, 1))}</td>
                  <td className="num">{dash(point.memory_mb, formatMb)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}

function MonitorSettings({ context, detail, onSaved }: { context: TenantContext; detail: ServiceMonitoringDetail; onSaved: () => void }) {
  const target = detail.target
  const [form, setForm] = useState<MonitorTargetUpdate>({
    health_url: target?.health_url ?? '',
    metrics_url: target?.metrics_url ?? '',
    enabled: target?.enabled ?? true,
    slo_availability_percent: target?.slo_availability_percent ?? 99.5,
    slo_p95_latency_ms: target?.slo_p95_latency_ms ?? 500,
    slo_error_rate_percent: target?.slo_error_rate_percent ?? 1,
  })
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string } | null>(null)
  const editable = context.role ? CAN_CONFIGURE.includes(context.role) : false
  const set = <K extends keyof MonitorTargetUpdate>(key: K, value: MonitorTargetUpdate[K]) => setForm((current) => ({ ...current, [key]: value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setMessage(null)
    try {
      await configureMonitoring(context, detail.workload.id, { ...form, health_url: form.health_url || null, metrics_url: form.metrics_url || null })
      setMessage({ tone: 'success', text: 'Monitoring settings saved. The collector uses them on its next check.' })
      onSaved()
    } catch (reason) {
      setMessage({ tone: 'danger', text: errorText(reason, 'The settings could not be saved.') })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card
      id="monitor-settings"
      title="Monitoring settings"
      description={editable ? 'Where VeriDeploy checks this service, and the objectives it must meet. Only the owning team and admins can change them.' : 'Where VeriDeploy checks this service, and the objectives it must meet.'}
    >
      <form className="form-stack monitor-form" onSubmit={(event) => void submit(event)}>
        {message && <p className={`inline-alert inline-alert--${message.tone}`} role={message.tone === 'danger' ? 'alert' : 'status'}>{message.tone === 'danger' ? <XCircle aria-hidden="true" /> : <CheckCircle2 aria-hidden="true" />}{message.text}</p>}
        <fieldset disabled={!editable || saving} className="plain-fieldset form-stack">
          <div className="field-row">
            <div className="field"><label htmlFor="health-url">Health URL</label><input id="health-url" value={form.health_url ?? ''} onChange={(event) => set('health_url', event.target.value)} placeholder="http://127.0.0.1:8001/health/ready" aria-describedby="monitor-url-hint" /></div>
            <div className="field"><label htmlFor="metrics-url">Metrics URL</label><input id="metrics-url" value={form.metrics_url ?? ''} onChange={(event) => set('metrics_url', event.target.value)} placeholder="http://127.0.0.1:8001/metrics" aria-describedby="monitor-url-hint" /></div>
          </div>
          <small id="monitor-url-hint" className="field__hint">Only hosts your platform operator allows can be checked. Leave both empty if the service pushes its measurements instead.</small>
          <div className="field-row field-row--three">
            <div className="field"><label htmlFor="slo-availability">Availability objective (%)</label><input id="slo-availability" type="number" min={50} max={99.999} step={0.001} value={form.slo_availability_percent} onChange={(event) => set('slo_availability_percent', Number(event.target.value))} required /></div>
            <div className="field"><label htmlFor="slo-latency">p95 latency objective (ms)</label><input id="slo-latency" type="number" min={10} max={60000} step={10} value={form.slo_p95_latency_ms} onChange={(event) => set('slo_p95_latency_ms', Number(event.target.value))} required /></div>
            <div className="field"><label htmlFor="slo-errors">Error rate objective (%)</label><input id="slo-errors" type="number" min={0.01} max={50} step={0.01} value={form.slo_error_rate_percent} onChange={(event) => set('slo_error_rate_percent', Number(event.target.value))} required /></div>
          </div>
          <label className="checkbox"><input type="checkbox" checked={form.enabled} onChange={(event) => set('enabled', event.target.checked)} /> Collect measurements and raise alerts for this service</label>
        </fieldset>
        {target && (
          <p className="muted small">
            Last check: {target.last_checked_at ? <>{target.last_status === 'up' ? 'answered' : 'failed'} <Timestamp value={target.last_checked_at} />{target.last_error ? ` (${target.last_error.replaceAll('_', ' ')})` : ''}</> : 'never'} · settings changed by {target.updated_by}
          </p>
        )}
        {editable && <div><button className="button button--primary" disabled={saving}>{saving ? <LoaderCircle className="spin" /> : null}Save settings</button></div>}
      </form>
    </Card>
  )
}
