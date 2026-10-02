import type {
  ApiProblem,
  AgentHealth,
  AgentRunResult,
  AuditChain,
  AuditEvent,
  AuditStats,
  ComplianceFramework,
  ComplianceReport,
  BackgroundJob,
  CatalogProject,
  Deployment,
  DirectoryUser,
  InboxItem,
  LoginResponse,
  MfaChallenge,
  MfaEnabled,
  MfaSetup,
  MfaStatus,
  McpToken,
  MonitorAlert,
  MonitoringWindow,
  MonitorTarget,
  MonitorTargetUpdate,
  NewMember,
  NewOrganization,
  Page,
  Organization,
  OrganizationStatus,
  PortalRole,
  PortalUser,
  ProgressiveRollout,
  Release,
  ReleaseDetail,
  ReleaseListItem,
  ReleaseStats,
  RetentionPreview,
  SystemStatus,
  TenantContext,
  Workload,
  RuntimeWorkloadStatus,
  ServiceHealthEntry,
  ServiceMonitoringDetail,
  Team,
  TeamDetail,
  TeamMember,
  TeamRole,
  TenantControls,
} from './types'

const API_BASE = '/api/v1'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** The API's stable error code, such as "mfa_enrollment_required", when it sent one. */
    readonly code?: string,
  ) {
    super(message)
  }
}

async function send(path: string, init: RequestInit = {}, context?: TenantContext): Promise<Response> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  if (init.body) headers.set('Content-Type', 'application/json')
  if (context?.token) headers.set('Authorization', `Bearer ${context.token}`)
  else if (context) {
    headers.set('X-Tenant-ID', context.id)
    headers.set('X-Actor-ID', context.actor)
    headers.set('X-Role', context.role ?? 'developer')
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!response.ok) {
    const problem = (await response.json().catch(() => ({}))) as ApiProblem
    const detail = problem.detail
    // FastAPI validation errors arrive as a list of problems; name the field each one is about.
    const message = typeof detail === 'string' ? detail : Array.isArray(detail) ? validationMessage(detail) : detail?.message
    const code = typeof detail === 'object' && detail !== null && !Array.isArray(detail) ? detail.code : undefined
    throw new ApiError(message ?? `Request failed with status ${response.status}`, response.status, code)
  }
  return response
}

function validationMessage(problems: { msg?: string; loc?: (string | number)[] }[]) {
  const lines = problems.slice(0, 3).map((problem) => {
    const field = (problem.loc ?? []).filter((part) => part !== 'body').join(' › ')
    const text = (problem.msg ?? 'is invalid').replace(/^Value error, /, '')
    return field ? `${field}: ${text}` : text
  })
  return lines.length ? lines.join('; ') : undefined
}

async function request<T>(path: string, init: RequestInit = {}, context?: TenantContext): Promise<T> {
  const response = await send(path, init, context)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

/** A list endpoint's page plus the filtered total from its X-Total-Count header. */
async function requestPage<T>(path: string, context: TenantContext): Promise<Page<T>> {
  const response = await send(path, {}, context)
  const items = (await response.json()) as T[]
  const header = response.headers.get('X-Total-Count')
  return { items, total: header === null ? items.length : Number(header) }
}

function queryString(params: Record<string, string | number | null | undefined>) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== '') query.set(key, String(value))
  }
  const text = query.toString()
  return text ? `?${text}` : ''
}

function toContext(session: LoginResponse): TenantContext {
  return {
    id: session.tenant_id,
    name: session.tenant_name,
    slug: session.tenant_slug,
    actor: session.actor_id,
    displayName: session.display_name,
    token: session.access_token,
    role: session.role,
    expiresAt: session.expires_at,
    mfaEnrollmentRequired: session.mfa_enrollment_required ?? false,
  }
}

export type SignInResult = { kind: 'session'; context: TenantContext; recoveryCodesRemaining: number | null } | { kind: 'mfa'; challenge: MfaChallenge }

/** The password step. Members who use two-step sign-in get a challenge to answer with a code. */
export async function signIn(tenantSlug: string, email: string, password: string): Promise<SignInResult> {
  const result = await request<LoginResponse | MfaChallenge>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ tenant_slug: tenantSlug, email, password }),
  })
  if ('mfa_required' in result) return { kind: 'mfa', challenge: result }
  return { kind: 'session', context: toContext(result), recoveryCodesRemaining: null }
}

