import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { PortalUser, TenantContext } from '../types'
import { TeamPanel } from './TeamPanel'

const context: TenantContext = {
  id: 'tenant-1',
  name: 'Alpha Team',
  actor: 'owner@alpha.test',
  token: 'signed.session.token',
  role: 'tenant_admin',
}

function member(email: string, role: PortalUser['role']): PortalUser {
  return {
    id: email,
    tenant_id: 'tenant-1',
    email,
    display_name: email.split('@')[0],
    role,
    is_active: true,
    created_by: 'owner@alpha.test',
    created_at: '2026-09-26T10:00:00Z',
    last_login_at: null,
  }
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('TeamPanel', () => {
  // This project does not enable Vitest globals, so Testing Library cleanup is explicit.
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('lists members and adds one with a chosen role', async () => {
    let created: unknown
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) => {
      if (init?.method === 'POST') {
        created = JSON.parse(String(init.body))
        return json(member('viewer@alpha.test', 'viewer'), 201)
      }
      return json([member('owner@alpha.test', 'tenant_admin')])
    })

    render(<TeamPanel context={context} />)
    expect(await screen.findByText('owner (you)')).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'Add member' }))
    expect(screen.getByRole('dialog', { name: 'Add a member' })).toBeVisible()
    expect(screen.getByLabelText('Name')).toHaveFocus()
    await userEvent.type(screen.getByLabelText('Name'), 'Read Only')
    await userEvent.type(screen.getByLabelText('Email'), 'viewer@alpha.test')
    await userEvent.type(screen.getByLabelText(/Initial password/), 'viewer-password-123')
    expect(screen.getByRole('group', { name: 'Role' })).toBeVisible()
    expect(screen.getByRole('radio', { name: /^Developer/ })).toBeChecked()
    await userEvent.click(screen.getByRole('radio', { name: /^Viewer/ }))
    expect(screen.getByRole('radio', { name: /^Viewer/ })).toBeChecked()
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))

    expect(await screen.findByRole('status')).toHaveTextContent('viewer@alpha.test can now sign in as Viewer.')
    expect(created).toEqual({
      email: 'viewer@alpha.test',
      display_name: 'Read Only',
      password: 'viewer-password-123',
      role: 'viewer',
    })
    // The dialog closes on success, so the password field no longer exists.
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByText('viewer')).toBeVisible()
  })

  it('warns before granting tenant admin and reports conflicts', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) =>
      init?.method === 'POST'
        ? json({ detail: { code: 'user_email_conflict', message: 'A user with that email already exists.' } }, 409)
        : json([]),
    )
    render(<TeamPanel context={context} />)
    expect(await screen.findByText('No members yet.')).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'Add member' }))
    await userEvent.click(screen.getByRole('radio', { name: /^Admin/ }))
    expect(screen.getByText(/including members and settings/)).toBeVisible()
    expect(screen.getByRole('note')).toHaveTextContent('Only choose this for people you trust')

    await userEvent.type(screen.getByLabelText('Name'), 'Dup')
    await userEvent.type(screen.getByLabelText('Email'), 'dup@alpha.test')
    await userEvent.type(screen.getByLabelText(/Initial password/), 'duplicate-pass-1')
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('already exists')
    // A failed create keeps the dialog open so the admin can correct it.
    expect(screen.getByRole('dialog')).toBeVisible()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('shows a retryable error when members cannot load', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'Role cannot perform this operation' }, 403))
    render(<TeamPanel context={context} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Role cannot perform this operation')
    expect(screen.getByRole('button', { name: 'Retry' })).toBeVisible()
  })

  it('deactivates a member only after confirming the consequences', async () => {
    const patches: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) => {
      if (init?.method === 'PATCH') {
        patches.push(JSON.parse(String(init.body)))
        return json({ ...member('dev@alpha.test', 'developer'), is_active: false })
      }
      return json([member('owner@alpha.test', 'tenant_admin'), member('dev@alpha.test', 'developer'), member('root@alpha.test', 'platform_admin')])
    })
    render(<TeamPanel context={context} />)
    expect(await screen.findByText('owner (you)')).toBeVisible()
    // Your own row and super admins have no actions.
    expect(screen.queryByRole('button', { name: 'Deactivate owner' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Deactivate root' })).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: 'Deactivate dev' }))
    const dialog = screen.getByRole('dialog', { name: 'Deactivate dev?' })
    expect(within(dialog).getByRole('list', { name: 'What will happen' })).toHaveTextContent('signed out everywhere right away')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Deactivate member' }))

    expect(patches).toEqual([{ is_active: false }])
    expect(await screen.findByRole('status')).toHaveTextContent('dev has been deactivated and signed out.')
    const row = screen.getByText('dev').closest('tr')!
    expect(within(row).getByText('Deactivated')).toBeVisible()
    expect(within(row).getByRole('button', { name: 'Reactivate dev' })).toBeVisible()
  })

  it('changes a member role', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_input, init) =>
      init?.method === 'PATCH'
        ? json(member('dev@alpha.test', 'approver'))
        : json([member('owner@alpha.test', 'tenant_admin'), member('dev@alpha.test', 'developer')]),
    )
    render(<TeamPanel context={context} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Change role of dev' }))
    expect(screen.getByRole('button', { name: 'Save role' })).toBeDisabled()
    await userEvent.click(screen.getByRole('radio', { name: /^Approver/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Save role' }))
    expect(await screen.findByRole('status')).toHaveTextContent('dev is now Approver.')
  })
})
