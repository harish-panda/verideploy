import { createHmac } from 'node:crypto'
import { expect, test } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'

/**
 * Everything an organization admin can do, driven through the portal against a real API.
 * Run it against the disposable stack from deploy/scripts/e2e-stack.sh, never against
 * .local/data: it creates an organization, members, teams and releases.
 */
test.skip(!process.env.VERIDEPLOY_LIVE_E2E, 'Set VERIDEPLOY_LIVE_E2E=1 with deploy/scripts/e2e-stack.sh running')
test.describe.configure({ mode: 'serial' })

const suffix = Date.now().toString(36)
const ORG = `admin-e2e-${suffix}`
const ADMIN = { name: 'Ada Admin', email: `ada@${ORG}.test` }
const PASSWORD = 'Admin-e2e-password-1'
let adminPassword = PASSWORD
const PEOPLE = [
  { name: 'Dana Developer', email: `dana@${ORG}.test`, role: 'Developer' },
  { name: 'Arlo Approver', email: `arlo@${ORG}.test`, role: 'Approver' },
  { name: 'Vera Viewer', email: `vera@${ORG}.test`, role: 'Viewer' },
  { name: 'Tomas Temp', email: `tomas@${ORG}.test`, role: 'Developer' },
]

async function apiToken(request: APIRequestContext, org: string, email: string, password: string) {
  const response = await request.post('/api/v1/auth/login', { data: { tenant_slug: org, email, password } })
  expect(response.ok(), `sign-in as ${email}`).toBeTruthy()
  return (await response.json()).access_token as string
}

async function api<T = Record<string, unknown>>(request: APIRequestContext, token: string, method: 'GET' | 'POST', path: string, data?: unknown, headers: Record<string, string> = {}): Promise<T> {
  const response = await request.fetch(`/api/v1${path}`, { method, data, headers: { Authorization: `Bearer ${token}`, ...headers } })
  expect(response.ok(), `${method} ${path}: ${response.status()} ${await response.text()}`).toBeTruthy()
  return response.json() as Promise<T>
}

async function signIn(page: Page, email = ADMIN.email, password = adminPassword) {
  await page.goto('/')
  await page.getByLabel('Organization').fill(ORG)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: /^Welcome back/ })).toBeVisible()
  // The first-visit tour offer would otherwise sit over the bottom-right corner.
  const offer = page.getByRole('region', { name: 'Product tour' })
  if (await offer.isVisible()) await offer.getByRole('button', { name: 'Not now' }).click()
}

/** A TOTP code (RFC 6238), as an authenticator app would show it, for the step `offset` from now. */
function totp(secret: string, offset = 0) {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  let bits = ''
  for (const char of secret.replace(/\s|=/g, '').toUpperCase()) bits += alphabet.indexOf(char).toString(2).padStart(5, '0')
  const key = Buffer.from(bits.match(/.{8}/g)!.map((byte) => parseInt(byte, 2)))
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) + offset))
  const digest = createHmac('sha1', key).update(counter).digest()
  const start = digest[digest.length - 1] & 0x0f
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, '0')
}

async function open(page: Page, hash: string) {
  await page.goto(`/${hash}`)
}

