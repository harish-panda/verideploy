import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import App from './App'

describe('App', () => {
  beforeEach(() => localStorage.clear())

  it('starts with an accessible local tenant onboarding flow', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: /know why a release is safe/i })).toBeVisible()
    expect(screen.getByRole('img', { name: 'VeriDeploy' })).toHaveAttribute(
      'src',
      '/verideploy-logo.png',
    )
    expect(document.title).toBe('VeriDeploy | Cloud-Native Release Safety')
    expect(screen.getByLabelText('Tenant name')).toBeRequired()
    expect(screen.getByRole('button', { name: /create demo tenant/i })).toBeEnabled()
  })
})
