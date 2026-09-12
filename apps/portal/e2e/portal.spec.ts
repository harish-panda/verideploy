import { expect, test } from '@playwright/test'

const release = {
  id: 'release-demo', tenant_id: 'tenant-demo', workload_id: 'workload-demo',
  commit_sha: 'a'.repeat(40), artifact_digest: `sha256:${'b'.repeat(64)}`,
  state: 'blocked', evidence_revision: 4, created_by: 'harish-demo',
  created_at: '2026-09-12T12:00:00Z',
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('verideploy.tenant-context', JSON.stringify({ id: 'tenant-demo', name: 'Harish Demo Lab', actor: 'harish-demo' })))
  await page.route('**/api/v1/**', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/releases')) return route.fulfill({ json: [release] })
    if (path.endsWith('/audit-events')) return route.fulfill({ json: [{ id: 'audit-1', actor_id: 'harish-demo', action: 'release.evaluated', target_type: 'release', target_id: release.id, outcome: 'success', details: {}, occurred_at: '2026-09-12T12:02:00Z' }] })
    if (path.endsWith(`/releases/${release.id}`)) return route.fulfill({ json: { ...release, evidence: [{ id: 'ev-1', release_id: release.id, kind: 'vulnerability_scan', status: 'fail', source: 'trivy', content_hash: 'c'.repeat(64), payload: { critical: 2, high: 3 }, observed_at: '2026-09-12T12:01:00Z' }], decisions: [{ id: 'decision-1', release_id: release.id, policy_version: 'phase1-v1', evidence_revision: 4, outcome: 'blocked', summary: 'One or more mandatory release-safety gates failed.', decided_at: '2026-09-12T12:02:00Z', rule_results: [{ rule_id: 'vulnerabilities.no_critical', outcome: 'fail', severity: 'critical', message: 'Critical vulnerabilities were found.', remediation: 'Patch or replace the affected dependency.' }] }] } })
    return route.fulfill({ status: 404, json: { detail: 'Not found' } })
  })
})

test('shows an explainable blocked release and supports keyboard navigation', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Ship with evidence, not assumptions.' })).toBeVisible()
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible()
  await expect(page.getByText('Critical vulnerabilities were found.')).toBeVisible()
  await expect(page.getByText('Patch or replace the affected dependency.')).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(page.locator(':focus')).toBeVisible()
  await page.locator(':focus').evaluate((element) => (element as HTMLElement).blur())
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-blocked-dashboard.png', fullPage: true })
})

test('keeps the operational flow usable at mobile width', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Prove blocked release' })).toBeVisible()
})
