import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RegisterServiceDialog } from '../components/RegisterServiceDialog'
import { rolloutChoices } from '../delivery'
import { buildProfile, emptyDraft, policyWarnings } from '../serviceProfile'
import type { Deployment, PortalRole, ProgressiveRollout, ReleaseDetail, Team, TenantContext } from '../types'
import { ReleaseDetailPage } from './ReleaseDetail'

const as = (role: PortalRole, actor = `${role}@acme.test`): TenantContext => ({ id: 'tenant-1', name: 'Acme', actor, token: 'signed.session.token', role })

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const deployment: Deployment = {
  id: 'd-1', tenant_id: 'tenant-1', release_id: 'r-1', environment: 'production', namespace: 'vd-acme', strategy: 'canary',
  state: 'healthy', sync_status: 'synced', health_status: 'healthy', gitops_revision: 'a'.repeat(64),
  desired_digest: `sha256:${'c'.repeat(64)}`, observed_digest: `sha256:${'c'.repeat(64)}`, replicas_desired: 2, replicas_ready: 2,
  desired_manifest: {}, last_sync_at: null, last_verified_at: null, created_at: '2026-09-30T10:00:00',
}

const rollout = (state: ProgressiveRollout['state']): ProgressiveRollout => ({
  id: 'ro-1', tenant_id: 'tenant-1', deployment_id: 'd-1', strategy: 'canary', state, current_step: 'initial_traffic',
  traffic_weight: 10, stable_digest: `sha256:${'a'.repeat(64)}`, candidate_digest: deployment.desired_digest, auto_promote: true,
  requires_approval: false, approved_by: null, thresholds: {}, last_decision: null, decision_reason: null,
  created_at: '2026-09-30T10:00:00', updated_at: '2026-09-30T10:00:00', finished_at: null,
})

