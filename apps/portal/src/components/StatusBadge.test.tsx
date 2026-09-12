import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { StatusBadge } from './StatusBadge'

describe('StatusBadge', () => {
  it('provides status text and an accessible name instead of color alone', () => {
    render(<StatusBadge state="blocked" />)
    expect(screen.getByLabelText('Release status: Blocked')).toHaveTextContent('Blocked')
  })
})
