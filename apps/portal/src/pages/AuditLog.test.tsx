import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import type { AuditEvent } from '../types'
import { AuditLogPage } from './AuditLog'

function event(index: number, overrides: Partial<AuditEvent> = {}): AuditEvent {
  return {
    id: `event-${index}`,
    actor_id: `person${index}@acme.test`,
    action: 'auth.login',
    target_type: 'user',
    target_id: `target-${index}`,
    outcome: 'success',
    details: {},
    // Later indexes are newer, so the default newest-first sort puts event-30 on top.
    occurred_at: `2026-09-26T10:${String(index).padStart(2, '0')}:00`,
    ...overrides,
  }
}

const events = [
  ...Array.from({ length: 29 }, (_, index) => event(index + 1)),
  event(30, { action: 'auth.login_failed', outcome: 'failure', actor_id: 'intruder@acme.test' }),
]

const bodyRows = () => within(screen.getByRole('table', { name: 'Audit events' })).getAllByRole('row').slice(1)

describe('AuditLogPage', () => {
  // This project does not enable Vitest globals, so Testing Library cleanup is explicit.
  afterEach(() => cleanup())

  it('pages newest-first results with friendly event names', async () => {
    render(<AuditLogPage audit={events} />)
    expect(bodyRows()).toHaveLength(25)
    expect(bodyRows()[0]).toHaveTextContent('Sign-in failed')
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 1–25 of 30 events')

    await userEvent.click(screen.getByRole('button', { name: 'Next page' }))
    expect(bodyRows()).toHaveLength(5)
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Rows per page' }), '50')
    expect(bodyRows()).toHaveLength(30)
  })

  it('filters by outcome tab and sorts by column', async () => {
    render(<AuditLogPage audit={events} />)
    expect(screen.getByRole('button', { name: /Failed\s*1/ })).toHaveAttribute('aria-pressed', 'false')
    await userEvent.click(screen.getByRole('button', { name: /Failed\s*1/ }))
    expect(bodyRows()).toHaveLength(1)
    expect(bodyRows()[0]).toHaveTextContent('intruder@acme.test')

    await userEvent.click(screen.getByRole('button', { name: /All events/ }))
    const time = screen.getByRole('columnheader', { name: /Time/ })
    expect(time).toHaveAttribute('aria-sort', 'descending')
    await userEvent.click(within(time).getByRole('button'))
    expect(time).toHaveAttribute('aria-sort', 'ascending')
    expect(bodyRows()[0]).toHaveTextContent('person1@acme.test')
  })
})
