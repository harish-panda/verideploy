import { expect, test } from '@playwright/test'

test.skip(!process.env.VERIDEPLOY_LIVE_E2E, 'Set VERIDEPLOY_LIVE_E2E=1 with the API running')

test('runs promoted, aborted, and blocked releases through the real control plane', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /create demo tenant/i }).click()
  await expect(page.getByRole('heading', { name: 'Ship with evidence, not assumptions.' })).toBeVisible()

  await page.getByRole('button', { name: 'Run safe release' }).click()
  await expect(page.getByLabel('Release status: Approved').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('All mandatory release-safety gates passed.')).toBeVisible()
  await expect(page.getByText('Candidate promoted')).toBeVisible()
  await expect(page.getByText('100% candidate traffic')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase4-canary-promoted.png', fullPage: true })

  await page.getByRole('button', { name: 'Prove unsafe canary' }).click()
  await expect(page.getByText('Candidate stopped safely')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('0% candidate traffic')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase4-canary-aborted.png', fullPage: true })

  await page.getByRole('button', { name: 'Prove blocked release' }).click()
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('One or more mandatory release-safety gates failed.')).toBeVisible()
  await expect(page.getByText('Critical vulnerabilities: 2')).toBeVisible()
  await expect(page.getByText('Patch or replace affected dependencies and rebuild the artifact.')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-blocked-live.png', fullPage: true })

  await page.getByRole('button', { name: 'Prove AI agent release' }).click()
  await expect(page.getByText('AI agent', { exact: true }).last()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('High-impact approval')).toBeVisible()
  await expect(page.getByText(/phase5-workload-v1/)).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase5-ai-agent.png', fullPage: true })

  await page.getByRole('button', { name: 'Prove MCP server release' }).click()
  await expect(page.getByText('MCP server', { exact: true }).last()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('Protocol 2026-07-28', { exact: true })).toBeVisible()
  await expect(page.getByText('Bound authorization')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase5-mcp-server.png', fullPage: true })

  const runtimeLab = page.getByRole('region', { name: 'Three real processes, one verified interaction' })
  await runtimeLab.getByRole('button', { name: 'Check services' }).click()
  await expect(runtimeLab.getByText('ready', { exact: true })).toHaveCount(3)
  await expect(runtimeLab.getByText('Protocol 2026-07-28')).toBeVisible()

  await runtimeLab.getByRole('button', { name: 'Run agent + MCP' }).click()
  await expect(runtimeLab.getByText(/Recommendation: ACCEPT/)).toBeVisible()
  await expect(runtimeLab.getByText('assess_release_readiness', { exact: true })).toBeVisible()
  await expect(runtimeLab.getByRole('list', { name: 'Agent execution trace' })).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase6-three-workloads.png', fullPage: true })
})
