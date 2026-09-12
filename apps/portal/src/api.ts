import type {
  ApiProblem,
  AuditEvent,
  BackgroundJob,
  Release,
  ReleaseDetail,
  TenantContext,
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
  if (context) {
    headers.set('X-Tenant-ID', context.id)
    headers.set('X-Actor-ID', context.actor)
    headers.set('X-Role', 'developer')
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!response.ok) {
    const problem = (await response.json().catch(() => ({}))) as ApiProblem
    const detail = problem.detail
    const message = typeof detail === 'string' ? detail : detail?.message
    throw new ApiError(message ?? `Request failed with status ${response.status}`, response.status)
  }
  return response.json() as Promise<T>
}

export async function createTenant(name: string, slug: string): Promise<TenantContext> {
  const tenant = await request<{ id: string; name: string }>('/tenants', {
    method: 'POST',
    body: JSON.stringify({ name, slug }),
  })
  return { id: tenant.id, name: tenant.name, actor: 'harish-demo' }
}

export const listReleases = (context: TenantContext) => request<Release[]>('/releases', {}, context)

export const getRelease = (context: TenantContext, id: string) =>
  request<ReleaseDetail>(`/releases/${id}`, {}, context)

export const listAudit = (context: TenantContext) =>
  request<AuditEvent[]>('/audit-events', {}, context)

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
  scenario: 'safe' | 'blocked',
): Promise<ReleaseDetail> {
  const suffix = `${scenario}-${Date.now().toString(36)}`
  const project = await post<{ id: string }>(context, '/projects', {
    slug: suffix,
    name: scenario === 'safe' ? 'Payments Safe Path' : 'Payments Blocked Path',
    repository_url: 'https://github.com/verideploy/demo-service',
  })
  const workload = await post<{ id: string }>(context, '/workloads', {
    project_id: project.id,
    name: scenario === 'safe' ? 'Checkout API' : 'Checkout API Candidate',
    workload_type: 'application',
    profile: { environment: 'staging' },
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
  const evidence = [
    ['sbom', { components: 47 }, 'pass'],
    [
      'vulnerability_scan',
      { critical: scenario === 'blocked' ? 2 : 0, high: scenario === 'blocked' ? 3 : 0 },
      scenario === 'blocked' ? 'fail' : 'pass',
    ],
    ['secret_scan', { findings: 0 }, 'pass'],
    ['signature', { verified: true }, 'pass'],
  ] as const
  for (const [kind, payload, status] of evidence) {
    await post(context, `/releases/${release.id}/evidence`, {
      kind,
      status,
      source: 'portal-demo-fixture',
      content_hash: seed.padEnd(64, 'c').slice(0, 64),
      payload,
    })
  }
  const accepted = await post<BackgroundJob>(context, `/releases/${release.id}/evaluation-jobs`)
  const completed = await pollJob(context, accepted.id)
  if (completed.status === 'failed') throw new ApiError('Evaluation worker failed.', 503)
  return getRelease(context, release.id)
}