/** CI submits a release with five clean scans and the policy approves it; nothing is deployed. */
async function shipApprovedRelease(request: APIRequestContext, token: string, teamId: string | null, name: string) {
  const tag = `${name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${Date.now().toString(36)}`
  const project = await api<{ id: string }>(request, token, 'POST', '/projects', { slug: tag, name, team_id: teamId, repository_url: `https://git.example.test/${tag}` })
  const workload = await api<{ id: string }>(request, token, 'POST', '/workloads', { project_id: project.id, name, workload_type: 'application', profile: { service_account: 'e2e-app' } })
  const seed = Array.from({ length: 64 }, () => Math.floor(Math.random() * 16).toString(16)).join('')
  const digest = `sha256:${seed}`
  const image = `ghcr.io/example/${tag}`
  const release = await api<{ id: string }>(request, token, 'POST', '/releases', { workload_id: workload.id, commit_sha: seed.slice(0, 40), artifact_digest: digest }, { 'Idempotency-Key': crypto.randomUUID() })
  // Clean reports in the scanners' own formats, each bound to the release's image digest.
  const scans: [string, unknown][] = [
    ['sbom', { subject_digest: digest, report: { bomFormat: 'CycloneDX', specVersion: '1.6', metadata: { tools: { components: [{ type: 'application', name: 'syft', version: '1.20.0' }] } }, components: [{ type: 'library', name: 'fastapi', version: '0.115.6' }] } }],
    ['vulnerabilities', { subject_digest: digest, tool_version: '0.69.1', report: { SchemaVersion: 2, ArtifactName: image, ArtifactType: 'container_image', Results: [{ Target: image, Vulnerabilities: [] }] } }],
    ['secrets', { subject_digest: digest, tool_version: '8.30.0', report: [] }],
    ['signature', { subject_digest: digest, tool_version: '2.6.1', verified: true, report: [{ critical: { identity: { 'docker-reference': image }, image: { 'docker-manifest-digest': digest }, type: 'cosign container image signature' }, optional: { Issuer: 'https://token.actions.githubusercontent.com' } }] }],
    ['provenance', { subject_digest: digest, tool_version: '2.6.1', verified: true, report: { _type: 'https://in-toto.io/Statement/v1', subject: [{ name: image, digest: { sha256: seed } }], predicateType: 'https://slsa.dev/provenance/v1', predicate: { buildDefinition: { buildType: 'https://actions.github.io/buildtypes/workflow/v1' }, runDetails: { builder: { id: 'https://github.com/actions/runner' } } } } }],
  ]
  for (const [kind, body] of scans) await api(request, token, 'POST', `/releases/${release.id}/evidence/${kind}`, body)
  const decision = await api<{ outcome: string }>(request, token, 'POST', `/releases/${release.id}/evaluate`)
  expect(decision.outcome).toBe('approved')
  return { releaseId: release.id, workloadId: workload.id }
}

/** What Argo CD and the verification job report back once the desired state is applied. */
async function reportSyncedAndHealthy(request: APIRequestContext, token: string, deployment: { id: string; desired_digest: string }) {
  await api(request, token, 'POST', `/deployments/${deployment.id}/sync`)
  const desired = deployment.desired_digest
  await api(request, token, 'POST', `/deployments/${deployment.id}/verify`, {
    observed_digest: desired,
    checks: [
      { check_name: 'rollout_complete', status: 'pass', observed_value: '2/2', expected_value: '2/2' },
      { check_name: 'readiness', status: 'pass', observed_value: 'ready', expected_value: 'ready' },
      { check_name: 'image_digest', status: 'pass', observed_value: desired, expected_value: desired },
      { check_name: 'telemetry', status: 'pass', observed_value: 'scrape_ok', expected_value: 'scrape_ok' },
    ],
  })
}

/** A developer's canary that passed runtime analysis and now waits for a person to approve it. */
async function shipCanaryAwaitingApproval(request: APIRequestContext, token: string, teamId: string | null, name: string) {
  const { releaseId, workloadId } = await shipApprovedRelease(request, token, teamId, name)
  const deployment = await api<{ id: string; desired_digest: string }>(request, token, 'POST', `/releases/${releaseId}/deployments`, { environment: 'production', strategy: 'canary', replicas: 2 })
  await reportSyncedAndHealthy(request, token, deployment)
  const rollout = await api<{ id: string }>(request, token, 'POST', `/deployments/${deployment.id}/rollouts`, { stable_digest: `sha256:${'0'.repeat(64)}`, auto_promote: false, requires_manual_approval: true })
  await api(request, token, 'POST', `/rollouts/${rollout.id}/analyses`, { source: 'e2e', error_rate_percent: 0.1, p95_latency_ms: 150, availability_percent: 99.99, sample_count: 500 })
  return { releaseId, rolloutId: rollout.id, workloadId }
}

test.beforeAll(async ({ request }) => {
  const platform = await apiToken(request, 'verideploy', 'admin@verideploy.local', process.env.VERIDEPLOY_E2E_ADMIN_PASSWORD ?? 'VeriDeploy@Admin2026')
  await api(request, platform, 'POST', '/organizations', { name: `Admin E2E ${suffix}`, slug: ORG, admin_name: ADMIN.name, admin_email: ADMIN.email, admin_password: PASSWORD })
})

