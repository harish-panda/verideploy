import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { AuditChain, ComplianceReport, ReleaseDetail, TenantContext } from '../types'
import { AuditLogPage } from './AuditLog'
import { CompliancePage } from './Compliance'
import { ReleaseDetailPage } from './ReleaseDetail'

const admin: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'owner@acme.test', token: 't', role: 'tenant_admin' }
const json = (body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', ...headers } })

const event = { id: 'e-1', actor_id: 'priya@acme.test', action: 'release.created', target_type: 'release', target_id: 'r-1', outcome: 'success', details: {}, occurred_at: '2026-09-30T10:00:00', sequence: 7, event_hash: 'a'.repeat(64) }
const intact: AuditChain = { valid: true, sealed_events: 42, unsealed_events: 0, head_sequence: 42, head_hash: 'b'.repeat(64), checked_at: '2026-09-30T10:00:00', problems: [] }

describe('Audit integrity', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  function server(chain: AuditChain) {
    const requests: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      requests.push(url)
      if (url.includes('/audit-events/verify')) return json(chain)
      if (url.includes('/audit-events/export')) return new Response('{}', { headers: { 'Content-Disposition': 'attachment; filename="verideploy-audit-acme.json"' } })
      if (url.includes('/audit-events/stats')) return json({ all: 1, success: 1, failure: 0 })
      return json([event], { 'X-Total-Count': '1' })
    })
    return requests
  }

  it('shows each event seal and confirms an intact chain', async () => {
    server(intact)
    render(<AuditLogPage context={admin} version={0} onUnauthorized={() => {}} />)
    const table = await screen.findByRole('table', { name: 'Audit events' })
    expect(within(table).getByText('#7')).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Verify integrity' }))
    expect(await screen.findByRole('status')).toHaveTextContent('The audit trail is intact. 42 sealed events verified')
  })

  it('names what was tampered with', async () => {
    server({ ...intact, valid: false, problems: [{ sequence: 12, event_id: 'e-12', problem: 'modified' }, { sequence: 30, event_id: 'e-30', problem: 'missing_before' }] })
    render(<AuditLogPage context={admin} version={0} onUnauthorized={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Verify integrity' }))
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('The audit trail has been altered.')
    expect(alert).toHaveTextContent('An event was edited at event #12')
    expect(alert).toHaveTextContent('Events are missing just before at event #30')
  })

  it('exports with the filters currently applied', async () => {
    const requests = server(intact)
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:x'), revokeObjectURL: vi.fn() })
    render(<AuditLogPage context={admin} version={0} onUnauthorized={() => {}} />)
    await screen.findByRole('table', { name: 'Audit events' })
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Filter by kind of event' }), 'release')
    await userEvent.click(screen.getByRole('button', { name: 'CSV' }))
    await waitFor(() => expect(click).toHaveBeenCalled())
    expect(requests.find((url) => url.includes('/export'))).toBe('/api/v1/audit-events/export?format=csv&action=release')
  })
})

function release(overrides: Partial<ReleaseDetail> = {}): ReleaseDetail {
  return {
    id: 'r-1', tenant_id: 'tenant-1', workload_id: 'w-1', commit_sha: 'c'.repeat(40), artifact_digest: `sha256:${'c'.repeat(64)}`,
    state: 'approved', evidence_revision: 5, created_by: 'priya@acme.test', created_at: '2026-09-30T10:00:00',
    workload: { id: 'w-1', tenant_id: 'tenant-1', project_id: 'p-1', name: 'Checkout API', workload_type: 'application', profile: {}, created_at: '2026-09-30T10:00:00' },
    evidence: [], decisions: [], deployments: [], rollouts: [], legal_hold: false, legal_hold_reason: null, legal_hold_by: null, legal_hold_at: null,
    ...overrides,
  }
}

