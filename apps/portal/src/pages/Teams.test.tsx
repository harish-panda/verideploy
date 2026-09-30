import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { DirectoryUser, Team, TeamDetail, TeamMember, TenantContext } from '../types'
import { TeamDetailPage, TeamsPage } from './Teams'

const admin: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'admin@acme.test', token: 't', role: 'tenant_admin' }
const developer: TenantContext = { ...admin, actor: 'priya@acme.test', role: 'developer' }

const json = (body: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

function team(overrides: Partial<Team> = {}): Team {
  return {
    id: 'team-pay', tenant_id: 'tenant-1', slug: 'payments', name: 'Payments', description: null,
    created_by: 'admin@acme.test', created_at: '2026-09-27T10:00:00Z', member_count: 1, project_count: 1, my_team_role: null,
    ...overrides,
  }
}

function teamMember(email: string, overrides: Partial<TeamMember> = {}): TeamMember {
  return {
    user_id: email, email, display_name: email.split('@')[0], role: 'developer', is_active: true,
    team_role: 'member', added_by: 'admin@acme.test', added_at: '2026-09-27T10:00:00Z', ...overrides,
  }
}

function detail(overrides: Partial<TeamDetail> = {}): TeamDetail {
  return {
    ...team(),
    members: [teamMember('priya@acme.test')],
    projects: [{
      id: 'project-1', tenant_id: 'tenant-1', team_id: 'team-pay', team_name: 'Payments', slug: 'checkout', name: 'Checkout',
      repository_url: 'https://example.com/checkout', created_at: '2026-09-27T10:00:00Z',
      workloads: [{ id: 'w-1', name: 'Checkout API', workload_type: 'application', release_count: 2, latest_release: { id: 'r-1', state: 'blocked', artifact_digest: `sha256:${'a'.repeat(64)}`, created_at: '2026-09-27T10:00:00Z' } }],
    }],
    ...overrides,
  }
}

type Handler = (url: string, init?: RequestInit) => Response | undefined

function mockApi(handler: Handler) {
  const calls: { url: string; method: string; body: unknown }[] = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = String(input)
    calls.push({ url, method: init?.method ?? 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined })
    return handler(url, init) ?? json({ detail: `Unexpected ${url}` }, 500)
  })
  return calls
}

describe('Teams', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
    window.location.hash = ''
  })

  it('lists teams with the caller role and lets admins create one', async () => {
    const calls = mockApi((url, init) => {
      if (url.endsWith('/teams') && init?.method === 'POST') return json(team({ id: 'team-new', name: 'Search', slug: 'search' }), 201)
      if (url.endsWith('/teams')) return json([team({ my_team_role: 'maintainer' })])
    })
    render(<TeamsPage context={admin} onUnauthorized={() => {}} />)
    const row = (await screen.findByText('Payments')).closest('tr')!
    expect(within(row).getByText('Maintainer')).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'New team' }))
    await userEvent.type(screen.getByLabelText('Team name'), 'Search Platform')
    expect(screen.getByLabelText('Short name')).toHaveValue('search-platform')
    await userEvent.click(screen.getByRole('button', { name: 'Create team' }))
    expect(calls.at(-1)).toMatchObject({ method: 'POST', body: { name: 'Search Platform', slug: 'search-platform', description: null } })
    expect(window.location.hash).toBe('#/teams/team-new')
  })

  it('hides team creation from developers and explains an empty list', async () => {
    mockApi((url) => (url.endsWith('/teams') ? json([]) : undefined))
    render(<TeamsPage context={developer} onUnauthorized={() => {}} />)
    expect(await screen.findByText('No teams yet')).toBeVisible()
    expect(screen.getByText('An admin has not created any teams yet.')).toBeVisible()
    expect(screen.queryByRole('button', { name: 'New team' })).toBeNull()
  })

  it('shows services and members read-only to a plain team member', async () => {
    mockApi((url) => (url.endsWith('/teams/team-pay') ? json(detail({ my_team_role: 'member' })) : undefined))
    render(<TeamDetailPage context={developer} id="team-pay" onUnauthorized={() => {}} />)
    expect(await screen.findByRole('heading', { name: 'Payments', level: 1 })).toBeVisible()
    expect(screen.getByText('vd-acme-payments')).toBeVisible()
    expect(screen.getByRole('table', { name: 'Payments services' })).toHaveTextContent('Checkout API')
    expect(screen.getByLabelText('Release status: Blocked')).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Add member' })).toBeNull()
    expect(screen.queryByRole('button', { name: /Remove/ })).toBeNull()
  })

  it('lets a maintainer add a member from the directory and remove one after confirming', async () => {
    const directory: DirectoryUser[] = [
      { id: 'priya@acme.test', email: 'priya@acme.test', display_name: 'priya', role: 'developer', is_active: true },
      { id: 'sam@acme.test', email: 'sam@acme.test', display_name: 'Sam', role: 'developer', is_active: true },
      { id: 'old@acme.test', email: 'old@acme.test', display_name: 'Old', role: 'developer', is_active: false },
    ]
    const calls = mockApi((url, init) => {
      if (url.endsWith('/users/directory')) return json(directory)
      if (url.endsWith('/teams/team-pay/members') && init?.method === 'POST') {
        return json([teamMember('priya@acme.test'), teamMember('sam@acme.test', { display_name: 'Sam', team_role: 'maintainer' })])
      }
      if (url.includes('/teams/team-pay/members/') && init?.method === 'DELETE') return json(null, 204)
      if (url.endsWith('/teams/team-pay')) return json(detail({ my_team_role: 'maintainer' }))
    })
    render(<TeamDetailPage context={developer} id="team-pay" onUnauthorized={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Add member' }))

    // Existing members and deactivated people are not offered.
    const person = await screen.findByLabelText('Person')
    expect(within(person).getAllByRole('option').map((option) => option.textContent)).toEqual(['Sam — sam@acme.test (Developer)'])
    await userEvent.click(screen.getByRole('radio', { name: /^Maintainer/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Add to team' }))
    expect(calls.find((call) => call.method === 'POST')?.body).toEqual({ user_id: 'sam@acme.test', team_role: 'maintainer' })
    expect(await screen.findByText('Sam')).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'Remove Sam from Payments' }))
    const dialog = screen.getByRole('dialog', { name: 'Remove Sam from Payments?' })
    expect(within(dialog).getByRole('list', { name: 'What will happen' })).toHaveTextContent('no longer be able to release or deploy')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Remove from team' }))
    expect(calls.at(-1)).toMatchObject({ method: 'DELETE', url: '/api/v1/teams/team-pay/members/sam@acme.test' })
    expect(screen.queryByText('Sam')).toBeNull()
  })

  it('explains a team from another organization as not found', async () => {
    mockApi(() => json({ detail: 'Team not found' }, 404))
    render(<TeamDetailPage context={admin} id="elsewhere" onUnauthorized={() => {}} />)
    expect(await screen.findByText('Team not found')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Back to teams' })).toHaveAttribute('href', '#/teams')
  })
})
