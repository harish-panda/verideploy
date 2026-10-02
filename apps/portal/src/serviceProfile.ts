import type { MonitorTargetUpdate, Workload } from './types'

/** Form state for registering a service; turned into the API's workload profile on submit. */
export type WorkloadType = Workload['workload_type']
export type ToolDraft = { name: string; purpose: string; access: 'read' | 'write' | 'execute'; scopes: string; approval: boolean }

export type ServiceDraft = {
  name: string
  slug: string
  teamId: string
  repositoryUrl: string
  type: WorkloadType
  app: { environment: string; serviceAccount: string; publicAccess: boolean; authenticationRequired: boolean; healthCheckPath: string }
  agent: { modelProvider: string; modelId: string; capabilities: string; dataClassification: 'public' | 'internal' | 'confidential' | 'restricted'; memory: 'none' | 'session' | 'persistent'; memoryEncrypted: boolean; retentionDays: number; telemetry: boolean }
  mcp: { transport: 'streamable_http' | 'stdio'; endpoint: string; authMethod: 'oauth2' | 'none'; audienceValidation: boolean; issuerValidation: boolean; tokenPassthrough: boolean; userConsent: boolean; taskBinding: boolean; resourceScopes: string; telemetry: boolean }
  tools: ToolDraft[]
  monitor: { enabled: boolean; healthUrl: string; metricsUrl: string; availability: number; p95: number; errorRate: number }
}

export type RegisteredService = { name: string; workloadId: string; monitored: boolean; monitoringError: string | null }

export function registeredNotice(service: RegisteredService) {
  const monitoring = service.monitoringError
    ? ` Monitoring was not set up: ${service.monitoringError}`
    : service.monitored ? ' Its health now appears under Monitoring.' : ''
  return `${service.name} is registered. Its releases can now be submitted from CI.${monitoring}`
}

export const blankTool = (): ToolDraft => ({ name: '', purpose: '', access: 'read', scopes: '', approval: false })

export function emptyDraft(teamId = ''): ServiceDraft {
  return {
    name: '',
    slug: '',
    teamId,
    repositoryUrl: '',
    type: 'application',
    app: { environment: 'production', serviceAccount: '', publicAccess: false, authenticationRequired: true, healthCheckPath: '/health/ready' },
    agent: { modelProvider: '', modelId: '', capabilities: '', dataClassification: 'internal', memory: 'session', memoryEncrypted: false, retentionDays: 1, telemetry: true },
    mcp: { transport: 'streamable_http', endpoint: '', authMethod: 'oauth2', audienceValidation: true, issuerValidation: true, tokenPassthrough: false, userConsent: true, taskBinding: true, resourceScopes: '', telemetry: true },
    tools: [blankTool()],
    monitor: { enabled: false, healthUrl: '', metricsUrl: '', availability: 99.5, p95: 500, errorRate: 1 },
  }
}

export const toSlug = (value: string) =>
  value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 63)

/** A comma-separated field as a list without blanks or repeats. */
export const splitList = (value: string) => [...new Set(value.split(',').map((item) => item.trim()).filter(Boolean))]

function tools(draft: ServiceDraft) {
  return draft.tools.map((tool) => ({
    name: tool.name.trim(),
    purpose: tool.purpose.trim(),
    access: tool.access,
    scopes: splitList(tool.scopes),
    requires_human_approval: tool.approval,
  }))
}