export async function verifyMfa(challenge: MfaChallenge, code: string): Promise<SignInResult> {
  const session = await request<LoginResponse>('/auth/mfa/verify', {
    method: 'POST',
    body: JSON.stringify({ mfa_token: challenge.mfa_token, code }),
  })
  return { kind: 'session', context: toContext(session), recoveryCodesRemaining: session.recovery_codes_remaining ?? null }
}

export const getMfaStatus = (context: TenantContext) => request<MfaStatus>('/auth/mfa', {}, context)

export const startMfaSetup = (context: TenantContext) => post<MfaSetup>(context, '/auth/mfa/setup')

/** Confirms the authenticator app; the result's session replaces the current one. */
export async function enableMfa(context: TenantContext, code: string) {
  const result = await post<MfaEnabled>(context, '/auth/mfa/enable', { code })
  return { recoveryCodes: result.recovery_codes, context: toContext(result.session) }
}

export const disableMfa = (context: TenantContext, password: string, code: string) =>
  post<void>(context, '/auth/mfa/disable', { password, code })

export const resetMemberMfa = (context: TenantContext, userId: string) =>
  post<PortalUser>(context, `/users/${userId}/mfa/reset`)

export const isSessionExpired = (context: TenantContext) =>
  context.expiresAt !== undefined && context.expiresAt * 1000 <= Date.now()

export const listUsers = (context: TenantContext) => request<PortalUser[]>('/users', {}, context)

export const createUser = (context: TenantContext, member: NewMember) =>
  request<PortalUser>(
    '/users',
    {
      method: 'POST',
      body: JSON.stringify({
        email: member.email,
        display_name: member.displayName,
        password: member.password,
        role: member.role,
      }),
    },
    context,
  )

export const updateUser = (context: TenantContext, userId: string, changes: { role?: PortalRole; is_active?: boolean }) =>
  request<PortalUser>(`/users/${userId}`, { method: 'PATCH', body: JSON.stringify(changes) }, context)

export const listDirectory = (context: TenantContext) => request<DirectoryUser[]>('/users/directory', {}, context)

export const listTeams = (context: TenantContext) => request<Team[]>('/teams', {}, context)

export const getTeam = (context: TenantContext, id: string) => request<TeamDetail>(`/teams/${id}`, {}, context)

export const createTeam = (context: TenantContext, team: { name: string; slug: string; description: string | null }) =>
  post<Team>(context, '/teams', team)

export const addTeamMember = (context: TenantContext, teamId: string, userId: string, teamRole: TeamRole) =>
  post<TeamMember[]>(context, `/teams/${teamId}/members`, { user_id: userId, team_role: teamRole })

export const updateTeamMember = (context: TenantContext, teamId: string, userId: string, teamRole: TeamRole) =>
  request<TeamMember[]>(`/teams/${teamId}/members/${userId}`, { method: 'PATCH', body: JSON.stringify({ team_role: teamRole }) }, context)

export const removeTeamMember = (context: TenantContext, teamId: string, userId: string) =>
  request<void>(`/teams/${teamId}/members/${userId}`, { method: 'DELETE' }, context)

export const listCatalog = (context: TenantContext) => request<CatalogProject[]>('/projects', {}, context)

export const setProjectOwner = (context: TenantContext, projectId: string, teamId: string | null) =>
  request<CatalogProject>(`/projects/${projectId}`, { method: 'PATCH', body: JSON.stringify({ team_id: teamId }) }, context)

export const getTenantControls = (context: TenantContext) => request<TenantControls>('/tenant-controls', {}, context)

export const updateTenantControls = (context: TenantContext, changes: Partial<Pick<TenantControls, 'require_team_ownership' | 'require_mfa'>>) =>
  request<TenantControls>('/tenant-controls', { method: 'PATCH', body: JSON.stringify(changes) }, context)

export const setOrganizationStatus = (context: TenantContext, organizationId: string, status: OrganizationStatus) =>
  request<Organization>(`/organizations/${organizationId}`, { method: 'PATCH', body: JSON.stringify({ status }) }, context)

export const listMonitoredServices = (context: TenantContext) =>
  request<ServiceHealthEntry[]>('/monitoring/services', {}, context)

