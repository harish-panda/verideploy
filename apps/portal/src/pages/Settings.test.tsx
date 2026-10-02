import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TenantContext, TenantControls } from '../types'
import { SettingsPage } from './Settings'

const admin: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'admin@acme.test', token: 't', role: 'tenant_admin' }
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const preview = { evidence_candidates: 3, evidence_held: 1, evidence_pruned: 0, audit_candidates: 0, evidence_cutoff: '2026-06-30T10:00:00', audit_cutoff: '2025-09-30T10:00:00' }
const byPath = (input: RequestInfo | URL, controlsBody: unknown) => json(String(input).includes('/retention-preview') ? preview : controlsBody)

const controls: TenantControls = {
  tenant_id: 'tenant-1', max_projects: 25, max_workloads_per_project: 25, max_releases_per_workload: 100,
  evidence_retention_days: 90, audit_retention_days: 365, require_team_ownership: false, updated_by: null, updated_at: '2026-09-27T10:00:00Z',
}

describe('Team ownership setting', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('requires confirmation before enforcing team ownership', async () => {
    const patches: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) => {
      if (init?.method === 'PATCH') {
        patches.push(JSON.parse(String(init.body)))
        return json({ ...controls, require_team_ownership: true, updated_by: 'admin@acme.test' })
      }
      return byPath(_input, controls)
    })
    render(<SettingsPage context={admin} onSessionChange={() => {}} />)
    const toggle = await screen.findByRole('switch', { name: 'Require team ownership' })
    expect(toggle).toHaveAttribute('aria-checked', 'false')
    await userEvent.click(toggle)
    const dialog = screen.getByRole('dialog', { name: 'Require team ownership?' })
    expect(within(dialog).getByRole('list', { name: 'What will happen' })).toHaveTextContent('Developers will be refused')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Require ownership' }))
    expect(patches).toEqual([{ require_team_ownership: true }])
    expect(await screen.findByText('Every project must have an owning team')).toBeVisible()
    expect(screen.getByRole('switch', { name: 'Require team ownership' })).toHaveAttribute('aria-checked', 'true')
  })

  it('shows the policy read-only to developers', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => byPath(input, controls))
    render(<SettingsPage context={{ ...admin, role: 'developer' }} onSessionChange={() => {}} />)
    expect(await screen.findByText('Shared projects are allowed')).toBeVisible()
    expect(screen.queryByRole('switch')).toBeNull()
    expect(screen.getByText('Optional')).toBeVisible()
    // Developers see retention but cannot apply it.
    expect(await screen.findByText('3 scan reports')).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Apply retention' })).toBeNull()
  })

  it('prunes old reports only after confirming, and reports legal holds', async () => {
    const posted: string[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'POST') {
        posted.push(String(input))
        return json({ evidence_pruned: 3, evidence_held: 1, evidence_cutoff: '2026-06-30T10:00:00' })
      }
      return byPath(input, controls)
    })
    render(<SettingsPage context={admin} onSessionChange={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Apply retention' }))
    const dialog = screen.getByRole('dialog', { name: 'Prune 3 old scan reports?' })
    expect(within(dialog).getByRole('list', { name: 'What will happen' })).toHaveTextContent('1 report on legal hold will be kept.')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Prune reports' }))
    expect(posted).toEqual(['/api/v1/retention/apply'])
    expect(await screen.findByText('Pruned 3 reports; 1 kept by legal holds.')).toBeVisible()
  })
})
