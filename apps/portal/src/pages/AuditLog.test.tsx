import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AuditEvent, TenantContext } from '../types'
import { AuditLogPage } from './AuditLog'

const context: TenantContext = { id: 'tenant-1', name: 'Acme', actor: 'admin@acme.test', token: 't', role: 'tenant_admin' }

function event(index: number, overrides: Partial<AuditEvent> = {}): AuditEvent {
  return {
    id: `event-${index}`,
    actor_id: `person${index}@acme.test`,
    action: 'auth.login',
    target_type: 'user',
    target_id: `target-${index}`,
    outcome: 'success',
    details: {},
    occurred_at: `2026-09-26T10:${String(index).padStart(2, '0')}:00`,
    ...overrides,
  }
}

const events = [
  ...Array.from({ length: 29 }, (_, index) => event(index + 1)),
  event(30, { action: 'auth.login_failed', outcome: 'failure', actor_id: 'intruder@acme.test' }),
  event(31, { action: 'release.created', actor_id: 'priya@acme.test', target_type: 'release' }),
]

const json = (body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', ...headers } })

/** A tiny stand-in for the API that applies the same filters, order and paging. */
function fakeServer() {
  const requests: URL[] = []
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://portal.test')
    requests.push(url)
    const params = url.searchParams
    const q = params.get('q')?.toLowerCase()
    const action = params.get('action')
    let rows = events.filter((item) =>
      (!q || [item.action, item.actor_id, item.target_type, item.target_id].some((value) => value.toLowerCase().includes(q))) &&
      (!action || item.action === action || item.action.startsWith(`${action}.`)),
    )
    if (url.pathname.endsWith('/stats')) {
      const failures = rows.filter((item) => item.outcome !== 'success').length
      return json({ all: rows.length, success: rows.length - failures, failure: failures })
    }
    if (params.get('outcome')) rows = rows.filter((item) => item.outcome === params.get('outcome'))
    rows = [...rows].sort((x, y) => x.occurred_at.localeCompare(y.occurred_at))
    if (params.get('order') !== 'oldest') rows.reverse()
    const offset = Number(params.get('offset') ?? 0)
    const limit = Number(params.get('limit') ?? 100)
    return json(rows.slice(offset, offset + limit), { 'X-Total-Count': String(rows.length) })
  })
  return requests
}

const bodyRows = () => within(screen.getByRole('table', { name: 'Audit events' })).getAllByRole('row').slice(1)
const lastListRequest = (requests: URL[]) => requests.filter((url) => url.pathname === '/api/v1/audit-events').at(-1)!

describe('AuditLogPage', () => {
  let requests: URL[]
  beforeEach(() => { requests = fakeServer() })
  // This project does not enable Vitest globals, so Testing Library cleanup is explicit.
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('pages on the server with friendly event names', async () => {
    render(<AuditLogPage context={context} version={0} onUnauthorized={() => {}} />)
    await waitFor(() => expect(bodyRows()).toHaveLength(25))
    expect(bodyRows()[0]).toHaveTextContent('Release created')
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 1–25 of 31 events')
    expect(lastListRequest(requests).searchParams.get('limit')).toBe('25')

    await userEvent.click(screen.getByRole('button', { name: 'Next page' }))
    await waitFor(() => expect(bodyRows()).toHaveLength(6))
    expect(lastListRequest(requests).searchParams.get('offset')).toBe('25')
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled()
  })

  it('filters by outcome, kind and search, and reverses time order', async () => {
    render(<AuditLogPage context={context} version={0} onUnauthorized={() => {}} />)
    const failed = await screen.findByRole('button', { name: /Failed\s*1/ })
    await userEvent.click(failed)
    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    expect(bodyRows()[0]).toHaveTextContent('intruder@acme.test')
    expect(lastListRequest(requests).searchParams.get('outcome')).toBe('failure')

    await userEvent.click(screen.getByRole('button', { name: /All events/ }))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Filter by kind of event' }), 'release')
    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    expect(lastListRequest(requests).searchParams.get('action')).toBe('release')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Filter by kind of event' }), '')
    await userEvent.type(screen.getByRole('searchbox', { name: 'Search audit events' }), 'person1@')
    await waitFor(() => expect(lastListRequest(requests).searchParams.get('q')).toBe('person1@'))
    // The search is debounced: typing sent one request for the final text, not one per key.
    expect(requests.filter((url) => url.searchParams.get('q')?.startsWith('pers') && url.pathname === '/api/v1/audit-events')).toHaveLength(1)

    const time = screen.getByRole('columnheader', { name: /Time/ })
    expect(time).toHaveAttribute('aria-sort', 'descending')
    await userEvent.click(within(time).getByRole('button'))
    await waitFor(() => expect(lastListRequest(requests).searchParams.get('order')).toBe('oldest'))
    expect(time).toHaveAttribute('aria-sort', 'ascending')
  })
})
