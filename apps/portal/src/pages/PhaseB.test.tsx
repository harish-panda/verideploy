import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { InboxItem, ReleaseDetail, ReleaseListItem, TenantContext } from '../types'
import { ComparePage } from './Compare'
import { InboxPage } from './Inbox'
import { ReleasesPage } from './Releases'

const context: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'alex@acme.test', token: 't', role: 'approver' }
const json = (body: unknown, headers: Record<string, string> = {}) =>
  new Response(body === null ? null : JSON.stringify(body), { status: body === null ? 204 : 200, headers: { 'Content-Type': 'application/json', ...headers } })

function item(index: number, overrides: Partial<ReleaseListItem> = {}): ReleaseListItem {
  return {
    id: `release-${index}`, tenant_id: 'tenant-1', workload_id: 'w-1', commit_sha: String(index).repeat(40).slice(0, 40),
    artifact_digest: `sha256:${String(index).repeat(64).slice(0, 64)}`, state: 'approved', evidence_revision: 5,
    created_by: 'priya@acme.test', created_at: `2026-09-2${index}T10:00:00`, workload_name: 'Checkout API', workload_type: 'application',
    project_id: 'p-1', project_name: 'Checkout', team_id: 'team-pay', team_name: 'Payments', ...overrides,
  }
}

describe('Releases page', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
    window.location.hash = ''
  })

  it('asks the server for one filtered page and shows each release with its service', async () => {
    const requests: URL[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = new URL(String(input), 'http://portal.test')
      requests.push(url)
      if (url.pathname.endsWith('/teams')) return json([{ id: 'team-pay', name: 'Payments', my_team_role: null }])
      if (url.pathname.endsWith('/releases/stats')) return json({ all: 12, approved: 5, warning: 2, blocked: 3, pending: 2 })
      return json([item(1), item(2, { state: 'blocked', workload_name: 'Search API', team_name: null, team_id: null })], { 'X-Total-Count': '12' })
    })
    render(<ReleasesPage context={context} filter="all" team="team-pay" workload="w-1" version={0} onUnauthorized={() => {}} />)
    const table = await screen.findByRole('table', { name: 'Releases' })
    expect(within(table).getByText('Search API')).toBeVisible()
    expect(within(table).getByText('Shared')).toBeVisible()
    expect(screen.getByRole('link', { name: /Blocked\s*3/ })).toHaveAttribute('href', '#/releases?status=blocked&team=team-pay&workload=w-1')
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 1–10 of 12 releases')
    expect(screen.getByText('Service: Checkout API')).toBeVisible()
    const list = requests.filter((url) => url.pathname === '/api/v1/releases').at(-1)!
    expect(Object.fromEntries(list.searchParams)).toEqual({ team_id: 'team-pay', workload_id: 'w-1', sort: 'newest', limit: '10', offset: '0' })

    await userEvent.click(within(table).getByRole('button', { name: /Status/ }))
    await waitFor(() => expect(requests.filter((url) => url.pathname === '/api/v1/releases').at(-1)!.searchParams.get('sort')).toBe('status'))

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Filter by team' }), 'shared')
    expect(window.location.hash).toBe('#/releases?team=shared&workload=w-1')
  })
})

function inboxItem(kind: InboxItem['kind'], overrides: Partial<InboxItem> = {}): InboxItem {
  return {
    kind, id: `${kind}-1`, title: `Title for ${kind}`, detail: 'Detail', release_id: 'release-1', artifact_digest: `sha256:${'c'.repeat(64)}`,
    workload_id: 'w-1', workload_name: 'Checkout API', team_name: 'Payments', requested_by: 'priya@acme.test',
    waiting_since: '2026-09-27T10:00:00', environment: 'production', can_act: true, blocked_reason: null, ...overrides,
  }
}

