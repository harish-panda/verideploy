import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { MonitorAlert, ServiceHealthEntry, ServiceMonitoringDetail, TenantContext } from '../types'
import { MonitoringPage, ServiceMonitoringPage } from './Monitoring'

const admin: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'admin@acme.test', token: 't', role: 'tenant_admin' }
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const minutesAgo = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString()

function entry(name: string, status: ServiceHealthEntry['status'], overrides: Partial<ServiceHealthEntry> = {}): ServiceHealthEntry {
  return {
    workload: { id: `w-${name}`, name, workload_type: 'application', project_id: 'p-1', project_name: 'Checkout', team_id: 'team-pay', team_name: 'Payments' },
    status,
    summary: { availability_percent: 99.98, p95_latency_ms: 142, error_rate_percent: 0.12, requests_per_minute: 212, probe_latency_ms: 12, cpu_percent: 14, memory_mb: 160 },
    open_alerts: 0,
    current_release: { deployment_id: 'd-1', release_id: 'r-1', artifact_digest: `sha256:${'a'.repeat(64)}`, release_state: 'approved', strategy: 'canary', deployed_at: minutesAgo(3) },
    last_seen_at: minutesAgo(0),
    target: null,
    sparkline: Array.from({ length: 60 }, (_, index) => (index > 40 ? 100 + index : null)),
    ...overrides,
  }
}

function alert(overrides: Partial<MonitorAlert> = {}): MonitorAlert {
  return {
    id: 'a-1', workload_id: 'w-Checkout API', kind: 'latency', severity: 'critical', state: 'open',
    summary: 'p95 latency 1800 ms is above the 500 ms objective. It began 2 min after release sha256:aaaaaaaaaaaa was deployed, so rolling that release back is recommended.',
    observed_value: 1800, threshold: 500, release_id: 'r-1', rollback_recommended: true, opened_at: minutesAgo(1),
    acknowledged_by: null, acknowledged_at: null, resolved_at: null, workload_name: 'Checkout API', team_id: 'team-pay', team_name: 'Payments',
    ...overrides,
  }
}

function detail(): ServiceMonitoringDetail {
  const base = entry('Checkout API', 'degraded', { open_alerts: 1 })
  const series = Array.from({ length: 60 }, (_, index) => {
    const filled = index >= 40
    const slow = index === 59
    return {
      t: minutesAgo(59 - index), requests: filled ? 200 : 0, errors: slow ? 20 : 0,
      error_rate_percent: filled ? (slow ? 10 : 0) : null, p95_latency_ms: filled ? (slow ? 1800 : 120) : null,
      availability_percent: filled ? (slow ? 50 : 100) : null, probe_latency_ms: filled ? 12 : null,
      cpu_percent: filled ? 15 : null, memory_mb: filled ? 160 : null,
    }
  })
  return {
    ...base,
    target: { workload_id: base.workload.id, health_url: 'http://127.0.0.1:8001/health/ready', metrics_url: null, enabled: true, slo_availability_percent: 99.5, slo_p95_latency_ms: 500, slo_error_rate_percent: 1, last_checked_at: minutesAgo(0), last_status: 'up', last_error: null, updated_by: 'priya@acme.test', updated_at: minutesAgo(30) },
    window: '1h', step_seconds: 60, series,
    releases: [base.current_release!],
    alerts: [alert()],
    slo: { window_days: 7, availability_percent: 99.2, availability_target: 99.5, error_budget_remaining_percent: 0 },
  }
}