export const getServiceMonitoring = (context: TenantContext, workloadId: string, window: MonitoringWindow) =>
  request<ServiceMonitoringDetail>(`/workloads/${workloadId}/monitoring?window=${window}`, {}, context)

export const listMonitorAlerts = (context: TenantContext, state: 'active' | 'resolved' | null = null) =>
  request<MonitorAlert[]>(`/monitoring/alerts${state ? `?state=${state}` : ''}`, {}, context)

export const acknowledgeAlert = (context: TenantContext, alertId: string) =>
  post<MonitorAlert>(context, `/monitoring/alerts/${alertId}/acknowledge`)

export const configureMonitoring = (context: TenantContext, workloadId: string, target: MonitorTargetUpdate) =>
  request<MonitorTarget>(`/workloads/${workloadId}/monitor`, { method: 'PUT', body: JSON.stringify(target) }, context)

export const monitorRuntimeLab = (context: TenantContext) =>
  post<ServiceHealthEntry[]>(context, '/monitoring/runtime-lab')

type DemoMinute = { at: string; request_count: number; error_count: number; latency_samples_ms: number[]; probe_count: number; probe_failures: number; probe_latency_ms: number; cpu_percent: number; memory_mb: number }

const jitter = (base: number, spread: number) => base + (Math.random() - 0.5) * 2 * spread

function demoMinute(at: Date, degraded: boolean): DemoMinute {
  const requests = Math.round(degraded ? jitter(320, 30) : jitter(210, 30))
  return {
    at: at.toISOString(),
    request_count: requests,
    error_count: degraded ? Math.round(requests * 0.09) : Math.random() < 0.3 ? 1 : 0,
    latency_samples_ms: Array.from({ length: 40 }, () => Math.max(5, degraded ? jitter(1500, 700) : jitter(85, 45))),
    probe_count: 2,
    probe_failures: degraded ? 1 : 0,
    probe_latency_ms: Math.max(2, degraded ? jitter(650, 200) : jitter(14, 6)),
    cpu_percent: Math.max(1, degraded ? jitter(78, 8) : jitter(16, 5)),
    memory_mb: degraded ? jitter(248, 10) : jitter(162, 6),
  }
}

/**
 * Demo releases have no running process, so the demo pushes labelled load-generator telemetry:
 * twenty healthy minutes before the deploy, then the current minute, degraded when the demo
 * shows a failing release. Real services are collected by the built-in collector instead.
 */
export const pushDemoTelemetry = (context: TenantContext, workloadId: string, degraded: boolean) => {
  const now = Date.now()
  const history = Array.from({ length: 20 }, (_, index) => demoMinute(new Date(now - (20 - index) * 60_000), false))
  return post(context, `/workloads/${workloadId}/metrics`, { source: 'demo-load-generator', points: [...history, demoMinute(new Date(now), degraded)] })
}

export const listOrganizations = (context: TenantContext) =>
  request<Organization[]>('/organizations', {}, context)

export const createOrganization = (context: TenantContext, organization: NewOrganization) =>
  request<Organization>(
    '/organizations',
    {
      method: 'POST',
      body: JSON.stringify({
        name: organization.name,
        slug: organization.slug,
        admin_name: organization.adminName,
        admin_email: organization.adminEmail,
        admin_password: organization.adminPassword,
      }),
    },
    context,
  )

export const changePassword = (context: TenantContext, currentPassword: string, newPassword: string) =>
  request<void>(
    '/auth/password',
    { method: 'POST', body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }) },
    context,
  )

export type ReleaseQuery = {
  state?: 'approved' | 'warning' | 'blocked' | 'pending' | null
  team_id?: string | null
  workload_id?: string | null
  q?: string | null
  sort?: 'newest' | 'oldest' | 'status' | 'author'
  limit?: number
  offset?: number
}

export const listReleases = (context: TenantContext, query: ReleaseQuery = {}) =>
  requestPage<ReleaseListItem>(`/releases${queryString(query)}`, context)

export const getReleaseStats = (context: TenantContext, query: Pick<ReleaseQuery, 'team_id' | 'workload_id' | 'q'> = {}) =>
  request<ReleaseStats>(`/releases/stats${queryString(query)}`, {}, context)