/** The workload profile the API validates (domain/workload_profiles.py). */
export function buildProfile(draft: ServiceDraft): Record<string, unknown> {
  if (draft.type === 'application') {
    return {
      environment: draft.app.environment.trim() || 'production',
      service_account: draft.app.serviceAccount.trim() || draft.slug || 'app',
      public_access: draft.app.publicAccess,
      authentication_required: draft.app.authenticationRequired,
      health_check_path: draft.app.healthCheckPath.trim() || '/health/ready',
    }
  }
  if (draft.type === 'ai_agent') {
    return {
      model_provider: draft.agent.modelProvider.trim(),
      model_id: draft.agent.modelId.trim(),
      capabilities: splitList(draft.agent.capabilities),
      tools: tools(draft),
      data_classification: draft.agent.dataClassification,
      memory: draft.agent.memory,
      memory_encrypted: draft.agent.memoryEncrypted,
      memory_retention_days: draft.agent.retentionDays,
      telemetry_enabled: draft.agent.telemetry,
    }
  }
  const remote = draft.mcp.transport === 'streamable_http'
  return {
    transport: draft.mcp.transport,
    ...(remote ? { endpoint: draft.mcp.endpoint.trim() } : {}),
    tools: tools(draft),
    resource_scopes: splitList(draft.mcp.resourceScopes),
    auth_method: draft.mcp.authMethod,
    audience_validation: draft.mcp.audienceValidation,
    issuer_validation: draft.mcp.issuerValidation,
    token_passthrough: draft.mcp.tokenPassthrough,
    user_consent_required: draft.mcp.userConsent,
    task_context_binding: draft.mcp.taskBinding,
    telemetry_enabled: draft.mcp.telemetry,
  }
}

export function buildMonitoring(draft: ServiceDraft): MonitorTargetUpdate | null {
  if (!draft.monitor.enabled) return null
  return {
    health_url: draft.monitor.healthUrl.trim() || null,
    metrics_url: draft.monitor.metricsUrl.trim() || null,
    enabled: true,
    slo_availability_percent: draft.monitor.availability,
    slo_p95_latency_ms: draft.monitor.p95,
    slo_error_rate_percent: draft.monitor.errorRate,
  }
}

/**
 * Settings the release policy will fail, so the form can say so before anything is released.
 * This mirrors evaluate_workload_profile in domain/policy.py; the server's decision is final.
 */
export function policyWarnings(draft: ServiceDraft): string[] {
  const warnings: string[] = []
  if (draft.type === 'application') {
    if (draft.app.publicAccess && !draft.app.authenticationRequired) warnings.push('A public service without sign-in will be blocked. Require authentication or turn off public access.')
    const account = (draft.app.serviceAccount.trim() || draft.slug).toLowerCase()
    if (account === 'default' || account === 'root') warnings.push(`The "${account}" service account will be blocked. Use a dedicated one.`)
    return warnings
  }
  const unguarded = draft.tools.filter((tool) => tool.access !== 'read' && !tool.approval).map((tool) => tool.name || 'an unnamed tool')
  if (unguarded.length) warnings.push(`Write and execute tools need human approval, or releases are blocked: ${unguarded.join(', ')}.`)
  const telemetry = draft.type === 'ai_agent' ? draft.agent.telemetry : draft.mcp.telemetry
  if (!telemetry) warnings.push('Telemetry must stay on, or releases are blocked.')
  if (draft.type === 'ai_agent') {
    const { memory, memoryEncrypted, retentionDays, dataClassification } = draft.agent
    if (memory === 'persistent' && (!memoryEncrypted || retentionDays > 30 || dataClassification === 'restricted')) {
      warnings.push('Persistent memory must be encrypted, kept at most 30 days and not hold restricted data, or releases are blocked.')
    }
    return warnings
  }
  const { transport, authMethod, audienceValidation, issuerValidation, tokenPassthrough, userConsent, taskBinding } = draft.mcp
  if (transport === 'streamable_http' && !(authMethod === 'oauth2' && audienceValidation && issuerValidation)) {
    warnings.push('A remote MCP server needs OAuth with audience and issuer checks, or releases are blocked.')
  }
  if (tokenPassthrough) warnings.push('Token passthrough blocks every release: exchange tokens instead of forwarding them.')
  if (!userConsent) warnings.push('Tool calls must ask for user consent, or releases are blocked.')
  if (!taskBinding) warnings.push('Tasks must be bound to the caller, or releases are blocked.')
  return warnings
}