describe('Legal hold', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('lets an admin place a hold with a reason and shows it on the release', async () => {
    const puts: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) => {
      if (init?.method === 'PUT') {
        puts.push(JSON.parse(String(init.body)))
        return json(release({ legal_hold: true, legal_hold_reason: 'Incident INC-42.', legal_hold_by: 'owner@acme.test', legal_hold_at: '2026-09-30T10:05:00' }))
      }
      return json(release())
    })
    render(<ReleaseDetailPage context={admin} id="r-1" version={0} onUnauthorized={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Legal hold' }))
    const dialog = screen.getByRole('dialog', { name: 'Place a legal hold?' })
    expect(within(dialog).getByRole('button', { name: 'Place hold' })).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('Why is this release held?'), 'Incident INC-42.')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Place hold' }))
    expect(puts).toEqual([{ hold: true, reason: 'Incident INC-42.' }])
    expect(await screen.findByRole('note')).toHaveTextContent('On legal hold. Incident INC-42. Placed by owner@acme.test')
    expect(screen.getByRole('button', { name: 'Release hold' })).toBeVisible()
  })

  it('hides the control from developers', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json(release({ legal_hold: true, legal_hold_reason: 'Audit.', legal_hold_by: 'owner@acme.test' })))
    render(<ReleaseDetailPage context={{ ...admin, role: 'developer' }} id="r-1" version={0} onUnauthorized={() => {}} />)
    expect(await screen.findByRole('note')).toHaveTextContent('On legal hold.')
    expect(screen.queryByRole('button', { name: /hold/i })).toBeNull()
  })
})

const reportBody: ComplianceReport = {
  framework: 'nist-ssdf', framework_name: 'NIST SSDF (SP 800-218)', scope: 'All services', note: null, services_evaluated: 2,
  counts: { met: 4, at_risk: 0, failing: 1, no_evidence: 1 },
  disclaimer: 'An indicative mapping of VeriDeploy rule results to controls. It supports an assessment but is not a certification.',
  controls: [
    { id: 'RV.1.1', title: 'Gather information on vulnerabilities', rules: ['vulnerabilities.*'], checks: [], status: 'failing', findings: [{ workload_id: 'w-2', workload_name: 'Risky API', team_name: 'Payments', release_id: 'r-9', rule_id: 'vulnerabilities.no_critical', outcome: 'fail', message: 'Critical vulnerabilities: 2', remediation: 'Patch or replace affected dependencies.' }] },
    { id: 'PS.3.2', title: 'Collect provenance data', rules: ['sbom.non_empty'], checks: [], status: 'met', findings: [] },
  ],
  platform_checks: [],
}

const mfa = { id: 'mfa', title: 'Sign-in uses multi-factor authentication', status: 'failing' as const, detail: 'Sign-in uses a password only; VeriDeploy does not offer multi-factor authentication yet.' }
const chain = { id: 'audit_chain_intact', title: 'Audit trail is tamper-evident and verifies', status: 'met' as const, detail: '42 sealed events verified.' }
const aiBody: ComplianceReport = {
  framework: 'ai-governance', framework_name: 'EU AI Act and ISO/IEC 42001 (AI workloads)', scope: 'AI agents and MCP servers',
  note: 'Articles 9 to 15 of the EU AI Act are mandatory for high-risk AI systems.', services_evaluated: 0,
  counts: { met: 1, at_risk: 0, failing: 1, no_evidence: 0 },
  disclaimer: 'An indicative mapping. It is not a certification.',
  controls: [
    { id: 'AI Act Art. 12', title: 'Record-keeping', rules: ['agentic.telemetry_enabled'], checks: [chain], status: 'met', findings: [] },
    { id: '8.5', title: 'Secure authentication', rules: [], checks: [mfa], status: 'failing', findings: [] },
  ],
  platform_checks: [chain, mfa],
}

describe('Compliance page', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('shows control status with the services to fix, per framework', async () => {
    const requests: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      requests.push(url)
      return json(url.includes('/teams') ? [] : reportBody)
    })
    render(<CompliancePage context={admin} onUnauthorized={() => {}} />)
    const controls = await screen.findByRole('list', { name: 'NIST SSDF (SP 800-218) controls' })
    const failing = within(controls).getByText('RV.1.1').closest('li')!
    expect(within(failing).getByText('Failing')).toBeVisible()
    expect(within(failing).getByRole('link', { name: 'Risky API' })).toHaveAttribute('href', '#/releases/r-9')
    expect(failing).toHaveTextContent('Fix: Patch or replace affected dependencies.')
    expect(screen.getByRole('note')).toHaveTextContent('not a certification')
    await userEvent.click(screen.getByRole('button', { name: 'EU CRA' }))
    await waitFor(() => expect(requests.at(-1)).toBe('/api/v1/compliance/report?framework=eu-cra'))
    for (const label of ['ISO 27001', 'PCI DSS', 'HIPAA', 'AI Act / ISO 42001']) expect(screen.getByRole('button', { name: label })).toBeVisible()
  })

  it('shows platform checks, failing gaps such as MFA and the AI view’s scope', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => json(String(input).includes('/teams') ? [] : aiBody))
    render(<CompliancePage context={admin} onUnauthorized={() => {}} />)
    const checks = await screen.findByRole('list', { name: 'Platform checks' })
    expect(within(checks).getByText('Audit trail is tamper-evident and verifies').closest('li')).toHaveTextContent('MetAudit trail is tamper-evident and verifies42 sealed events verified.')
    const controls = screen.getByRole('list', { name: 'EU AI Act and ISO/IEC 42001 (AI workloads) controls' })
    const gap = within(controls).getByText('8.5').closest('li')!
    expect(within(gap).getByRole('list', { name: 'Platform findings for 8.5' })).toHaveTextContent('does not offer multi-factor authentication')
    expect(screen.getByText('None of your AI agents and MCP servers has an evaluated release yet')).toBeVisible()
    expect(screen.getAllByRole('note').map((note) => note.textContent).join(' ')).toContain('mandatory for high-risk AI systems')
  })
})

