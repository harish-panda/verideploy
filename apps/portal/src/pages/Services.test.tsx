import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { CatalogProject, Team, TenantContext } from '../types'
import { ServicesPage } from './Services'

const admin: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'admin@acme.test', token: 't', role: 'tenant_admin' }
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const teams: Team[] = [
  { id: 'team-pay', tenant_id: 'tenant-1', slug: 'payments', name: 'Payments', description: null, created_by: 'a', created_at: '2026-09-27T10:00:00Z', member_count: 2, project_count: 1, my_team_role: 'member' },
  { id: 'team-search', tenant_id: 'tenant-1', slug: 'search', name: 'Search', description: null, created_by: 'a', created_at: '2026-09-27T10:00:00Z', member_count: 1, project_count: 0, my_team_role: null },
]

function project(id: string, name: string, team: Team | null, workloads: CatalogProject['workloads']): CatalogProject {
  return { id, tenant_id: 'tenant-1', team_id: team?.id ?? null, team_name: team?.name ?? null, slug: id, name, repository_url: 'https://example.com', created_at: '2026-09-27T10:00:00Z', workloads }
}

const catalog = [
  project('checkout', 'Checkout', teams[0], [{ id: 'w-1', name: 'Checkout API', workload_type: 'application', release_count: 1, latest_release: { id: 'r-1', state: 'approved', artifact_digest: 'sha256:a', created_at: '2026-09-27T10:00:00Z' } }]),
  project('runbooks', 'Runbooks', null, [{ id: 'w-2', name: 'Runbook MCP', workload_type: 'mcp_server', release_count: 0, latest_release: null }]),
  project('empty', 'Empty Project', null, []),
]

describe('ServicesPage', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('shows every service with its owner and filters by ownership', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => json(String(input).endsWith('/teams') ? teams : catalog))
    render(<ServicesPage context={{ ...admin, role: 'developer' }} onUnauthorized={() => {}} />)
    const table = await screen.findByRole('table', { name: 'Services' })
    expect(within(table).getByRole('link', { name: 'Payments' })).toHaveAttribute('href', '#/teams/team-pay')
    expect(within(table).getAllByText('Shared')).toHaveLength(2)
    expect(within(table).getByText('No services registered yet')).toBeVisible()
    expect(within(table).getByText('No releases yet')).toBeVisible()
    expect(within(table).getByRole('link', { name: 'Open latest release of Checkout API' })).toHaveAttribute('href', '#/releases/r-1')
    // Developers cannot reassign owners.
    expect(screen.queryByRole('button', { name: /Change owner/ })).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: /My teams/ }))
    expect(screen.getByRole('table', { name: 'Services' })).not.toHaveTextContent('Runbook MCP')
    await userEvent.click(screen.getByRole('button', { name: /Shared/ }))
    expect(screen.getByRole('table', { name: 'Services' })).not.toHaveTextContent('Checkout API')
  })

  it('lets an admin move a shared project to a team with the consequence spelled out', async () => {
    const patches: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'PATCH') {
        patches.push(JSON.parse(String(init.body)))
        return json({ ...catalog[1], team_id: 'team-search' })
      }
      return json(String(input).endsWith('/teams') ? teams : catalog)
    })
    render(<ServicesPage context={admin} onUnauthorized={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Change owner of project Runbooks' }))
    const dialog = screen.getByRole('dialog', { name: 'Change owner of Runbooks' })
    expect(within(dialog).getByRole('button', { name: 'Save owner' })).toBeDisabled()
    await userEvent.selectOptions(within(dialog).getByLabelText('Owning team'), 'team-search')
    expect(within(dialog).getByRole('note')).toHaveTextContent('Only members of Search will be able to release or deploy')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save owner' }))
    expect(patches).toEqual([{ team_id: 'team-search' }])
    expect(await screen.findByRole('status')).toHaveTextContent('Runbooks now belongs to Search.')
  })

  it('shows a retryable error', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json({ detail: 'Service unavailable' }, 503))
    render(<ServicesPage context={admin} onUnauthorized={() => {}} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable')
    expect(screen.getByRole('button', { name: 'Retry' })).toBeVisible()
  })
})