function release(overrides: Partial<ReleaseDetail> = {}): ReleaseDetail {
  return {
    id: 'r-1', tenant_id: 'tenant-1', workload_id: 'w-1', commit_sha: 'c'.repeat(40), artifact_digest: `sha256:${'c'.repeat(64)}`,
    state: 'approved', evidence_revision: 5, created_by: 'dev@acme.test', created_at: '2026-09-30T10:00:00',
    workload: { id: 'w-1', tenant_id: 'tenant-1', project_id: 'p-1', name: 'Checkout API', workload_type: 'application', profile: {}, created_at: '2026-09-30T10:00:00' },
    evidence: [], decisions: [], deployments: [], rollouts: [], legal_hold: false, legal_hold_reason: null, legal_hold_by: null, legal_hold_at: null,
    ...overrides,
  }
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('service profiles', () => {
  it('builds each workload type’s profile from the form', () => {
    const app = { ...emptyDraft('team-1'), name: 'Checkout API', slug: 'checkout-api' }
    expect(buildProfile(app)).toEqual({ environment: 'production', service_account: 'checkout-api', public_access: false, authentication_required: true, health_check_path: '/health/ready' })

    const agent = { ...app, type: 'ai_agent' as const, agent: { ...app.agent, modelProvider: 'OpenAI', modelId: 'm-1', capabilities: 'a, b, a' }, tools: [{ name: 'refund', purpose: 'Refund an order', access: 'write' as const, scopes: 'refunds:write', approval: true }] }
    expect(buildProfile(agent)).toMatchObject({ capabilities: ['a', 'b'], tools: [{ name: 'refund', access: 'write', scopes: ['refunds:write'], requires_human_approval: true }] })

    const local = { ...app, type: 'mcp_server' as const, mcp: { ...app.mcp, transport: 'stdio' as const, endpoint: 'https://ignored.example' } }
    expect(buildProfile(local)).not.toHaveProperty('endpoint')
  })

  it('warns about exactly the settings the release policy blocks', () => {
    const base = { ...emptyDraft(), slug: 'svc' }
    expect(policyWarnings(base)).toEqual([])
    expect(policyWarnings({ ...base, app: { ...base.app, publicAccess: true, authenticationRequired: false } })[0]).toContain('public service without sign-in')
    expect(policyWarnings({ ...base, app: { ...base.app, serviceAccount: 'default' } })[0]).toContain('"default" service account')

    const agent = { ...base, type: 'ai_agent' as const, tools: [{ name: 'deploy', purpose: 'Deploy things', access: 'execute' as const, scopes: 'x', approval: false }] }
    expect(policyWarnings(agent)[0]).toContain('deploy')
    expect(policyWarnings({ ...agent, agent: { ...agent.agent, memory: 'persistent' } }).join(' ')).toContain('Persistent memory')

    const mcp = { ...base, type: 'mcp_server' as const, tools: [{ name: 'read', purpose: 'Read things', access: 'read' as const, scopes: 'x', approval: false }] }
    expect(policyWarnings(mcp)).toEqual([])
    expect(policyWarnings({ ...mcp, mcp: { ...mcp.mcp, tokenPassthrough: true, audienceValidation: false } })).toHaveLength(2)
    expect(policyWarnings({ ...mcp, mcp: { ...mcp.mcp, transport: 'stdio', authMethod: 'none' } })).toEqual([])
  })
})

describe('rollout controls', () => {
  it('offer only the transitions the API allows', () => {
    expect(rolloutChoices(rollout('progressing'))).toEqual(['pause', 'abort'])
    expect(rolloutChoices(rollout('paused'))).toEqual(['resume', 'abort'])
    expect(rolloutChoices(rollout('awaiting_approval'))).toEqual(['abort'])
    expect(rolloutChoices(rollout('promoted'))).toEqual(['rollback'])
    expect(rolloutChoices(rollout('aborted'))).toEqual(['rollback'])
    expect(rolloutChoices(rollout('rolled_back'))).toEqual([])
  })
})

describe('release page delivery', () => {
  it('lets a developer deploy an approved release and shows it waiting for GitOps', async () => {
    const posts: [string, unknown][] = []
    let current = release()
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (init?.method === 'POST') {
        posts.push([url, JSON.parse(String(init.body))])
        current = release({ deployments: [{ ...deployment, replicas_desired: 3, state: 'pending', sync_status: 'pending', health_status: 'unknown' }] })
        return json(current.deployments[0], 201)
      }
      return json(current)
    })
    render(<ReleaseDetailPage context={as('developer')} id="r-1" version={0} onUnauthorized={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Deploy' }))
    const dialog = screen.getByRole('dialog', { name: 'Deploy Checkout API?' })
    await userEvent.clear(within(dialog).getByLabelText('Replicas'))
    await userEvent.type(within(dialog).getByLabelText('Replicas'), '3')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Deploy' }))
    expect(posts).toEqual([['/api/v1/releases/r-1/deployments', { environment: 'production', strategy: 'canary', replicas: 3 }]])
    expect(await screen.findByRole('heading', { name: 'Waiting for GitOps sync' })).toBeVisible()
    expect(screen.getByText(/once Argo CD has synced the deployment/)).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Start rollout' })).toBeNull()
  })

  it('shows approvers and viewers no deploy or rollout controls', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json(release({ deployments: [deployment], rollouts: [rollout('progressing')] })))
    for (const role of ['approver', 'viewer'] as const) {
      render(<ReleaseDetailPage context={as(role)} id="r-1" version={0} onUnauthorized={() => {}} />)
      await screen.findByLabelText('Progressive delivery decision')
      expect(screen.queryByRole('button', { name: /^(Deploy|Pause|Abort|Start rollout)$/ })).toBeNull()
      cleanup()
    }
  })

  it('requires a reason before rolling back, then records it', async () => {
    const posts: [string, unknown][] = []
    let current = release({ deployments: [deployment], rollouts: [rollout('promoted')] })
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'POST') {
        posts.push([String(input), JSON.parse(String(init.body))])
        current = release({ deployments: [{ ...deployment, state: 'rolled_back' }], rollouts: [rollout('rolled_back')] })
        return json(current.rollouts[0])
      }
      return json(current)
    })
    render(<ReleaseDetailPage context={as('tenant_admin')} id="r-1" version={0} onUnauthorized={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Roll back' }))
    const dialog = screen.getByRole('dialog', { name: 'Roll back this release?' })
    expect(within(dialog).getByRole('list', { name: 'What will happen' })).toHaveTextContent('returns to the stable version')
    const confirm = within(dialog).getByRole('button', { name: 'Roll back' })
    expect(confirm).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('Reason'), 'Errors doubled after deploy.')
    await userEvent.click(confirm)
    expect(posts).toEqual([['/api/v1/rollouts/ro-1/actions', { action: 'rollback', reason: 'Errors doubled after deploy.' }]])
    expect(await screen.findByRole('status')).toHaveTextContent('Rollout is now rolled back.')
    expect(screen.getByRole('heading', { name: 'Deployment rolled back' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Roll back' })).toBeNull()
  })

  it('lets an approver promote someone else’s rollout, but not their own', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json(release({ deployments: [deployment], rollouts: [rollout('awaiting_approval')] })))
    render(<ReleaseDetailPage context={as('approver', 'arlo@acme.test')} id="r-1" version={0} onUnauthorized={() => {}} />)
    expect(await screen.findByRole('button', { name: 'Approve promotion' })).toBeVisible()
    cleanup()
    render(<ReleaseDetailPage context={as('tenant_admin', 'dev@acme.test')} id="r-1" version={0} onUnauthorized={() => {}} />)
    expect(await screen.findByText(/someone else must approve its promotion/)).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Approve promotion' })).toBeNull()
  })
})

