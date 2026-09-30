import { Cpu, Database, FileLock2, ListTodo, RefreshCw, TriangleAlert, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, getSystemStatus } from '../api'
import { Card, PageHeader, SkeletonRows, Timestamp } from '../components/ui'
import type { SystemStatus, TenantContext } from '../types'

const seconds = (value: number | null) => (value === null ? 'none' : value < 90 ? `${Math.round(value)} s` : `${Math.round(value / 60)} min`)

function Tile({ label, value, detail, icon, tone }: { label: string; value: string; detail: ReactNode; icon: ReactNode; tone: string }) {
  return (
    <div className={`kpi kpi--static kpi--${tone}`}>
      <span className="kpi__label"><span className="kpi__icon" aria-hidden="true">{icon}</span>{label}</span>
      <strong className="kpi__value">{value}</strong>
      <small>{detail}</small>
    </div>
  )
}

export function SystemPage({ context, onUnauthorized }: { context: TenantContext; onUnauthorized: () => void }) {
  const [status, setStatus] = useState<SystemStatus | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setStatus(await getSystemStatus(context))
      setError(null)
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) return onUnauthorized()
      setError(reason instanceof ApiError ? reason.message : 'System status could not be loaded.')
    }
  }, [context, onUnauthorized])

  useEffect(() => {
    // Fetching server state is the intended external synchronization for this page.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load()
    const timer = window.setInterval(() => void load(), 15_000)
    return () => window.clearInterval(timer)
  }, [load])

  const workersAlive = status?.processes.filter((item) => item.alive && item.role === 'worker').length ?? 0
  const loopsAlive = status?.processes.filter((item) => item.alive).length ?? 0
  // Nothing runs queued jobs when dispatch is "worker" and no worker is alive.
  const stalled = status !== null && status.jobs.dispatch === 'worker' && workersAlive === 0
  const backlog = status !== null && (status.jobs.oldest_queued_seconds ?? 0) > 60

  return (
    <>
      <PageHeader
        title="System"
        description="How the platform itself is running: database migrations, the job queue, audit sealing and every API or worker process. Counts only; no organization's data is shown."
        actions={<button type="button" className="button button--secondary" onClick={() => void load()}><RefreshCw /> Refresh</button>}
      />
      {error && <p className="inline-alert inline-alert--danger page-alert" role="alert"><XCircle aria-hidden="true" />{error}</p>}
      {status === null && !error ? (
        <Card><SkeletonRows rows={4} label="Loading system status" /></Card>
      ) : status && (
        <>
          {(stalled || backlog || !status.database.up_to_date || status.audit.unsealed_events > 0 && (status.audit.oldest_unsealed_seconds ?? 0) > 120) && (
            <div className="inline-alert inline-alert--warning page-alert" role="alert">
              <TriangleAlert aria-hidden="true" />
              <ul className="chain-problems">
                {!status.database.up_to_date && <li>The database is at {status.database.revision}, not {status.database.head_revision}. Restart a process to migrate.</li>}
                {stalled && <li>Jobs wait for a worker, but no worker has reported in. Start <code>python -m verideploy.worker</code>.</li>}
                {backlog && !stalled && <li>The oldest queued job has waited {seconds(status.jobs.oldest_queued_seconds)}. Add a worker if this persists.</li>}
                {status.audit.unsealed_events > 0 && (status.audit.oldest_unsealed_seconds ?? 0) > 120 && <li>{status.audit.unsealed_events} audit events have waited {seconds(status.audit.oldest_unsealed_seconds)} to be sealed; the background loop may be stopped.</li>}
              </ul>
            </div>
          )}
          <section className="kpi-grid" aria-label="Platform summary">
            <Tile label="Database" value={status.database.dialect === 'postgresql' ? 'PostgreSQL' : 'SQLite'} detail={status.database.up_to_date ? `Migrated to ${status.database.revision}` : `Behind: ${status.database.revision}`} icon={<Database />} tone={status.database.up_to_date ? 'success' : 'danger'} />
            <Tile label="Queued jobs" value={String(status.jobs.queued)} detail={`${status.jobs.running} running · ${status.jobs.failed} failed · dispatch ${status.jobs.dispatch}`} icon={<ListTodo />} tone={stalled || backlog ? 'warning' : 'neutral'} />
            <Tile label="Unsealed audit events" value={String(status.audit.unsealed_events)} detail={`Oldest waiting ${seconds(status.audit.oldest_unsealed_seconds)}`} icon={<FileLock2 />} tone="neutral" />
            <Tile label="Live processes" value={String(loopsAlive)} detail={`${workersAlive} worker${workersAlive === 1 ? '' : 's'} · ${status.monitoring.targets} monitoring targets`} icon={<Cpu />} tone={loopsAlive ? 'success' : 'warning'} />
          </section>
          <Card title="Processes" description="Each API and worker process reports after every background cycle. One that missed three cycles is shown as gone." flush>
            {status.processes.length === 0 ? (
              <div className="card__body muted">No process has reported yet. API replicas with the background loop disabled do not report; workers do.</div>
            ) : (
              <div className="table-wrap">
                <table className="data-table" aria-label="Processes">
                  <thead><tr><th scope="col">Process</th><th scope="col">Role</th><th scope="col">State</th><th scope="col" className="num">Jobs run</th><th scope="col" className="num hide-sm">Last cycle</th><th scope="col">Last seen</th></tr></thead>
                  <tbody>
                    {status.processes.map((item) => (
                      <tr key={item.id}>
                        <td><code className="code-chip">{item.id}</code></td>
                        <td>{item.role === 'worker' ? 'Worker' : 'API'}</td>
                        <td>{item.alive ? <span className="pill pill--success">Alive</span> : <span className="pill pill--neutral">Gone</span>}</td>
                        <td className="num">{item.jobs_processed}</td>
                        <td className="num hide-sm">{Math.round(item.last_cycle_ms)} ms</td>
                        <td className="muted nowrap"><Timestamp value={item.last_seen_at} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </>
  )
}