export const getRelease = (context: TenantContext, id: string) =>
  request<ReleaseDetail>(`/releases/${id}`, {}, context)

export type AuditQuery = {
  outcome?: 'success' | 'failure' | null
  q?: string | null
  action?: string | null
  order?: 'newest' | 'oldest'
  limit?: number
  offset?: number
}

export const listAudit = (context: TenantContext, query: AuditQuery = {}) =>
  requestPage<AuditEvent>(`/audit-events${queryString(query)}`, context)

export const getAuditStats = (context: TenantContext, query: Pick<AuditQuery, 'q' | 'action'> = {}) =>
  request<AuditStats>(`/audit-events/stats${queryString(query)}`, {}, context)

export const getInbox = (context: TenantContext) => request<InboxItem[]>('/inbox', {}, context)

export const getSystemStatus = (context: TenantContext) => request<SystemStatus>('/system/status', {}, context)

export const verifyAuditChain = (context: TenantContext) => request<AuditChain>('/audit-events/verify', {}, context)

/** Downloads an authenticated file: links cannot carry the bearer token, so fetch it first. */
export async function downloadFile(context: TenantContext, path: string, fallbackName: string) {
  const response = await send(path, {}, context)
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  return name
}

export const exportAudit = (context: TenantContext, format: 'json' | 'csv', filters: Pick<AuditQuery, 'q' | 'action' | 'outcome'> = {}) =>
  downloadFile(context, `/audit-events/export${queryString({ format, ...filters })}`, `verideploy-audit.${format}`)

export const downloadEvidenceBundle = (context: TenantContext, releaseId: string) =>
  downloadFile(context, `/releases/${releaseId}/evidence-bundle`, `evidence-bundle-${releaseId}.json`)

export const setLegalHold = (context: TenantContext, releaseId: string, hold: boolean, reason: string | null) =>
  request<ReleaseDetail>(`/releases/${releaseId}/legal-hold`, { method: 'PUT', body: JSON.stringify({ hold, reason }) }, context)

export const getRetentionPreview = (context: TenantContext) => request<RetentionPreview>('/retention-preview', {}, context)

export const applyRetention = (context: TenantContext) =>
  post<{ evidence_pruned: number; evidence_held: number; evidence_cutoff: string }>(context, '/retention/apply')

export const getComplianceReport = (context: TenantContext, framework: ComplianceFramework, teamId: string | null) =>
  request<ComplianceReport>(`/compliance/report${queryString({ framework, team_id: teamId })}`, {}, context)

export const approveRollout = (context: TenantContext, rolloutId: string, reason: string) =>
  post<ProgressiveRollout>(context, `/rollouts/${rolloutId}/approve`, { reason })

export type RolloutAction = 'pause' | 'resume' | 'abort' | 'rollback'

export const actOnRollout = (context: TenantContext, rolloutId: string, action: RolloutAction, reason: string) =>
  post<ProgressiveRollout>(context, `/rollouts/${rolloutId}/actions`, { action, reason })

export type DeploymentPlan = { environment: string; strategy: 'rolling' | 'canary' | 'blue_green'; replicas: number }

/** Writes the digest-pinned desired state; Argo CD applies it and reports sync and health back. */
export const deployRelease = (context: TenantContext, releaseId: string, plan: DeploymentPlan) =>
  post<Deployment>(context, `/releases/${releaseId}/deployments`, plan)

export type RolloutPlan = {
  stable_digest: string
  auto_promote: boolean
  requires_manual_approval: boolean
  thresholds: { max_error_rate_percent: number; max_p95_latency_ms: number; min_availability_percent: number; min_sample_count: number }
}

export const startRollout = (context: TenantContext, deploymentId: string, plan: RolloutPlan) =>
  post<ProgressiveRollout>(context, `/deployments/${deploymentId}/rollouts`, plan)

export type NewService = {
  project: { slug: string; name: string; repository_url: string; team_id: string | null }
  workload: { name: string; workload_type: Workload['workload_type']; profile: Record<string, unknown> }
  monitoring: MonitorTargetUpdate | null
}

export const createProject = (context: TenantContext, project: NewService['project']) =>
  post<{ id: string; slug: string; name: string; team_id: string | null }>(context, '/projects', project)