describe('RegisterServiceDialog', () => {
  const teams: Team[] = [
    { id: 'team-1', tenant_id: 'tenant-1', slug: 'payments', name: 'Payments', description: null, created_by: 'x', created_at: '2026-09-30T10:00:00', member_count: 2, project_count: 0, my_team_role: 'member' },
    { id: 'team-2', tenant_id: 'tenant-1', slug: 'search', name: 'Search', description: null, created_by: 'x', created_at: '2026-09-30T10:00:00', member_count: 2, project_count: 0, my_team_role: null },
  ]

  it('offers developers only their own teams and reuses the project when the service fails', async () => {
    const calls: string[] = []
    let workloadAttempts = 0
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      calls.push(url)
      if (url.endsWith('/projects')) return json({ id: 'p-1', slug: 'loyalty-api', name: 'Loyalty API', team_id: 'team-1' }, 201)
      workloadAttempts += 1
      if (workloadAttempts === 1) return json({ detail: [{ loc: ['body', 'profile', 'service_account'], msg: 'String should match pattern' }] }, 422)
      return json({ id: 'w-1', name: 'Loyalty API' }, 201)
    })
    const onRegistered = vi.fn()
    render(<RegisterServiceDialog context={as('developer')} teams={teams} onClose={() => {}} onRegistered={onRegistered} />)
    const team = screen.getByLabelText('Owning team')
    expect(within(team).getAllByRole('option').map((option) => option.textContent)).toEqual(['Shared (no owning team)', 'Payments'])
    expect(team).toHaveValue('team-1')

    await userEvent.type(screen.getByLabelText('Service name'), 'Loyalty API')
    await userEvent.type(screen.getByLabelText('Repository URL'), 'https://git.example.test/loyalty')
    await userEvent.click(screen.getByRole('button', { name: 'Register service' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('The project was created, but the service was not: profile › service_account: String should match pattern')
    expect(screen.getByLabelText('Service name')).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Register service' }))
    await waitFor(() => expect(onRegistered).toHaveBeenCalledWith({ name: 'Loyalty API', workloadId: 'w-1', monitored: false, monitoringError: null }))
    expect(calls.filter((url) => url.endsWith('/projects'))).toHaveLength(1)
  })
})