describe('Inbox', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('approves a rollout with a recorded reason and explains items you cannot act on', async () => {
    let inbox = [
      inboxItem('rollout_approval'),
      inboxItem('rollout_approval', { id: 'other', title: 'Promote Search API', can_act: false, blocked_reason: 'You created this release, so someone else must approve it.' }),
      inboxItem('release_review', { can_act: false }),
    ]
    const posts: { url: string; body: unknown }[] = []
    const changed = vi.fn()
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'POST') {
        posts.push({ url: String(input), body: JSON.parse(String(init.body)) })
        inbox = inbox.filter((entry) => entry.id !== 'rollout_approval-1')
        return json({})
      }
      return json(inbox)
    })
    render(<InboxPage context={context} version={0} onChange={changed} onUnauthorized={() => {}} />)
    const approvals = await screen.findByRole('list', { name: 'Approve a rollout' })
    expect(within(approvals).getAllByRole('listitem')).toHaveLength(2)
    expect(within(approvals).getByText('You created this release, so someone else must approve it.')).toBeVisible()
    expect(within(approvals).getAllByRole('button', { name: 'Approve promotion' })).toHaveLength(1)
    expect(screen.getByRole('list', { name: 'Review warnings' })).toHaveTextContent('Title for release_review')

    await userEvent.click(within(approvals).getByRole('button', { name: 'Approve promotion' }))
    const dialog = screen.getByRole('dialog', { name: 'Approve Checkout API?' })
    const confirm = within(dialog).getByRole('button', { name: 'Approve promotion' })
    expect(confirm).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('Why is it safe to promote?'), 'Canary dashboards reviewed.')
    await userEvent.click(confirm)
    expect(posts).toEqual([{ url: '/api/v1/rollouts/rollout_approval-1/approve', body: { reason: 'Canary dashboards reviewed.' } }])
    expect(await screen.findByRole('status')).toHaveTextContent('Checkout API is promoted to 100% of traffic.')
    expect(changed).toHaveBeenCalled()
    await waitFor(() => expect(within(screen.getByRole('list', { name: 'Approve a rollout' })).getAllByRole('listitem')).toHaveLength(1))
  })

  it('acknowledges every alert behind a rollback decision and shows an empty inbox plainly', async () => {
    let inbox: InboxItem[] = [inboxItem('rollback_recommended', { alert_ids: ['alert-1', 'alert-2'] })]
    const acknowledged: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'POST') {
        acknowledged.push(String(input))
        if (acknowledged.length === 2) inbox = []
        // The second alert was already acknowledged by someone else.
        return acknowledged.length === 2
          ? new Response(JSON.stringify({ detail: { code: 'alert_not_open', message: 'already acknowledged' } }), { status: 409, headers: { 'Content-Type': 'application/json' } })
          : json({})
      }
      return json(inbox)
    })
    render(<InboxPage context={context} version={0} onChange={() => {}} onUnauthorized={() => {}} />)
    const list = await screen.findByRole('list', { name: 'Decide on a rollback' })
    expect(within(list).getByRole('link', { name: 'Service health' })).toHaveAttribute('href', '#/monitoring/w-1')
    await userEvent.click(within(list).getByRole('button', { name: 'Acknowledge' }))
    expect(await screen.findByText('Nothing is waiting on anyone')).toBeVisible()
    expect(acknowledged).toEqual(['/api/v1/monitoring/alerts/alert-1/acknowledge', '/api/v1/monitoring/alerts/alert-2/acknowledge'])
    expect(screen.getByRole('status')).toHaveTextContent('All 2 alerts on Checkout API are acknowledged.')
  })
})