export const createWorkload = (context: TenantContext, projectId: string, workload: NewService['workload']) =>
  post<Workload>(context, '/workloads', { project_id: projectId, ...workload })

async function publicRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  if (init.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(path, { ...init, headers })
  if (!response.ok) throw new ApiError(`Runtime check failed with status ${response.status}.`, response.status)
  return response.json() as Promise<T>
}

export async function getRuntimeWorkloadStatus(): Promise<RuntimeWorkloadStatus> {
  const [controlPlane, agent] = await Promise.allSettled([
    publicRequest<{ status: string }>('/health/ready'),
    publicRequest<AgentHealth>('/agent/health/ready'),
  ])
  const agentHealth = agent.status === 'fulfilled' ? agent.value : null
  return {
    controlPlane:
      controlPlane.status === 'fulfilled' && controlPlane.value.status === 'ready'
        ? 'ready'
        : 'offline',
    agent: agentHealth?.status === 'ready' ? 'ready' : 'offline',
    mcpServer: agentHealth?.mcp.status === 'ready' ? 'ready' : 'offline',
    agentEngine: agentHealth?.engine ?? null,
    mcpProtocol: agentHealth?.mcp.protocol ?? null,
    mcpTools: agentHealth?.mcp.tools ?? [],
  }
}

export const getMcpToken = (context: TenantContext) => post<McpToken>(context, '/auth/mcp-token')

/**
 * Ask the agent about live data. The portal sends a short-lived MCP-audience token, never the
 * session token: the MCP server exchanges it for its own read-only token (ADR 0030).
 */
export async function askAgentLive(context: TenantContext, subject: { release_id: string } | { needs_attention: true }, question: string) {
  const token = await getMcpToken(context)
  const response = await fetch('/agent/api/v1/agent/runs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', Authorization: `Bearer ${token.access_token}` },
    body: JSON.stringify({ question, ...subject }),
  })
  if (!response.ok) {
    const problem = (await response.json().catch(() => ({}))) as { detail?: string }
    throw new ApiError(typeof problem.detail === 'string' ? problem.detail : `The agent answered with status ${response.status}.`, response.status)
  }
  return { result: (await response.json()) as AgentRunResult, token }
}

export const runRuntimeAgentDemo = async (context?: TenantContext) => {
  // An MCP server that requires sign-in (VERIDEPLOY_MCP_AUTH=required) needs a token even for
  // the snapshot tools, so a signed-in portal always sends one.
  const token = context ? (await getMcpToken(context)).access_token : null
  return publicRequest<AgentRunResult>('/agent/api/v1/agent/runs', {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    body: JSON.stringify({
      question: 'Should this approved and healthy release be accepted?',
      snapshot: {
        workload_type: 'application',
        decision_outcome: 'approved',
        failed_rules: [],
        deployment_health: 'healthy',
        rollout_state: 'promoted',
      },
    }),
  })
}

export const createDeployment = (context: TenantContext, releaseId: string) =>
  post<Deployment>(context, `/releases/${releaseId}/deployments`, {
    environment: 'staging',
    strategy: 'canary',
    replicas: 2,
  })

export const syncDeployment = (context: TenantContext, deploymentId: string) =>
  post<Deployment>(context, `/deployments/${deploymentId}/sync`)

export const verifyDeployment = (context: TenantContext, deployment: Deployment) =>
  post<Deployment>(context, `/deployments/${deployment.id}/verify`, {
    observed_digest: deployment.desired_digest,
    checks: [
      { check_name: 'rollout_complete', status: 'pass', observed_value: '2/2', expected_value: '2/2' },
      { check_name: 'readiness', status: 'pass', observed_value: 'ready', expected_value: 'ready' },
      { check_name: 'image_digest', status: 'pass', observed_value: deployment.desired_digest, expected_value: deployment.desired_digest },
      { check_name: 'telemetry', status: 'pass', observed_value: 'scrape_ok', expected_value: 'scrape_ok' },
    ],
  })

export const createProgressiveRollout = (context: TenantContext, deploymentId: string) =>
  post<ProgressiveRollout>(context, `/deployments/${deploymentId}/rollouts`, {
    stable_digest: `sha256:${'0'.repeat(64)}`,
    auto_promote: true,
    thresholds: {
      max_error_rate_percent: 1,
      max_p95_latency_ms: 500,
      min_availability_percent: 99,
      min_sample_count: 100,
    },
  })