test('admin adds members, changes a role and deactivates someone', async ({ page, request }) => {
  await signIn(page)
  // Admins govern their own organization only; platform pages stay hidden.
  await expect(page.getByRole('link', { name: 'Members' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Organizations' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'System' })).toHaveCount(0)

  await open(page, '#/members')
  for (const person of PEOPLE) {
    await page.getByRole('button', { name: 'Add member' }).click()
    const dialog = page.getByRole('dialog', { name: 'Add a member' })
    await dialog.getByLabel('Name').fill(person.name)
    await dialog.getByLabel('Email').fill(person.email)
    await dialog.getByLabel('Initial password').fill(PASSWORD)
    await dialog.locator('label.radio-card', { hasText: person.role }).click()
    await dialog.getByRole('button', { name: 'Create account' }).click()
    await expect(page.getByRole('status')).toContainText(`${person.email} can now sign in as ${person.role}`)
  }

  const temp = PEOPLE[3]
  await page.getByRole('button', { name: `Change role of ${temp.name}` }).click()
  const roleDialog = page.getByRole('dialog', { name: `Change role of ${temp.name}` })
  await roleDialog.locator('label.radio-card', { hasText: 'Viewer' }).click()
  await roleDialog.getByRole('button', { name: 'Save role' }).click()
  await expect(page.getByRole('row', { name: new RegExp(temp.name) })).toContainText('Viewer')

  await page.getByRole('button', { name: `Deactivate ${temp.name}` }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Deactivate member' }).click()
  await expect(page.getByRole('button', { name: `Reactivate ${temp.name}` })).toBeVisible()
  // With the right password, a deactivated member is told why (ADR 0025); wrong guesses stay 401.
  const refused = await request.post('/api/v1/auth/login', { data: { tenant_slug: ORG, email: temp.email, password: PASSWORD } })
  expect(refused.status()).toBe(403)
  expect(await refused.text()).toContain('account_deactivated')
})

test('admin creates a team and gives it a maintainer', async ({ page }) => {
  await signIn(page)
  await open(page, '#/teams')
  await page.getByRole('button', { name: 'New team' }).click()
  const dialog = page.getByRole('dialog', { name: 'New team' })
  await dialog.getByLabel('Team name').fill('Payments')
  await dialog.getByLabel(/Description/).fill('Checkout and payment processing.')
  await dialog.getByRole('button', { name: 'Create team' }).click()
  // A new team opens on its own page.
  await expect(page.getByRole('heading', { name: 'Payments', level: 1 })).toBeVisible()

  await page.getByRole('button', { name: 'Add member' }).click()
  const add = page.getByRole('dialog')
  const person = add.getByLabel('Person')
  const dana = await person.locator('option', { hasText: 'Dana Developer' }).getAttribute('value')
  await person.selectOption(dana!)
  await add.locator('label.radio-card', { hasText: 'Maintainer' }).click()
  await add.getByRole('button', { name: 'Add to team' }).click()
  await expect(page.getByRole('table', { name: 'Payments members' })).toContainText('Dana Developer')
  await expect(page.getByRole('table', { name: 'Payments members' })).toContainText('Maintainer')
})

test('admin runs releases of every kind and assigns a service to a team', async ({ page }) => {
  await signIn(page)
  const runDemo = async (name: string) => {
    await page.getByRole('button', { name: 'Run demo' }).click()
    await page.getByRole('menuitem', { name: new RegExp(name) }).click()
  }
  await runDemo('Passing release')
  await expect(page.getByText('New version fully rolled out')).toBeVisible({ timeout: 15_000 })
  await runDemo('Failing rollout')
  await expect(page.getByText('New version stopped safely')).toBeVisible({ timeout: 15_000 })
  await runDemo('Blocked release')
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible({ timeout: 15_000 })
  await runDemo('AI agent release')
  await expect(page.getByText('Risky actions need a person')).toBeVisible({ timeout: 15_000 })
  await runDemo('MCP server release')
  await expect(page.getByText('Sign-in is locked to this server')).toBeVisible({ timeout: 15_000 })

  await open(page, '#/services')
  await page.getByRole('button', { name: 'Change owner of project Payments Safe Path' }).click()
  const dialog = page.getByRole('dialog')
  const owner = dialog.getByLabel('Owning team')
  const payments = await owner.locator('option', { hasText: 'Payments' }).getAttribute('value')
  await owner.selectOption(payments!)
  await dialog.getByRole('button', { name: 'Save owner' }).click()
  await expect(page.getByRole('status')).toBeVisible()
  await open(page, '#/teams')
  await expect(page.getByRole('row', { name: /Payments/ })).toContainText('1')
})

test('admin puts a blocked release on legal hold and downloads its evidence', async ({ page }) => {
  await signIn(page)
  await open(page, '#/services')
  await page.getByRole('link', { name: 'Open latest release of Checkout API Candidate' }).click()
  await expect(page.getByLabel('Release status: Blocked').first()).toBeVisible()
  await expect(page.getByText('One or more mandatory release-safety gates failed.')).toBeVisible()

  await page.getByRole('button', { name: 'Legal hold' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Why is this release held?').fill('Security review SEC-e2e')
  await dialog.getByRole('button', { name: 'Place hold' }).click()
  await expect(page.getByRole('status')).toContainText('Legal hold placed')
  await expect(page.getByRole('button', { name: 'Release hold' })).toBeVisible()

  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Evidence bundle' }).click()
  expect((await download).suggestedFilename()).toMatch(/\.json$/)
  await expect(page.getByRole('status')).toContainText('bundle_hash')
})

test('admin approves a teammate’s rollout from the inbox, but never their own', async ({ page, request }) => {
  const adminToken = await apiToken(request, ORG, ADMIN.email, adminPassword)
  const teams = await api<{ id: string; slug: string }[]>(request, adminToken, 'GET', '/teams')
  const payments = teams.find((team) => team.slug === 'payments')!
  const dana = await apiToken(request, ORG, PEOPLE[0].email, PASSWORD)
  const theirs = await shipCanaryAwaitingApproval(request, dana, payments.id, 'Refund API')

  // Separation of duties holds for admins too.
  const own = await shipCanaryAwaitingApproval(request, adminToken, null, 'Admin Tooling')
  const refused = await request.post(`/api/v1/rollouts/${own.rolloutId}/approve`, { data: { reason: 'Approving my own work' }, headers: { Authorization: `Bearer ${adminToken}` } })
  expect(refused.status()).toBe(409)
  expect(await refused.text()).toContain('separation_of_duties_required')

  await signIn(page)
  await open(page, '#/inbox')
  const item = page.locator('li, article, div.inbox-item').filter({ hasText: 'Refund API' }).filter({ has: page.getByRole('button', { name: 'Approve promotion' }) }).last()
  await item.getByRole('button', { name: 'Approve promotion' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Why is it safe to promote?').fill('Canary met every objective for the full bake time.')
  await dialog.getByRole('button', { name: 'Approve promotion' }).click()
  await expect(page.getByRole('status')).toBeVisible()

  const rollout = await api<{ state: string; approved_by: string }>(request, adminToken, 'GET', `/rollouts/${theirs.rolloutId}`)
  expect(rollout.state).toBe('promoted')
  expect(rollout.approved_by).toBe(ADMIN.email)
})

test('admin monitors services, tunes objectives and acknowledges alerts', async ({ page, request }) => {
  await signIn(page)
  await open(page, '#/monitoring')
  await page.getByRole('button', { name: 'Monitor the runtime lab' }).first().click()
  await expect(page.getByRole('link', { name: /VeriDeploy API/ })).toBeVisible()

  await open(page, '#/monitoring?view=alerts')
  await page.getByRole('button', { name: 'Acknowledge' }).first().click()
  await expect(page.getByText('Acknowledged', { exact: true }).first()).toBeVisible()

  const token = await apiToken(request, ORG, ADMIN.email, adminPassword)
  const workloads = await api<{ id: string; name: string }[]>(request, token, 'GET', '/workloads')
  const checkout = workloads.find((workload) => workload.name === 'Checkout API')!
  await open(page, `#/monitoring/${checkout.id}`)
  await page.getByLabel('p95 latency objective (ms)').fill('400')
  await page.getByRole('button', { name: 'Save settings' }).click()
  await expect(page.getByText('Monitoring settings saved.')).toBeVisible()
})

test('admin verifies and exports the audit trail and the compliance report', async ({ page }) => {
  await signIn(page)
  await open(page, '#/audit')
  await page.getByRole('button', { name: 'Verify integrity' }).click()
  await expect(page.getByText('The audit trail is intact.')).toBeVisible()
  const json = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export JSON' }).click()
  expect((await json).suggestedFilename()).toMatch(/\.json$/)
  const csv = page.waitForEvent('download')
  await page.getByRole('button', { name: 'CSV' }).click()
  expect((await csv).suggestedFilename()).toMatch(/\.csv$/)

  await open(page, '#/compliance')
  await expect(page.getByRole('heading', { name: /NIST SSDF/ })).toBeVisible()
  const report = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download report' }).click()
  expect((await report).suggestedFilename()).toBeTruthy()
})

test('admin sets organization policy, reviews retention and changes the password', async ({ page }) => {
  await signIn(page)
  await open(page, '#/settings')
  const ownership = page.getByRole('switch', { name: 'Require team ownership' })
  await ownership.click()
  await page.getByRole('dialog').getByRole('button', { name: 'Require ownership' }).click()
  await expect(ownership).toHaveAttribute('aria-checked', 'true')

  // Every report here is minutes old, so the preview offers nothing to prune and the action
  // stays disabled; pruning itself is covered by apps/api/tests/test_governance.py.
  await expect(page.getByText('Ready to prune')).toBeVisible()
  await expect(page.getByText('0 scan reports')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Apply retention' })).toBeDisabled()

  const next = 'Admin-e2e-password-2'
  await page.getByLabel('Current password').fill(adminPassword)
  await page.getByLabel('New password', { exact: true }).fill(next)
  await page.getByLabel('Confirm new password').fill(next)
  await page.getByRole('button', { name: 'Update password' }).click()
  await expect(page.getByText('Your password was changed.')).toBeVisible()
  adminPassword = next

  await page.getByRole('button', { name: /Account menu/ }).click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()
  await signIn(page)
})

test('admin registers services, and the form warns about settings the policy would block', async ({ page, request }) => {
  await signIn(page)
  await open(page, '#/services')
  await page.getByRole('button', { name: 'Register service' }).first().click()
  let dialog = page.getByRole('dialog', { name: 'Register a service' })
  await dialog.getByLabel('Service name').fill('Loyalty API')
  await expect(dialog.getByLabel('Short name')).toHaveValue('loyalty-api')
  const team = dialog.getByLabel('Owning team')
  await team.selectOption((await team.locator('option', { hasText: 'Payments' }).getAttribute('value'))!)
  await dialog.getByLabel('Repository URL').fill('https://git.example.test/payments/loyalty-api')
  await dialog.getByLabel('Reachable from the public internet').check()
  await dialog.getByLabel('Requires sign-in').uncheck()
  await expect(dialog.getByRole('note')).toContainText('A public service without sign-in will be blocked')
  await dialog.getByLabel('Requires sign-in').check()
  await expect(dialog.getByRole('note')).toHaveCount(0)
  await dialog.getByLabel('Monitor this service').check()
  await dialog.getByLabel('p95 latency objective (ms)').fill('300')
  await dialog.getByRole('button', { name: 'Register service' }).click()
  await expect(page.getByRole('status')).toContainText('Loyalty API is registered')
  await expect(page.getByRole('status')).toContainText('Its health now appears under Monitoring')

  // An AI agent with a write tool needs human approval for it, or its releases are blocked.
  await page.getByRole('button', { name: 'Register service' }).first().click()
  dialog = page.getByRole('dialog', { name: 'Register a service' })
  await dialog.getByLabel('Service name').fill('Refund Agent')
  await dialog.getByLabel('Repository URL').fill('https://git.example.test/payments/refund-agent')
  await dialog.locator('label.radio-card', { hasText: /^AI agent/ }).click()
  await dialog.getByLabel('Model provider').fill('OpenAI-compatible')
  await dialog.getByLabel('Model', { exact: true }).fill('support-model')
  await dialog.getByLabel('Capabilities').fill('refund-triage')
  await dialog.getByLabel('Name', { exact: true }).fill('issue_refund')
  await dialog.getByLabel('Access').selectOption('write')
  await dialog.getByLabel('Scopes').fill('refunds:write')
  await dialog.getByLabel('Purpose').fill('Refund a customer order')
  await expect(dialog.getByRole('note')).toContainText('Write and execute tools need human approval')
  await dialog.getByLabel('A person must approve each call').check()
  await expect(dialog.getByRole('note')).toHaveCount(0)
  await dialog.getByRole('button', { name: 'Register service' }).click()
  await expect(page.getByRole('status')).toContainText('Refund Agent is registered')

  const token = await apiToken(request, ORG, ADMIN.email, adminPassword)
  const workloads = await api<{ name: string; workload_type: string; profile: Record<string, unknown> }[]>(request, token, 'GET', '/workloads')
  const agent = workloads.find((workload) => workload.name === 'Refund Agent')!
  expect(agent.workload_type).toBe('ai_agent')
  expect(agent.profile.tools).toEqual([expect.objectContaining({ name: 'issue_refund', access: 'write', requires_human_approval: true })])
  const loyalty = workloads.find((workload) => workload.name === 'Loyalty API')!
  expect(loyalty.profile).toMatchObject({ public_access: true, authentication_required: true })
})

test('admin deploys an approved release and starts its canary from the release page', async ({ page, request }) => {
  const token = await apiToken(request, ORG, ADMIN.email, adminPassword)
  const { releaseId } = await shipApprovedRelease(request, token, null, 'Gift Cards API')
  await signIn(page)
  await open(page, `#/releases/${releaseId}`)
  await expect(page.getByRole('heading', { name: 'Deployment' })).toBeVisible()
  await page.getByRole('button', { name: 'Deploy' }).click()
  const dialog = page.getByRole('dialog', { name: 'Deploy Gift Cards API?' })
  await expect(dialog.getByRole('list', { name: 'What will happen' })).toContainText('pinned to')
  await dialog.getByLabel('Replicas').fill('3')
  await dialog.getByRole('button', { name: 'Deploy' }).click()
  await expect(page.getByRole('status')).toContainText('Deployment to production written')
  await expect(page.getByRole('heading', { name: 'Waiting for GitOps sync' })).toBeVisible()
  await expect(page.getByText('once Argo CD has synced the deployment')).toBeVisible()

  // Argo CD applies the manifest and the verification job reports it healthy.
  const detail = await api<{ deployments: { id: string; desired_digest: string; replicas_desired: number }[] }>(request, token, 'GET', `/releases/${releaseId}`)
  expect(detail.deployments[0].replicas_desired).toBe(3)
  await reportSyncedAndHealthy(request, token, detail.deployments[0])
  await page.reload()
  await page.getByRole('button', { name: 'Start rollout' }).click()
  const start = page.getByRole('dialog', { name: 'Start the rollout?' })
  await expect(start.getByLabel('Stable version to return to')).toHaveValue(`sha256:${'0'.repeat(64)}`)
  await start.getByLabel('Max p95 latency (ms)').fill('400')
  await start.getByRole('button', { name: 'Start rollout' }).click()
  await expect(page.getByRole('status')).toContainText('Rollout started')
  await expect(page.getByLabel('Progressive delivery decision')).toContainText('progressing')
  await expect(page.getByText('10% on new version')).toBeVisible()
})

test('admin pauses, resumes, aborts and rolls back a rollout from the release page', async ({ page, request }) => {
  const token = await apiToken(request, ORG, ADMIN.email, adminPassword)
  const { releaseId } = await shipApprovedRelease(request, token, null, 'Search Suggest')
  const deployment = await api<{ id: string; desired_digest: string }>(request, token, 'POST', `/releases/${releaseId}/deployments`, { environment: 'production', strategy: 'canary', replicas: 2 })
  await reportSyncedAndHealthy(request, token, deployment)
  await api(request, token, 'POST', `/deployments/${deployment.id}/rollouts`, { stable_digest: `sha256:${'1'.repeat(64)}`, auto_promote: true })

  await signIn(page)
  await open(page, `#/releases/${releaseId}`)
  const decision = page.getByLabel('Progressive delivery decision')
  const act = async (button: string, confirm: string, reason: string, state: string) => {
    await page.getByRole('button', { name: button, exact: true }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByRole('button', { name: confirm })).toBeDisabled()
    await dialog.getByLabel('Reason').fill(reason)
    await dialog.getByRole('button', { name: confirm }).click()
    await expect(page.getByRole('status')).toContainText(`Rollout is now ${state}`)
    await expect(decision).toContainText(state)
  }
  await act('Pause', 'Pause rollout', 'Holding while the payments team checks logs.', 'paused')
  await act('Resume', 'Resume rollout', 'Logs are clean; continue the analysis.', 'progressing')
  await act('Abort', 'Abort rollout', 'Error rate rose after the step to 25%.', 'aborted')
  await expect(page.getByText('0% on new version')).toBeVisible()
  await act('Roll back', 'Roll back', 'Return to the last good version for good.', 'rolled back')
  await expect(page.getByRole('heading', { name: 'Deployment rolled back' })).toBeVisible()
  // Nothing more can be done to a rolled-back rollout.
  await expect(page.getByRole('button', { name: /^(Pause|Resume|Abort|Roll back)$/ })).toHaveCount(0)
})

test('admin turns on two-step sign-in, requires it, and members must enroll', async ({ page }) => {
  await signIn(page)
  await open(page, '#/settings')
  await page.getByRole('button', { name: 'Set up' }).click()
  const dialog = page.getByRole('dialog', { name: 'Set up two-step sign-in' })
  await expect(dialog.getByRole('img', { name: /QR code for/ })).toBeVisible()
  const secret = (await dialog.locator('.mfa-key').textContent())!.replace(/\s/g, '')
  await dialog.getByLabel('6-digit code').fill(totp(secret))
  await dialog.getByRole('button', { name: 'Turn on two-step sign-in' }).click()
  await expect(dialog.getByRole('list', { name: 'Recovery codes' }).locator('li')).toHaveCount(10)
  await dialog.getByRole('button', { name: 'I saved my codes' }).click()
  await expect(page.getByRole('heading', { name: 'Two-step sign-in', exact: true })).toBeVisible()

  const policy = page.getByRole('switch', { name: 'Require two-step sign-in' })
  await policy.click()
  await page.getByRole('dialog').getByRole('button', { name: 'Require it' }).click()
  await expect(policy).toHaveAttribute('aria-checked', 'true')

  // Signing in again now takes a code; the one used to enable cannot be replayed, the next works.
  await page.getByRole('button', { name: /Account menu/ }).click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()
  await page.getByLabel('Organization').fill(ORG)
  await page.getByLabel('Email').fill(ADMIN.email)
  await page.getByLabel('Password', { exact: true }).fill(adminPassword)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Enter your code' })).toBeVisible()
  await page.getByLabel('6-digit code').fill(totp(secret, 1))
  await page.getByRole('button', { name: 'Verify and sign in' }).click()
  await expect(page.getByRole('heading', { name: /^Welcome back/ })).toBeVisible()
  await open(page, '#/compliance')
  await page.getByRole('button', { name: 'ISO 27001' }).click()
  await expect(page.getByRole('list', { name: 'Platform checks' })).toContainText('Two-step sign-in is required')

  // A member who has not set it up can do nothing else until they do.
  await page.getByRole('button', { name: /Account menu/ }).click()
  await page.getByRole('menuitem', { name: 'Sign out' }).click()
  await page.getByLabel('Organization').fill(ORG)
  await page.getByLabel('Email').fill(PEOPLE[1].email)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Set up two-step sign-in' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Sections' })).toHaveCount(0)
  const memberSecret = (await page.locator('.mfa-key').textContent())!.replace(/\s/g, '')
  await page.getByLabel('6-digit code').fill(totp(memberSecret))
  await page.getByRole('button', { name: 'Turn on two-step sign-in' }).click()
  await page.getByRole('button', { name: 'I saved my codes' }).click()
  await expect(page.getByRole('heading', { name: /^Welcome back/ })).toBeVisible()
})
