import { expect, test } from '@playwright/test'

function channelToLinear(channel: number) {
  const normalized = channel / 255
  return normalized <= 0.04045 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4
}

function luminance(color: string) {
  const channels = color.match(/\d+(?:\.\d+)?/g)?.slice(0, 3).map(Number)
  if (!channels || channels.length !== 3) throw new Error(`Unsupported color: ${color}`)
  const [red, green, blue] = channels.map(channelToLinear)
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

function contrast(foreground: string, background: string) {
  const lighter = Math.max(luminance(foreground), luminance(background))
  const darker = Math.min(luminance(foreground), luminance(background))
  return (lighter + 0.05) / (darker + 0.05)
}

const release = {
  id: 'release-demo', tenant_id: 'tenant-demo', workload_id: 'workload-demo',
  commit_sha: 'a'.repeat(40), artifact_digest: `sha256:${'b'.repeat(64)}`,
  state: 'blocked', evidence_revision: 5, created_by: 'harish-demo',
  created_at: '2026-09-12T12:00:00Z',
  workload_name: 'Checkout API', workload_type: 'application', project_id: 'project-demo',
  project_name: 'Checkout', team_id: null, team_name: null,
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('verideploy.tenant-context', JSON.stringify({ id: 'tenant-demo', name: 'Harish Demo Lab', slug: 'harish-demo-lab', actor: 'harish-demo', token: 'mocked.session.token', role: 'developer', expiresAt: Math.floor(Date.now() / 1000) + 3600 }))
    if (!localStorage.getItem('verideploy.theme')) localStorage.setItem('verideploy.theme', 'dark')
    // A returning user: the first-visit tour offer would otherwise cover the evidence screenshots.
    localStorage.setItem('verideploy.tour.tenant-demo.harish-demo', 'dismissed')
  })
  await page.route('**/api/v1/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/releases/stats')) return route.fulfill({ json: { all: 1, approved: 0, warning: 0, blocked: 1, pending: 0 } })
    if (path.endsWith('/releases')) return route.fulfill({ json: [release], headers: { 'X-Total-Count': '1' } })
    if (path.endsWith('/audit-events/stats')) return route.fulfill({ json: { all: 1, success: 1, failure: 0 } })
    if (path.endsWith('/inbox') || path.endsWith('/teams')) return route.fulfill({ json: [] })
    if (path.endsWith('/audit-events')) return route.fulfill({ json: [{ id: 'audit-1', actor_id: 'harish-demo', action: 'release.evaluated', target_type: 'release', target_id: release.id, outcome: 'success', details: {}, occurred_at: '2026-09-12T12:02:00Z' }] })
    if (path.endsWith(`/releases/${release.id}`)) return route.fulfill({ json: { ...release, workload: { id: 'workload-demo', tenant_id: 'tenant-demo', project_id: 'project-demo', name: 'Checkout API', workload_type: 'application', profile: { profile_version: '1', service_account: 'verideploy' }, created_at: '2026-09-12T12:00:00Z' }, evidence: [{ id: 'ev-1', release_id: release.id, kind: 'vulnerability_scan', status: 'fail', source: 'trivy', content_hash: 'c'.repeat(64), subject_digest: release.artifact_digest, report_format: 'trivy-json', schema_version: '2', tool_version: '0.69.1', integrity_verified: true, payload: { critical: 2, high: 3 }, observed_at: '2026-09-12T12:01:00Z' }], decisions: [{ id: 'decision-1', release_id: release.id, policy_version: 'phase2-v1', evidence_revision: 5, outcome: 'blocked', summary: 'One or more mandatory release-safety gates failed.', decided_at: '2026-09-12T12:02:00Z', rule_results: [{ rule_id: 'vulnerabilities.no_critical', outcome: 'fail', severity: 'critical', message: 'Critical vulnerabilities were found.', remediation: 'Patch or replace the affected dependency.' }] }], deployments: [], rollouts: [] } })
    return route.fulfill({ status: 404, json: { detail: 'Not found' } })
  })
})

test('shows an explainable blocked release and supports keyboard navigation', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Welcome back/ })).toBeVisible()
  await page.getByRole('link', { name: /Checkout API/ }).first().click()
  await expect(page).toHaveURL(/#\/releases\/release-demo$/)
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible()
  await expect(page.getByText('Critical vulnerabilities were found.')).toBeVisible()
  await expect(page.getByText('Patch or replace the affected dependency.')).toBeVisible()
  const releaseFlow = page.getByRole('list', { name: 'Release safety stages' })
  await expect(releaseFlow.getByText('Policy check')).toBeVisible()
  await expect(releaseFlow.getByText('Blocked')).toBeVisible()
  await expect(releaseFlow.getByText('Deploy', { exact: true })).toBeVisible()
  await expect(releaseFlow.getByText('Stopped')).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.locator(':focus')).toBeVisible()
  await page.locator(':focus').evaluate((element) => (element as HTMLElement).blur())
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-bento-dark.png', fullPage: true })
})

test('supports persistent light and dark themes with readable core contrast', async ({ page }) => {
  await page.goto('/#/releases/release-demo')
  await expect(page.getByRole('heading', { name: 'One or more mandatory release-safety gates failed.' })).toBeVisible()

  const body = page.locator('body')
  const darkColors = await body.evaluate((element) => {
    const styles = getComputedStyle(element)
    return { foreground: styles.color, background: styles.backgroundColor }
  })
  expect(contrast(darkColors.foreground, darkColors.background)).toBeGreaterThanOrEqual(4.5)
  for (const selector of ['.nav-item--active', '.button--primary', '.status--blocked']) {
    const colors = await page.locator(selector).first().evaluate((element) => {
      const styles = getComputedStyle(element)
      return { foreground: styles.color, background: styles.backgroundColor }
    })
    expect(contrast(colors.foreground, colors.background)).toBeGreaterThanOrEqual(4.5)
  }
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')

  await page.getByRole('button', { name: 'Use light theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await expect.poll(() => page.evaluate(() => localStorage.getItem('verideploy.theme'))).toBe('light')
  await page.waitForTimeout(250)

  const lightColors = await body.evaluate((element) => {
    const styles = getComputedStyle(element)
    return { foreground: styles.color, background: styles.backgroundColor }
  })
  expect(contrast(lightColors.foreground, lightColors.background)).toBeGreaterThanOrEqual(4.5)
  for (const selector of ['.nav-item--active', '.button--primary', '.status--blocked']) {
    const colors = await page.locator(selector).first().evaluate((element) => {
      const styles = getComputedStyle(element)
      return { foreground: styles.color, background: styles.backgroundColor }
    })
    expect(contrast(colors.foreground, colors.background)).toBeGreaterThanOrEqual(4.5)
  }
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-bento-light.png', fullPage: true })

  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
})

test('keeps the operational flow usable at mobile width', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Run demo' })).toBeVisible()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('link', { name: /Releases/ }).click()
  await expect(page.getByRole('heading', { name: 'Releases' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  expect(overflow).toBeLessThanOrEqual(0)
})

test('provides platform-sized onboarding fields in both themes', async ({ page }) => {
  await page.addInitScript(() => localStorage.removeItem('verideploy.tenant-context'))
  await page.goto('/')

  for (const input of await page.locator('input').all()) {
    const box = await input.boundingBox()
    expect(box?.height).toBeGreaterThanOrEqual(44)
  }
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-onboarding-dark.png', fullPage: true })

  await page.getByRole('button', { name: 'Toggle theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  await page.waitForTimeout(250)
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-onboarding-light.png', fullPage: true })
})