function detail(id: string, overrides: Partial<ReleaseDetail> = {}): ReleaseDetail {
  return {
    ...item(1), id, state: 'approved', evidence_revision: 5,
    workload: { id: 'w-1', tenant_id: 'tenant-1', project_id: 'p-1', name: 'Checkout API', workload_type: 'application', profile: {}, created_at: '2026-09-20T10:00:00' },
    evidence: [
      { id: `${id}-v`, release_id: id, kind: 'vulnerability_scan', status: 'pass', source: 'trivy', content_hash: 'x', subject_digest: null, report_format: null, schema_version: null, tool_version: null, integrity_verified: true, payload: { critical: 0, high: 0, medium: 1 }, observed_at: '2026-09-27T10:00:00' },
      { id: `${id}-s`, release_id: id, kind: 'sbom', status: 'pass', source: 'syft', content_hash: 'x', subject_digest: null, report_format: null, schema_version: null, tool_version: null, integrity_verified: true, payload: { components: 47 }, observed_at: '2026-09-27T10:00:00' },
    ],
    decisions: [{ id: `${id}-d`, release_id: id, policy_version: 'phase5-workload-v1', evidence_revision: 5, outcome: 'approved', summary: 'All mandatory release-safety gates passed.', decided_at: '2026-09-27T10:00:00', rule_results: [
      { rule_id: 'vulnerabilities.no_critical', outcome: 'pass', severity: 'critical', message: 'No critical vulnerabilities.', remediation: null },
      { rule_id: 'sbom.present', outcome: 'pass', severity: 'high', message: 'SBOM present.', remediation: null },
    ] }],
    deployments: [], rollouts: [],
    ...overrides,
  }
}

describe('Compare page', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
    window.location.hash = ''
  })

  it('defaults to the previous release and highlights what changed', async () => {
    const newer = detail('release-new', {
      state: 'blocked',
      evidence: [{ ...detail('x').evidence[0], id: 'n-v', payload: { critical: 2, high: 3, medium: 1 }, status: 'fail' }, detail('x').evidence[1]],
      decisions: [{ ...detail('x').decisions[0], outcome: 'blocked', summary: 'One or more mandatory release-safety gates failed.', rule_results: [
        { rule_id: 'vulnerabilities.no_critical', outcome: 'fail', severity: 'critical', message: 'Critical vulnerabilities: 2', remediation: 'Patch it.' },
        { rule_id: 'sbom.present', outcome: 'pass', severity: 'high', message: 'SBOM present.', remediation: null },
      ] }],
    })
    const older = detail('release-old')
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = new URL(String(input), 'http://portal.test')
      if (url.pathname.endsWith('/releases/release-new')) return json(newer)
      if (url.pathname.endsWith('/releases/release-old')) return json(older)
      return json([item(3, { id: 'release-new', state: 'blocked' }), item(2, { id: 'release-old' })], { 'X-Total-Count': '2' })
    })
    render(<ComparePage context={context} a="release-new" b={null} onUnauthorized={() => {}} />)
    const rules = await screen.findByRole('table', { name: 'Policy rule comparison' })
    // Only the changed rule shows by default.
    expect(within(rules).getAllByRole('row')).toHaveLength(2)
    expect(within(rules).getByText('vulnerabilities.no_critical')).toBeVisible()
    expect(screen.getByText('1 rule changed outcome.')).toBeVisible()
    await userEvent.click(screen.getByRole('checkbox', { name: 'Only show changes' }))
    expect(within(screen.getByRole('table', { name: 'Policy rule comparison' })).getAllByRole('row')).toHaveLength(3)

    const scans = screen.getByRole('table', { name: 'Security scan comparison' })
    const vulnerabilities = within(scans).getByText('Vulnerability scan').closest('tr')!
    expect(vulnerabilities).toHaveTextContent('Changed')
    expect(vulnerabilities).toHaveTextContent('0 critical · 0 high · 1 medium')
    expect(vulnerabilities).toHaveTextContent('2 critical · 3 high · 1 medium')
    expect(within(scans).getByText('Image signature').closest('tr')).toHaveTextContent('Not uploaded')

    await userEvent.click(screen.getByRole('button', { name: 'Swap the two releases' }))
    expect(window.location.hash).toBe('#/compare?a=release-old&b=release-new')
  })

  it('explains when a service has only one release', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) =>
      String(input).includes('/releases/') ? json(detail('release-new')) : json([item(1, { id: 'release-new' })], { 'X-Total-Count': '1' }),
    )
    render(<ComparePage context={context} a="release-new" b={null} onUnauthorized={() => {}} />)
    expect(await screen.findByText('This is the only release of this service')).toBeVisible()
  })
})
