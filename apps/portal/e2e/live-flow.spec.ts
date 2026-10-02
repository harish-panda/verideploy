import { expect, test } from '@playwright/test'

test.skip(!process.env.VERIDEPLOY_LIVE_E2E, 'Set VERIDEPLOY_LIVE_E2E=1 with the API running')

test('runs promoted, aborted, and blocked releases through the real control plane', async ({ page }) => {
  const suffix = Date.now().toString(36)
  const signIn = async (organization: string, email: string, password: string) => {
    await page.getByLabel('Organization').fill(organization)
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  }

  // Only the seeded super admin can create organizations.
  await page.goto('/')
  await signIn('verideploy', 'admin@verideploy.local', process.env.VERIDEPLOY_E2E_ADMIN_PASSWORD ?? 'VeriDeploy@Admin2026')
  await page.getByRole('link', { name: 'Organizations' }).click()
  await page.getByRole('button', { name: 'New organization' }).click()
  await page.getByLabel('Organization name').fill(`E2E Lab ${suffix}`)
  await page.getByLabel('Name', { exact: true }).fill('Harish')
  await page.getByLabel('Email').fill('harish@verideploy.test')
  await page.getByLabel('Initial password').fill('live-e2e-password')
  await page.getByRole('button', { name: 'Create organization' }).click()
  await expect(page.getByRole('status')).toContainText('is ready')
  await page.getByRole('button', { name: /Account menu/ }).click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()

  await signIn(`e2e-lab-${suffix}`, 'harish@verideploy.test', 'live-e2e-password')
  await expect(page.getByRole('heading', { name: 'Welcome back, Harish' })).toBeVisible()
  // Decline the first-visit tour offer so it does not cover the evidence screenshots.
  await page.getByRole('region', { name: 'Product tour' }).getByRole('button', { name: 'Not now' }).click()

  const runScenario = async (name: string) => {
    await page.getByRole('button', { name: 'Run demo' }).click()
    await page.getByRole('menuitem', { name: new RegExp(name) }).click()
  }

  await runScenario('Passing release')
  await expect(page.getByLabel('Release status: Approved').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('All mandatory release-safety gates passed.')).toBeVisible()
  await expect(page.getByText('New version fully rolled out')).toBeVisible()
  await expect(page.getByText('100% on new version')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase4-canary-promoted.png', fullPage: true })

  await runScenario('Failing rollout')
  await expect(page.getByText('New version stopped safely')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('0% on new version')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase4-canary-aborted.png', fullPage: true })

  await runScenario('Blocked release')
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('One or more mandatory release-safety gates failed.')).toBeVisible()
  await expect(page.getByText('Critical vulnerabilities: 2')).toBeVisible()
  await expect(page.getByText('Patch or replace affected dependencies and rebuild the artifact.')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase1-blocked-live.png', fullPage: true })

  await runScenario('AI agent release')
  await expect(page.getByText('AI agent', { exact: true }).last()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('Risky actions need a person')).toBeVisible()
  await expect(page.getByText(/phase5-workload-v1/)).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase5-ai-agent.png', fullPage: true })

  await runScenario('MCP server release')
  await expect(page.getByText('MCP server', { exact: true }).last()).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('Protocol 2026-07-28', { exact: true })).toBeVisible()
  await expect(page.getByText('Sign-in is locked to this server')).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase5-mcp-server.png', fullPage: true })

  await page.getByRole('link', { name: 'Runtime lab' }).click()
  const runtimeLab = page.getByRole('region', { name: 'Live services' })
  await runtimeLab.getByRole('button', { name: 'Check services' }).click()
  await expect(runtimeLab.getByText('ready', { exact: true })).toHaveCount(3)
  await expect(runtimeLab.getByText('Protocol 2026-07-28')).toBeVisible()

  await runtimeLab.getByRole('button', { name: 'Ask the agent' }).click()
  await expect(runtimeLab.getByText(/Recommendation: ACCEPT/)).toBeVisible()
  await expect(runtimeLab.getByText('assess_release_readiness', { exact: true })).toBeVisible()
  await expect(runtimeLab.getByRole('list', { name: 'Agent execution trace' })).toBeVisible()
  await page.screenshot({ path: '../../docs/evidence/screenshots/phase6-three-workloads.png', fullPage: true })
})
