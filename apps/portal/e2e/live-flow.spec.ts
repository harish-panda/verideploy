import { expect, test } from '@playwright/test'

test.skip(!process.env.VERIDEPLOY_LIVE_E2E, 'Set VERIDEPLOY_LIVE_E2E=1 with the API running')

test('runs safe and blocked releases through the real control plane', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /create demo tenant/i }).click()
  await expect(page.getByRole('heading', { name: 'Ship with evidence, not assumptions.' })).toBeVisible()

  await page.getByRole('button', { name: 'Run safe release' }).click()
  await expect(page.getByLabel('Release status: Approved').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('All mandatory release-safety gates passed.')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-safe-live.png', fullPage: true })

  await page.getByRole('button', { name: 'Prove blocked release' }).click()
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('One or more mandatory release-safety gates failed.')).toBeVisible()
  await expect(page.getByText('Critical vulnerabilities: 2')).toBeVisible()
  await expect(page.getByText('Patch or replace affected dependencies and rebuild the artifact.')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-blocked-live.png', fullPage: true })
})
