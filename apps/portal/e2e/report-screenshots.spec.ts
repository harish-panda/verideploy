import { expect, test } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'

/**
 * Captures one screenshot per portal page for the final report appendix.
 *
 * It reads a seeded demo company (and asks the agent one read-only question), so the figures
 * stay comparable between runs.
 * Run it against the disposable stack with Brightpath Commerce in it:
 *
 *   ./deploy/scripts/e2e-stack.sh
 *   .venv/bin/python deploy/scripts/seed_demo_company.py --base-url http://127.0.0.1:8100
 *   cd apps/portal && VERIDEPLOY_REPORT_SCREENSHOTS=1 VERIDEPLOY_E2E_BASE_URL=http://127.0.0.1:5199 \
 *     npx playwright test e2e/report-screenshots.spec.ts
 *
 * Files land in docs/evidence/screenshots/report/; they are referenced from both formats under docs/report/.
 */
test.skip(!process.env.VERIDEPLOY_REPORT_SCREENSHOTS, 'Set VERIDEPLOY_REPORT_SCREENSHOTS=1 with a seeded e2e stack running')
test.describe.configure({ mode: 'serial' })

const ORG = process.env.VERIDEPLOY_REPORT_ORG ?? 'brightpath'
const PASSWORD = process.env.VERIDEPLOY_REPORT_PASSWORD ?? 'Brightpath@Demo2026'
const ADMIN = `maya.chen@${ORG}.test`
const DEVELOPER = `aisha.khan@${ORG}.test`
const SUPER_ORG = 'verideploy'
const SUPER_EMAIL = process.env.VERIDEPLOY_SUPER_EMAIL ?? 'admin@verideploy.local'
const SUPER_PASSWORD = process.env.VERIDEPLOY_SUPER_PASSWORD ?? 'VeriDeploy@Admin2026'
const OUT = '../../docs/evidence/screenshots/report'

type Release = { id: string; state: string; workload_id: string; workload_name: string }
type Named = { id: string; name: string }

const ids: { supplyChainBlock?: string; supplyChainPrevious?: string; mcpBlock?: string; approved?: string; warning?: string; searchService?: string; payments?: string } = {}

async function token(request: APIRequestContext, org: string, email: string, password: string) {
  const response = await request.post('/api/v1/auth/login', { data: { tenant_slug: org, email, password } })
  expect(response.ok(), `sign-in as ${email}: ${response.status()}`).toBeTruthy()
  return (await response.json()).access_token as string
}

async function read<T>(request: APIRequestContext, bearer: string, path: string): Promise<T> {
  const response = await request.get(`/api/v1${path}`, { headers: { Authorization: `Bearer ${bearer}` } })
  expect(response.ok(), `GET ${path}: ${response.status()}`).toBeTruthy()
  return response.json() as Promise<T>
}

async function signIn(page: Page, email: string, org = ORG, password = PASSWORD) {
  await page.goto('/')
  await page.getByLabel('Organization').fill(org)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: /^Welcome back/ })).toBeVisible()
  // The first-visit tour offer would otherwise sit over the bottom-right corner of every figure.
  const offer = page.getByRole('region', { name: 'Product tour' })
  if (await offer.isVisible()) await offer.getByRole('button', { name: 'Not now' }).click()
}

/** Open a route, wait for its heading and the data under it, then write one full-page figure. */
async function shot(page: Page, file: string, hash: string, heading: string | RegExp) {
  await page.goto(`/${hash}`)
  await expect(page.getByRole('heading', { name: heading }).first()).toBeVisible()
  await page.waitForLoadState('networkidle')
  await expect(page.getByText('Loading', { exact: false }).first()).toBeHidden({ timeout: 15_000 }).catch(() => {})
  await page.waitForTimeout(600) // chart and meter transitions
  await page.screenshot({ path: `${OUT}/${file}.png`, fullPage: true })
}

/** The runtime lab is only worth a figure with a real agent answer under it. */
async function runtimeLab(page: Page) {
  await page.goto('/#/runtime')
  await expect(page.getByRole('heading', { name: 'Runtime lab' })).toBeVisible()
  // The picker holds the most recent releases, so ask about a blocked one when it is listed.
  const picker = page.getByLabel('Release to ask about')
  await expect(picker.locator('option').nth(1)).toBeAttached()
  const blocked = picker.locator('option', { hasText: 'blocked' }).first()
  if (await blocked.count()) await picker.selectOption(await blocked.getAttribute('value') ?? '')
  await page.getByRole('button', { name: 'Explain this release' }).click()
  await expect(page.getByRole('region', { name: 'Live agent answer' })).toBeVisible({ timeout: 30_000 })
  await page.waitForTimeout(400)
  await page.screenshot({ path: `${OUT}/19-runtime-lab.png`, fullPage: true })
}