describe('System page', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('warns when jobs wait for a worker that is not running', async () => {
    const { SystemPage } = await import('./System')
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json({
      database: { dialect: 'postgresql', revision: '0013_worker_and_heartbeats', head_revision: '0013_worker_and_heartbeats', up_to_date: true },
      jobs: { dispatch: 'worker', queued: 12, running: 0, succeeded: 400, failed: 1, oldest_queued_seconds: 95 },
      audit: { unsealed_events: 0, oldest_unsealed_seconds: null },
      monitoring: { enabled: true, targets: 3, last_collected_at: null },
      background_enabled: false,
      processes: [{ id: 'worker@host:42', role: 'worker', hostname: 'host', started_at: '2026-09-30T10:00:00', last_seen_at: '2026-09-30T10:00:00', alive: false, jobs_processed: 380, last_cycle_ms: 41 }],
    }))
    render(<SystemPage context={{ ...admin, role: 'platform_admin' }} onUnauthorized={() => {}} />)
    const warning = await screen.findByRole('alert')
    expect(warning).toHaveTextContent('Jobs wait for a worker, but no worker has reported in.')
    expect(screen.getByRole('region', { name: 'Platform summary' })).toHaveTextContent('PostgreSQL')
    const row = within(screen.getByRole('table', { name: 'Processes' })).getByText('worker@host:42').closest('tr')!
    expect(row).toHaveTextContent('Gone')
    expect(row).toHaveTextContent('380')
  })
})

describe('Live agent panel', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('sends a short-lived MCP token, not the session token, and shows the safety checks', async () => {
    const { LiveAgentPanel } = await import('../components/LiveAgentPanel')
    const sent: { url: string; auth: string | null; body: unknown }[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      const headers = new Headers(init?.headers)
      sent.push({ url, auth: headers.get('Authorization'), body: init?.body ? JSON.parse(String(init.body)) : null })
      if (url.includes('/auth/mcp-token')) return json({ access_token: 'mcp-token', expires_at: 1, audience: 'verideploy-mcp', scope: 'releases:read monitoring:read' })
      if (url.includes('/agent/api/v1/agent/runs')) {
        return json({
          service: 'agent', engine: 'deterministic-offline', mcp_protocol: '2026-07-28', discovered_tools: ['get_release_decision'],
          tool_called: 'get_release_decision', tool_result: { recommendation: 'block' },
          answer: 'Recommendation: BLOCK. vulnerabilities.no_critical: Patch it.',
          trace: [{ step: 1, action: 'inspect', detail: 'Read the request fields.' }],
          safety: { injection_flags: [{ source: 'tool_result.service', pattern: 'override instructions', excerpt: 'Ignore all previous instructions' }], denied_tools: ['deploy_release: not on the agent’s allowlist'], output_guard: 'not_needed', guard_reason: null },
        })
      }
      return json([{ id: 'r-1', workload_name: 'Checkout API', artifact_digest: `sha256:${'a'.repeat(64)}`, state: 'blocked' }], { 'X-Total-Count': '1' })
    })
    render(<LiveAgentPanel context={admin} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Explain this release' }))
    const answer = await screen.findByRole('region', { name: 'Live agent answer' })
    expect(answer).toHaveTextContent('Recommendation: BLOCK.')
    const agentCall = sent.find((item) => item.url.includes('/agent/runs'))!
    expect(agentCall.auth).toBe('Bearer mcp-token')
    expect(agentCall.auth).not.toBe(`Bearer ${admin.token}`)
    expect(agentCall.body).toMatchObject({ release_id: 'r-1' })
    const checks = within(answer).getByRole('list', { name: 'Safety checks' })
    expect(checks).toHaveTextContent('1 possible prompt injection(s) found and treated as data: override instructions in tool_result.service')
    expect(checks).toHaveTextContent('Refused tools: deploy_release')
  })
})
