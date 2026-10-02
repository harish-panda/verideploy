import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { SignIn } from '../pages/SignIn'
import type { TenantContext } from '../types'
import { TeamPanel } from './TeamPanel'
import { TwoStepSettings } from './TwoStep'

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const session = (overrides: Record<string, unknown> = {}) => ({
  access_token: 'signed.session.token', token_type: 'Bearer', expires_at: Math.floor(Date.now() / 1000) + 3600,
  tenant_id: 'tenant-1', tenant_name: 'Acme', tenant_slug: 'acme', actor_id: 'maya@acme.test', display_name: 'Maya', role: 'tenant_admin',
  ...overrides,
})

const context: TenantContext = { id: 'tenant-1', name: 'Acme', slug: 'acme', actor: 'maya@acme.test', token: 'old.session.token', role: 'tenant_admin', expiresAt: Math.floor(Date.now() / 1000) + 3600 }

const setup = { secret: 'JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP', otpauth_uri: 'otpauth://totp/VeriDeploy:maya%40acme.test?secret=JBSWY3DPEHPK3PXP', issuer: 'VeriDeploy', account: 'maya@acme.test (acme)' }
const codes = Array.from({ length: 10 }, (_, index) => `abcde-${String(index).padStart(5, 'f')}`)

beforeEach(() => {
  localStorage.clear()
  window.location.hash = ''
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('two-step sign-in', () => {
  it('asks for a code after the password and accepts a recovery code instead', async () => {
    const bodies: unknown[] = []
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      bodies.push([url, JSON.parse(String(init?.body))])
      if (url.endsWith('/auth/login')) return json({ mfa_required: true, mfa_token: 'challenge.token.value', expires_at: 1 })
      return json(session({ recovery_codes_remaining: 2 }))
    })
    const onComplete = vi.fn()
    render(<SignIn onComplete={onComplete} theme="light" setTheme={() => {}} />)
    await userEvent.type(screen.getByLabelText('Organization'), 'acme')
    await userEvent.type(screen.getByLabelText('Email'), 'maya@acme.test')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-horse-battery')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Enter your code' })).toBeVisible()
    const verify = screen.getByRole('button', { name: 'Verify and sign in' })
    expect(verify).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Use a recovery code' }))
    await userEvent.type(screen.getByLabelText('Recovery code'), 'abcde-fghjk')
    await userEvent.click(verify)
    await waitFor(() => expect(onComplete).toHaveBeenCalled())
    expect(bodies.at(-1)).toEqual(['/api/v1/auth/mfa/verify', { mfa_token: 'challenge.token.value', code: 'abcde-fghjk' }])
    expect(onComplete.mock.calls[0][1]).toBe(2)
  })

  it('sets it up from Settings, swaps the session at once and shows recovery codes once', async () => {
    const posts: string[] = []
    let enabled = false
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input)
      if (init?.method === 'POST') posts.push(url)
      if (url.endsWith('/auth/mfa/setup')) return json(setup)
      if (url.endsWith('/auth/mfa/enable')) {
        enabled = true
        return json({ recovery_codes: codes, session: session({ access_token: 'two.step.session' }) })
      }
      return json({ enabled, enabled_at: enabled ? '2026-10-02T10:00:00' : null, recovery_codes_remaining: enabled ? 10 : 0, required_by_organization: false })
    })
    const onSessionChange = vi.fn()
    render(<TwoStepSettings context={context} onSessionChange={onSessionChange} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Set up' }))
    const dialog = screen.getByRole('dialog', { name: 'Set up two-step sign-in' })
    expect(await within(dialog).findByRole('img', { name: 'QR code for maya@acme.test (acme)' })).toBeVisible()
    expect(dialog).toHaveTextContent('JBSW Y3DP EHPK 3PXP')
    await userEvent.type(within(dialog).getByLabelText('6-digit code'), '12a3456')
    expect(within(dialog).getByLabelText('6-digit code')).toHaveValue('123456')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Turn on two-step sign-in' }))

    expect(await within(dialog).findByRole('list', { name: 'Recovery codes' })).toHaveTextContent(codes[0])
    // The password-only session stops working once the second step is on, so it is replaced now.
    expect(onSessionChange).toHaveBeenCalledWith(expect.objectContaining({ token: 'two.step.session' }))
    await userEvent.click(within(dialog).getByRole('button', { name: 'I saved my codes' }))
    expect(await screen.findByText('On')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Turn off' })).toBeEnabled()
    expect(posts).toEqual(['/api/v1/auth/mfa/setup', '/api/v1/auth/mfa/enable'])
  })

  it('keeps members who must enroll on the setup page until they do', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify({ ...context, mfaEnrollmentRequired: true }))
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/auth/mfa/setup')) return json(setup)
      if (url.endsWith('/auth/mfa/enable')) return json({ recovery_codes: codes, session: session() })
      return json([])
    })
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Set up two-step sign-in' })).toBeVisible()
    expect(screen.queryByRole('navigation', { name: 'Sections' })).toBeNull()
    await userEvent.type(await screen.findByLabelText('6-digit code'), '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Turn on two-step sign-in' }))
    await userEvent.click(await screen.findByRole('button', { name: 'I saved my codes' }))
    expect(await screen.findByRole('navigation', { name: 'Sections' })).toBeVisible()
    expect(JSON.parse(localStorage.getItem('verideploy.tenant-context')!).mfaEnrollmentRequired).toBe(false)
  })

  it('moves a signed-in member to setup when the organization starts requiring it', async () => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify(context))
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      if (String(input).endsWith('/auth/mfa/setup')) return json(setup)
      return json({ detail: { code: 'mfa_enrollment_required', message: 'Your organization requires two-step sign-in.' } }, 403)
    })
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Set up two-step sign-in' })).toBeVisible()
    // One refused refresh, then only setup: the page must not keep retrying in the background.
    await new Promise((resolve) => window.setTimeout(resolve, 200))
    const calls = fetchMock.mock.calls.map(([input]) => String(input))
    expect(calls.filter((url) => !url.includes('/auth/mfa/')).length).toBeLessThanOrEqual(4)
    expect(calls.filter((url) => url.endsWith('/auth/mfa/setup'))).toHaveLength(1)
  })

  it('lets admins reset another member’s two-step sign-in, after a warning', async () => {
    const posts: string[] = []
    const member = { id: 'u-2', tenant_id: 'tenant-1', email: 'dev@acme.test', display_name: 'Dev', role: 'developer', is_active: true, mfa_enabled: true, created_by: 'maya@acme.test', created_at: '2026-10-01T10:00:00', last_login_at: null }
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'POST') {
        posts.push(String(input))
        return json({ ...member, mfa_enabled: false })
      }
      return json([member])
    })
    render(<TeamPanel context={context} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Reset two-step sign-in for Dev' }))
    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveTextContent('confirming who is asking')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Reset two-step sign-in' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Dev can set up two-step sign-in again.')
    expect(posts).toEqual(['/api/v1/users/u-2/mfa/reset'])
    expect(screen.queryByRole('button', { name: 'Reset two-step sign-in for Dev' })).toBeNull()
  })
})
