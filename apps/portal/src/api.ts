import type {
  ApiProblem,
  AgentHealth,
  AgentRunResult,
  AuditEvent,
  BackgroundJob,
  Deployment,
  LoginResponse,
  NewMember,
  NewOrganization,
  Organization,
  PortalUser,
  ProgressiveRollout,
  Release,
  ReleaseDetail,
  TenantContext,
  RuntimeWorkloadStatus,
} from './types'

const API_BASE = '/api/v1'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

async function request<T>(path: string, init: RequestInit = {}, context?: TenantContext): Promise<T> {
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
    const message = typeof detail === 'string' ? detail : detail?.message
    throw new ApiError(message ?? `Request failed with status ${response.status}`, response.status)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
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
  }
}

export async function signIn(tenantSlug: string, email: string, password: string): Promise<TenantContext> {
  const session = await request<LoginResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ tenant_slug: tenantSlug, email, password }),
  })
  return toContext(session)
}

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

export const listReleases = (context: TenantContext) => request<Release[]>('/releases', {}, context)

export const getRelease = (context: TenantContext, id: string) =>
  request<ReleaseDetail>(`/releases/${id}`, {}, context)

export const listAudit = (context: TenantContext) =>
  request<AuditEvent[]>('/audit-events', {}, context)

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

export const runRuntimeAgentDemo = () =>
  publicRequest<AgentRunResult>('/agent/api/v1/agent/runs', {
    method: 'POST',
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
  const project = await post<{ id: string }>(context, '/projects', {
    slug: suffix,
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
  }
  return getRelease(context, release.id)
}