export const analyzeProgressiveRollout = (
  context: TenantContext,
  rolloutId: string,
  unhealthy = false,
) =>
  post<ProgressiveRollout>(context, `/rollouts/${rolloutId}/analyses`, {
    source: 'prometheus-demo',
    error_rate_percent: unhealthy ? 8 : 0.2,
    p95_latency_ms: unhealthy ? 1200 : 180,
    availability_percent: unhealthy ? 93 : 99.95,
    sample_count: unhealthy ? 40 : 500,
  })

const post = <T>(context: TenantContext, path: string, body?: unknown, headers?: HeadersInit) =>
  request<T>(
    path,
    { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body), headers },
    context,
  )

async function pollJob(context: TenantContext, jobId: string): Promise<BackgroundJob> {
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const job = await request<BackgroundJob>(`/jobs/${jobId}`, {}, context)
    if (job.status === 'succeeded' || job.status === 'failed') return job
    await new Promise((resolve) => window.setTimeout(resolve, 250))
  }
  throw new ApiError('Evaluation did not finish within five seconds.', 504)
}

export async function runScenario(
  context: TenantContext,
  scenario: 'safe' | 'blocked' | 'unhealthy' | 'agent' | 'mcp',
): Promise<ReleaseDetail> {
  const suffix = `${scenario}-${Date.now().toString(36)}`
  // Demo projects belong to one of the caller's own teams, so they respect enforced ownership.
  const teams = await listTeams(context).catch(() => [] as Team[])
  const ownTeam = teams.find((team) => team.my_team_role !== null)
  const project = await post<{ id: string }>(context, '/projects', {
    slug: suffix,
    team_id: ownTeam?.id ?? null,
    name: scenario === 'agent'
      ? 'Incident Response Agent'
      : scenario === 'mcp'
        ? 'Runbook MCP Server'
        : scenario === 'safe'
      ? 'Payments Safe Path'
      : scenario === 'unhealthy'
        ? 'Payments Runtime Failure'
        : 'Payments Blocked Path',
    repository_url: 'https://github.com/verideploy/demo-service',
  })
  const workloadType = scenario === 'agent' ? 'ai_agent' : scenario === 'mcp' ? 'mcp_server' : 'application'
  const workloadProfile = scenario === 'agent'
    ? {
      model_provider: 'OpenAI-compatible', model_id: 'reasoning-model',
      capabilities: ['incident-summary', 'runbook-search'],
      tools: [{ name: 'restart_workload', purpose: 'Restart an unhealthy Kubernetes workload', access: 'execute', requires_human_approval: true, scopes: ['deployments:restart'] }],
      network_egress: ['api.openai.example'], secret_refs: ['secret://agent/model-api-key'],
      data_classification: 'internal', memory: 'session', memory_retention_days: 1,
      telemetry_enabled: true,
    }
    : scenario === 'mcp'
      ? {
        protocol_version: '2026-07-28', transport: 'streamable_http',
        endpoint: 'https://mcp.verideploy.test/mcp',
        tools: [{ name: 'search_runbooks', purpose: 'Search approved operational runbooks', access: 'read', scopes: ['runbooks:read'] }],
        resource_scopes: ['runbooks:read'], secret_refs: ['secret://mcp/oauth-client'],
        auth_method: 'oauth2', audience_validation: true, issuer_validation: true,
        token_passthrough: false, user_consent_required: true, task_context_binding: true,
        telemetry_enabled: true,
      }
      : { environment: 'staging' }
  const workload = await post<{ id: string }>(context, '/workloads', {
    project_id: project.id,
    name: scenario === 'agent'
      ? 'Incident Response Agent'
      : scenario === 'mcp'
        ? 'Runbook Search MCP'
        : scenario === 'safe'
      ? 'Checkout API'
      : scenario === 'unhealthy'
        ? 'Checkout API Unhealthy Canary'
        : 'Checkout API Candidate',
    workload_type: workloadType,
    profile: workloadProfile,
  })
  const seed = crypto.randomUUID().replaceAll('-', '')
  const release = await post<Release>(
    context,
    '/releases',
    {
      workload_id: workload.id,
      commit_sha: seed.padEnd(40, 'a').slice(0, 40),
      artifact_digest: `sha256:${seed.padEnd(64, 'b').slice(0, 64)}`,
    },
    { 'Idempotency-Key': crypto.randomUUID() },
  )
  const digest = release.artifact_digest
  const securityBlocked = scenario === 'blocked'
  const critical = securityBlocked ? 2 : 0
  const high = securityBlocked ? 3 : 0
  const vulnerabilities = [
    ...Array.from({ length: critical }, (_, index) => ({
      VulnerabilityID: `CVE-2026-CRITICAL-${index}`,
      PkgName: 'demo-package',
      InstalledVersion: '1.0.0',
      FixedVersion: '1.0.1',
      Severity: 'CRITICAL',
    })),
    ...Array.from({ length: high }, (_, index) => ({
      VulnerabilityID: `CVE-2026-HIGH-${index}`,
      PkgName: 'demo-package',
      InstalledVersion: '1.0.0',
      FixedVersion: '1.0.1',
      Severity: 'HIGH',
    })),
  ]
  await post(context, `/releases/${release.id}/evidence/sbom`, {
    subject_digest: digest,
    report: {
      bomFormat: 'CycloneDX',
      specVersion: '1.6',
      metadata: { tools: { components: [{ type: 'application', name: 'syft', version: '1.20.0-demo' }] } },
      components: Array.from({ length: 47 }, (_, index) => ({
        type: 'library', name: `component-${index + 1}`, version: '1.0.0',
      })),
    },
  })
  await post(context, `/releases/${release.id}/evidence/vulnerabilities`, {
    subject_digest: digest,
    tool_version: '0.69.1-demo',
    report: {
      SchemaVersion: 2,
      ArtifactName: 'ghcr.io/verideploy/demo',
      ArtifactType: 'container_image',
      Results: [{ Target: 'demo', Vulnerabilities: vulnerabilities }],
    },
  })
  await post(context, `/releases/${release.id}/evidence/secrets`, {
    subject_digest: digest,
    tool_version: '8.30.0-demo',
    report: securityBlocked
      ? [{ RuleID: 'generic-api-key', Description: 'Demo secret', File: 'settings.py', StartLine: 8 }]
      : [],
  })
  const signatureVerified = !securityBlocked
  await post(context, `/releases/${release.id}/evidence/signature`, {
    subject_digest: digest,
    tool_version: '2.6.1-demo',
    verified: signatureVerified,
    failure_reason: signatureVerified ? null : 'no_matching_signature',
    report: signatureVerified
      ? [{ critical: {
        identity: { 'docker-reference': 'ghcr.io/verideploy/demo' },
        image: { 'docker-manifest-digest': digest },
        type: 'cosign container image signature',
      }, optional: {
        Issuer: 'https://token.actions.githubusercontent.com',
        Subject: 'https://github.com/verideploy/demo/.github/workflows/build.yml@refs/heads/main',
      } }]
      : [],
  })
  await post(context, `/releases/${release.id}/evidence/provenance`, {
    subject_digest: digest,
    tool_version: '2.6.1-demo',
    verified: true,
    report: {
      _type: 'https://in-toto.io/Statement/v1',
      subject: [{ name: 'ghcr.io/verideploy/demo', digest: { sha256: digest.slice(7) } }],
      predicateType: 'https://slsa.dev/provenance/v1',
      predicate: {
        buildDefinition: { buildType: 'https://actions.github.io/buildtypes/workflow/v1' },
        runDetails: { builder: { id: 'https://github.com/actions/runner' } },
      },
    },
  })
  const accepted = await post<BackgroundJob>(context, `/releases/${release.id}/evaluation-jobs`)
  const completed = await pollJob(context, accepted.id)
  if (completed.status === 'failed') throw new ApiError('Evaluation worker failed.', 503)
  if (!securityBlocked) {
    const deployment = await createDeployment(context, release.id)
    await syncDeployment(context, deployment.id)
    await verifyDeployment(context, deployment)
    const rollout = await createProgressiveRollout(context, deployment.id)
    await analyzeProgressiveRollout(context, rollout.id, scenario === 'unhealthy')
    await pushDemoTelemetry(context, workload.id, scenario === 'unhealthy')
  }
  return getRelease(context, release.id)
}