describe('Monitoring', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('summarizes service health and filters to services that need attention', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
      json([entry('Checkout API', 'down', { open_alerts: 2 }), entry('Search API', 'healthy')]),
    )
    render(<MonitoringPage context={admin} view="services" onUnauthorized={() => {}} />)
    const table = await screen.findByRole('table', { name: 'Service health' })
    expect(within(table).getByLabelText('Service health: Down')).toBeVisible()
    expect(within(table).getByText('2 alerts')).toBeVisible()
    expect(within(table).getAllByText('142 ms')).toHaveLength(2)
    expect(within(table).getByRole('link', { name: /Checkout API/ })).toHaveAttribute('href', '#/monitoring/w-Checkout%20API')
    const summary = screen.getByRole('region', { name: 'Monitoring summary' })
    expect(within(summary).getByText('Need attention').parentElement).toHaveTextContent('1')

    await userEvent.click(screen.getByRole('button', { name: /Need attention/ }))
    expect(screen.getByRole('table', { name: 'Service health' })).not.toHaveTextContent('Search API')
  })

  it('offers admins the runtime lab when nothing is monitored', async () => {
    const calls: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      calls.push(`${init?.method ?? 'GET'} ${String(input)}`)
      return json(init?.method === 'POST' ? [entry('VeriDeploy API', 'no_data')] : [])
    })
    render(<MonitoringPage context={admin} view="services" onUnauthorized={() => {}} />)
    expect(await screen.findByText('No services are monitored yet')).toBeVisible()
    await userEvent.click(screen.getAllByRole('button', { name: 'Monitor the runtime lab' })[1])
    expect(calls).toContain('POST /api/v1/monitoring/runtime-lab')
    expect(await screen.findByLabelText('Service health: No data')).toBeVisible()
  })

  it('lists active alerts with the suspected release and acknowledges one', async () => {
    const posted: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (init?.method === 'POST') {
        posted.push(url)
        return json(alert({ state: 'acknowledged', acknowledged_by: 'admin@acme.test' }))
      }
      return json(url.includes('/alerts') ? [alert()] : [entry('Checkout API', 'degraded', { open_alerts: 1 })])
    })
    render(<MonitoringPage context={admin} view="alerts" onUnauthorized={() => {}} />)
    const table = await screen.findByRole('table', { name: 'Monitoring alerts' })
    expect(within(table).getByText('Rollback recommended')).toBeVisible()
    expect(within(table).getByRole('link', { name: 'Open the release' })).toHaveAttribute('href', '#/releases/r-1')
    await userEvent.click(within(table).getByRole('button', { name: 'Acknowledge' }))
    expect(posted).toEqual(['/api/v1/monitoring/alerts/a-1/acknowledge'])
    expect(await within(table).findByText('Acknowledged')).toBeVisible()
    expect(within(table).queryByRole('button', { name: 'Acknowledge' })).toBeNull()
  })

  it('shows objectives, charts with release markers and a rollback recommendation', async () => {
    const saved: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) => {
      if (init?.method === 'PUT') {
        saved.push(JSON.parse(String(init.body)))
        return json(detail().target)
      }
      return json(detail())
    })
    render(<ServiceMonitoringPage context={{ ...admin, role: 'developer' }} id="w-Checkout API" onUnauthorized={() => {}} />)
    expect(await screen.findByRole('heading', { name: 'Checkout API', level: 1 })).toBeVisible()
    const banner = screen.getByRole('alert')
    expect(banner).toHaveTextContent('Rollback recommended')
    expect(within(banner).getByRole('link', { name: 'Review the release' })).toHaveAttribute('href', '#/releases/r-1')
    expect(screen.getByText(/0% error budget left over 7 days/)).toBeVisible()

    const latency = screen.getByRole('figure', { name: 'p95 latency' })
    expect(within(latency).getByText('Objective 500 ms')).toBeInTheDocument()
    expect(within(latency).getByText('Deploy')).toBeInTheDocument()
    // The latest value is shown in text, and keyboard users can step through the points.
    expect(within(latency).getByText('1.8 s', { selector: 'strong' })).toBeVisible()
    const chart = within(latency).getByRole('group')
    chart.focus()
    fireEvent.keyDown(chart, { key: 'End' })
    fireEvent.keyDown(chart, { key: 'ArrowLeft' })
    expect(within(latency).getByText(/^120 ms at/)).toBeInTheDocument()
    expect(screen.getByRole('figure', { name: 'Memory' })).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: /Show the data as a table/ }))
    expect(screen.getByRole('table', { name: 'Measurements' }).querySelectorAll('tbody tr')).toHaveLength(20)

    const latencyObjective = screen.getByLabelText('p95 latency objective (ms)')
    await userEvent.clear(latencyObjective)
    await userEvent.type(latencyObjective, '800')
    await userEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    expect(saved).toEqual([{ health_url: 'http://127.0.0.1:8001/health/ready', metrics_url: null, enabled: true, slo_availability_percent: 99.5, slo_p95_latency_ms: 800, slo_error_rate_percent: 1 }])
    expect(await screen.findByText(/Monitoring settings saved/)).toBeVisible()
  })

  it('keeps settings read-only for viewers', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json(detail()))
    render(<ServiceMonitoringPage context={{ ...admin, role: 'viewer' }} id="w-Checkout API" onUnauthorized={() => {}} />)
    expect(await screen.findByLabelText('Health URL')).toBeDisabled()
    expect(screen.queryByRole('button', { name: 'Save settings' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Acknowledge' })).toBeNull()
  })
})