test.beforeAll(async ({ playwright, baseURL }) => {
  const request = await playwright.request.newContext({ baseURL })
  const bearer = await token(request, ORG, ADMIN, PASSWORD)
  const releases = await read<Release[]>(request, bearer, '/releases?limit=100')
  const pick = (state: string, service: string) =>
    releases.find((release) => release.state === state && release.workload_name === service)?.id
  // Named services, so each figure always shows the same story as docs/operations/DEMO-COMPANY.md.
  ids.supplyChainBlock = pick('blocked', 'Payment Gateway')
  ids.supplyChainPrevious = pick('approved', 'Payment Gateway')
  ids.mcpBlock = pick('blocked', 'Legacy Inventory MCP')
  ids.warning = pick('warning', 'Fraud Scoring')
  ids.approved = pick('approved', 'Checkout API')
  const workloads = await read<Named[]>(request, bearer, '/workloads')
  ids.searchService = workloads.find((workload) => workload.name === 'Search Service')?.id
  const teams = await read<Named[]>(request, bearer, '/teams')
  ids.payments = teams.find((team) => team.name === 'Payments')?.id
  for (const [name, value] of Object.entries(ids)) expect(value, `seeded ${name}`).toBeTruthy()
  await request.dispose()
})

test.beforeEach(async ({ page }) => {
  // The report is printed, so every figure uses the light theme.
  await page.addInitScript(() => localStorage.setItem('verideploy.theme', 'light'))
  await page.setViewportSize({ width: 1440, height: 900 })
})

test('sign-in page', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible()
  await page.getByLabel('Organization').fill(ORG)
  await page.getByLabel('Email').fill(ADMIN)
  await page.screenshot({ path: `${OUT}/01-sign-in.png`, fullPage: true })
})

test('admin pages', async ({ page }) => {
  await signIn(page, ADMIN)
  await shot(page, '02-overview', '#/', /^Welcome back/)
  await shot(page, '03-inbox', '#/inbox', 'Inbox')
  await shot(page, '04-releases', '#/releases', 'Releases')
  await shot(page, '05-release-blocked-supply-chain', `#/releases/${ids.supplyChainBlock}`, 'Details')
  await shot(page, '06-release-blocked-mcp', `#/releases/${ids.mcpBlock}`, 'Details')
  await shot(page, '07-release-approved', `#/releases/${ids.approved}`, 'Details')
  await shot(page, '08-release-warning', `#/releases/${ids.warning}`, 'Details')
  // Compare only reads two releases of one service: the running Payment Gateway and its blocked successor.
  await shot(page, '09-compare', `#/compare?a=${ids.supplyChainBlock}&b=${ids.supplyChainPrevious}`, 'Compare releases')
  await shot(page, '10-services', '#/services', 'Services')
  await shot(page, '11-monitoring', '#/monitoring', 'Monitoring')
  await shot(page, '12-service-detail', `#/monitoring/${ids.searchService}`, /Search Service/)
  await shot(page, '13-alerts', '#/monitoring?view=alerts', 'Monitoring')
  await shot(page, '14-teams', '#/teams', 'Teams')
  await shot(page, '15-team-detail', `#/teams/${ids.payments}`, /Payments/)
  await shot(page, '16-members', '#/members', 'Members')
  await shot(page, '17-compliance', '#/compliance', 'Compliance')
  await shot(page, '18-audit-log', '#/audit', 'Audit log')
  await runtimeLab(page)
  await shot(page, '20-settings', '#/settings', 'Settings')
})

test('developer view of another team', async ({ page }) => {
  await signIn(page, DEVELOPER)
  await shot(page, '22-developer-overview', '#/', /^Welcome back/)
  await shot(page, '23-developer-inbox', '#/inbox', 'Inbox')
})

test('platform admin pages', async ({ page }) => {
  await signIn(page, SUPER_EMAIL, SUPER_ORG, SUPER_PASSWORD)
  await shot(page, '21-system', '#/system', 'System')
  await shot(page, '24-organizations', '#/organizations', 'Organizations')
})
