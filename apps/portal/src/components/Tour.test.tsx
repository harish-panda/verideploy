import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { markTourSeen, tourFor, tourSeen } from '../tour'
import type { TourStep } from '../tour'
import type { PortalRole, TenantContext } from '../types'
import { Tour } from './Tour'

const contextFor = (role: PortalRole): TenantContext => ({
  id: 'tenant-1',
  name: 'Brightpath Commerce',
  actor: 'maya@brightpath.test',
  token: 'signed.session.token',
  role,
})

const steps: TourStep[] = [
  { id: 'one', title: 'Welcome', body: 'Start here.', can: ['Read things'], cannot: ['Change things'] },
  { id: 'two', title: 'Inbox', body: 'Waiting on you.', route: '#/inbox', target: 'nav-inbox' },
  { id: 'three', title: 'Done', body: 'All set.' },
]

describe('tour content', () => {
  beforeEach(() => localStorage.clear())

  it('shows each role what it can and cannot do, and only the pages it has', () => {
    const viewer = tourFor(contextFor('viewer'))
    expect(viewer[0].cannot).toEqual(['Change anything'])
    const viewerIds = viewer.map((step) => step.id)
    expect(viewerIds).not.toContain('demo')
    expect(viewerIds).not.toContain('members')

    const admin = tourFor(contextFor('tenant_admin')).map((step) => step.id)
    expect(admin).toContain('members')
    expect(admin).toContain('demo')
    expect(admin).not.toContain('organizations')

    const platform = tourFor(contextFor('platform_admin')).map((step) => step.id)
    expect(platform).toEqual(expect.arrayContaining(['organizations', 'system']))
    expect(tourFor(contextFor('approver'))[0].body).toContain('signed in as an Approver')
  })

  it('remembers per person that the tour was offered', () => {
    const maya = contextFor('tenant_admin')
    expect(tourSeen(maya)).toBe(false)
    markTourSeen(maya, 'dismissed')
    expect(tourSeen(maya)).toBe(true)
    expect(tourSeen({ ...maya, actor: 'jordan@brightpath.test' })).toBe(false)
  })
})

describe('Tour', () => {
  beforeEach(() => { window.location.hash = '' })
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('walks forward and back, opens each step’s page and finishes', async () => {
    const onClose = vi.fn()
    render(<Tour steps={steps} onClose={onClose} />)
    const dialog = screen.getByRole('dialog', { name: 'Welcome' })
    expect(dialog).toHaveTextContent('Step 1 of 3')
    expect(screen.getByRole('heading', { name: 'Welcome' })).toHaveFocus()
    expect(screen.getByText('Change things')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Back' })).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(screen.getByRole('dialog', { name: 'Inbox' })).toHaveTextContent('Step 2 of 3')
    expect(window.location.hash).toBe('#/inbox')

    await userEvent.keyboard('{ArrowLeft}')
    expect(screen.getByRole('dialog', { name: 'Welcome' })).toBeVisible()
    await userEvent.keyboard('{ArrowRight}{ArrowRight}')
    expect(screen.queryByRole('button', { name: 'Skip tour' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Finish' }))
    expect(onClose).toHaveBeenCalledWith(true)
  })

  it('ends on Escape or Skip without counting as finished', async () => {
    const onClose = vi.fn()
    render(<Tour steps={steps} onClose={onClose} />)
    await userEvent.keyboard('{Escape}')
    expect(onClose).toHaveBeenLastCalledWith(false)
    await userEvent.click(screen.getByRole('button', { name: 'Skip tour' }))
    expect(onClose).toHaveBeenLastCalledWith(false)
  })

  it('highlights the target when it is on screen', async () => {
    const target = document.createElement('a')
    target.dataset.tour = 'nav-inbox'
    document.body.append(target)
    vi.spyOn(target, 'getBoundingClientRect').mockReturnValue(
      { top: 100, left: 20, width: 200, height: 36, right: 220, bottom: 136, x: 20, y: 100, toJSON: () => ({}) },
    )
    const { container } = render(<Tour steps={steps} onClose={vi.fn()} />)
    expect(container.querySelector('.tour__spotlight')).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    await waitFor(() => expect(container.querySelector('.tour__spotlight')).not.toBeNull())
    target.remove()
  })
})
