import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

describe('App', () => {
  beforeEach(() => {
    localStorage.clear()
    window.location.hash = ''
  })
  // This project does not enable Vitest globals, so Testing Library cleanup is explicit.
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('starts on an accessible sign-in flow', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Sign in to VeriDeploy' })).toBeVisible()
    expect(screen.getByRole('heading', { name: /know a release is safe/i })).toBeVisible()
    expect(screen.getByRole('img', { name: 'VeriDeploy' })).toBeVisible()
    expect(document.title).toBe('VeriDeploy | Cloud-Native Release Safety')
    expect(screen.getByLabelText('Organization')).toBeRequired()
    expect(screen.getByLabelText('Email')).toBeRequired()
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password')
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled()
    // Organizations are created by a super admin, so there is no public sign-up.
    expect(screen.queryByRole('button', { name: /create/i })).toBeNull()
    expect(screen.getByText(/Ask your organization's admin/)).toBeVisible()
  })

  it('reveals the password on request', async () => {
    render(<App />)
    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text')
    expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('signs in with a password and sends the session as a bearer token', async () => {
    let loginBody: unknown
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/auth/login')) {
        loginBody = JSON.parse(String(init?.body))
        return new Response(JSON.stringify(session('viewer')), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer signed.session.token')
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } })
    })

    render(<App />)
    await userEvent.type(screen.getByLabelText('Organization'), 'Alpha')
    await userEvent.type(screen.getByLabelText('Email'), 'harish@alpha.test')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse-battery')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Welcome back, Harish' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Account menu for harish@alpha.test' })).toBeVisible()
    expect(loginBody).toEqual({
      tenant_slug: 'alpha',
      email: 'harish@alpha.test',
      password: 'correct-horse-battery',
    })
    const stored = JSON.parse(localStorage.getItem('verideploy.tenant-context') ?? '{}')
    expect(stored).toMatchObject({ token: 'signed.session.token', role: 'viewer' })
    expect(JSON.stringify(stored)).not.toContain('correct-horse-battery')
    // Viewers cannot create releases, so the scenario launcher is replaced by a read-only cue.
    expect(screen.queryByRole('button', { name: 'Run demo' })).toBeNull()
    expect(screen.getByText('View only')).toBeVisible()
    expect(screen.queryByRole('link', { name: 'Members' })).toBeNull()
    expect(screen.queryByRole('link', { name: 'Organizations' })).toBeNull()
    expect(fetchMock).toHaveBeenCalled()
  })

  it('reports invalid credentials and clears the password', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({ detail: { code: 'invalid_credentials', message: 'Invalid tenant, email or password.' } }),
        { status: 401 },
      ),
    )
    render(<App />)
    await userEvent.type(screen.getByLabelText('Organization'), 'Alpha')
    await userEvent.type(screen.getByLabelText('Email'), 'harish@alpha.test')
    await userEvent.type(screen.getByLabelText('Password'), 'wrong-password')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid tenant, email or password.')
    expect(screen.getByLabelText('Password')).toHaveValue('')
  })

  it('discards an expired or tokenless session on load', () => {
    localStorage.setItem(
      'verideploy.tenant-context',
      JSON.stringify({
        id: 'tenant-1',
        name: 'Alpha Team',
        actor: 'harish-demo',
        token: 'stale',
        expiresAt: Math.floor(Date.now() / 1000) - 60,
      }),
    )
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Sign in to VeriDeploy' })).toBeVisible()
    expect(localStorage.getItem('verideploy.tenant-context')).toBeNull()
    cleanup()

    localStorage.setItem(
      'verideploy.tenant-context',
      JSON.stringify({ id: 'tenant-1', name: 'Alpha Team', actor: 'harish-demo' }),
    )
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Sign in to VeriDeploy' })).toBeVisible()
    expect(localStorage.getItem('verideploy.tenant-context')).toBeNull()
  })

  it('offers the tour once and starts it from the help button', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify(storedSession('developer')))
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => json([]))
    const { unmount } = render(<App />)
    const prompt = await screen.findByRole('region', { name: 'Product tour' })
    await userEvent.click(within(prompt).getByRole('button', { name: 'Not now' }))
    expect(screen.queryByRole('region', { name: 'Product tour' })).toBeNull()
    unmount()

    // A dismissed prompt stays dismissed, but the help button always starts the tour.
    render(<App />)
    await screen.findByRole('heading', { name: /Welcome back/ })
    expect(screen.queryByRole('region', { name: 'Product tour' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Take the tour' }))
    const dialog = screen.getByRole('dialog', { name: 'Welcome to VeriDeploy' })
    expect(dialog).toHaveTextContent('signed in as a Developer')
    expect(dialog).toHaveTextContent("Change other teams' services")
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('button', { name: 'Take the tour' })).toHaveFocus()
  })

  it('routes between pages and signs out from the account menu', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify(storedSession('tenant_admin')))
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = new URL(String(input), 'http://portal.test')
      if (url.pathname.endsWith('/releases/stats')) return json({ all: 1, approved: 1, warning: 0, blocked: 0, pending: 0 })
      // The list honours the status filter the way the API does.
      if (url.pathname.endsWith('/releases')) return json(url.searchParams.get('state') ? [] : [release])
      return json([])
    })
    render(<App />)
    expect(await screen.findByRole('link', { name: /Checkout API/ })).toBeVisible()
    expect(screen.getByRole('link', { name: /Releases/ })).toHaveTextContent('1')
    expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')

    window.location.hash = '#/releases?status=blocked'
    window.dispatchEvent(new HashChangeEvent('hashchange'))
    expect(await screen.findByRole('heading', { name: 'Releases' })).toBeVisible()
    expect(screen.getByText('No matching releases')).toBeVisible()
    expect(screen.getByRole('link', { name: /Releases/ })).toHaveAttribute('aria-current', 'page')

    window.location.hash = '#/settings'
    window.dispatchEvent(new HashChangeEvent('hashchange'))
    expect(await screen.findByRole('heading', { name: 'Change password' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Members' })).toBeVisible()
    // Organization management is reserved for super admins.
    expect(screen.queryByRole('link', { name: 'Organizations' })).toBeNull()

    await userEvent.click(screen.getByRole('button', { name: /Account menu/ }))
    await userEvent.click(screen.getByRole('menuitem', { name: 'Sign out' }))
    expect(screen.getByRole('heading', { name: 'Sign in to VeriDeploy' })).toBeVisible()
    expect(localStorage.getItem('verideploy.tenant-context')).toBeNull()
  })

  it('lets a super admin create an organization with its first admin', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify(storedSession('platform_admin')))
    window.location.hash = '#/organizations'
    let created: unknown
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (url.endsWith('/organizations') && init?.method === 'POST') {
        created = JSON.parse(String(init.body))
        return json({ id: 'org-2', slug: 'globex-corp', name: 'Globex Corp', created_at: '2026-09-26T10:00:00' }, 201)
      }
      if (url.endsWith('/organizations')) return json([{ id: 'tenant-1', slug: 'alpha', name: 'Alpha Team', created_at: '2026-09-26T09:00:00' }])
      return json([])
    })
    render(<App />)
    expect(await screen.findByText('Alpha Team (yours)')).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'New organization' }))
    await userEvent.type(screen.getByLabelText('Organization name'), 'Globex Corp')
    expect(screen.getByLabelText('Short name')).toHaveValue('globex-corp')
    await userEvent.type(screen.getByLabelText('Name'), 'Hank Scorpio')
    await userEvent.type(screen.getByLabelText('Email'), 'hank@globex.test')
    await userEvent.type(screen.getByLabelText('Initial password'), 'globex-admin-pass')
    await userEvent.click(screen.getByRole('button', { name: 'Create organization' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Globex Corp is ready. hank@globex.test can sign in')
    expect(created).toEqual({
      name: 'Globex Corp',
      slug: 'globex-corp',
      admin_name: 'Hank Scorpio',
      admin_email: 'hank@globex.test',
      admin_password: 'globex-admin-pass',
    })
  })

  it('changes the password and rejects a mismatched confirmation', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify(storedSession('viewer')))
    window.location.hash = '#/settings'
    let body: unknown
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (String(input).endsWith('/auth/password')) {
        body = JSON.parse(String(init?.body))
        return new Response(null, { status: 204 })
      }
      return json([])
    })
    render(<App />)
    await userEvent.type(await screen.findByLabelText('Current password'), 'old-password-123')
    await userEvent.type(screen.getByLabelText('New password'), 'new-password-456')
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'something-else-7')
    await userEvent.click(screen.getByRole('button', { name: 'Update password' }))
    expect(screen.getByRole('alert')).toHaveTextContent('The new passwords do not match.')

    await userEvent.clear(screen.getByLabelText('Confirm new password'))
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'new-password-456')
    await userEvent.click(screen.getByRole('button', { name: 'Update password' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Your password was changed.')
    expect(body).toEqual({ current_password: 'old-password-123', new_password: 'new-password-456' })
  })

  it('returns to sign-in with a notice when the session is rejected', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify(storedSession('developer')))
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(json({ detail: 'A valid bearer identity is required' }, 401))
    render(<App />)
    expect(await screen.findByText('Your session expired. Sign in again to continue.')).toBeVisible()
  })
})

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const release = {
  id: 'release-1',
  tenant_id: 'tenant-1',
  workload_id: 'workload-1',
  commit_sha: 'a'.repeat(40),
  artifact_digest: `sha256:${'b'.repeat(64)}`,
  state: 'approved',
  evidence_revision: 5,
  created_by: 'harish@alpha.test',
  created_at: '2026-09-26T10:00:00',
  workload_name: 'Checkout API',
  workload_type: 'application',
  project_id: 'project-1',
  project_name: 'Checkout',
  team_id: 'team-pay',
  team_name: 'Payments',
}

function storedSession(role: string) {
  return {
    id: 'tenant-1',
    name: 'Alpha Team',
    slug: 'alpha',
    actor: 'harish@alpha.test',
    displayName: 'Harish',
    token: 'signed.session.token',
    role,
    expiresAt: Math.floor(Date.now() / 1000) + 3600,
  }
}

function session(role: string) {
  return {
    access_token: 'signed.session.token',
    token_type: 'Bearer',
    expires_at: Math.floor(Date.now() / 1000) + 3600,
    tenant_id: 'tenant-1',
    tenant_name: 'Alpha Team',
    tenant_slug: 'alpha',
    actor_id: 'harish@alpha.test',
    display_name: 'Harish',
    role,
  }
}
