export type ReleaseState = 'evidence_pending' | 'evaluating' | 'approved' | 'warning' | 'blocked'

export interface Release {
  id: string
  tenant_id: string
  workload_id: string
  commit_sha: string
  artifact_digest: string
  state: ReleaseState
  evidence_revision: number
  created_by: string
  created_at: string
}

export interface Evidence {
  id: string
  release_id: string
  kind: string
  status: 'pass' | 'fail' | 'unavailable'
  source: string
  content_hash: string
  subject_digest: string | null
  report_format: string | null
  schema_version: string | null
  tool_version: string | null
  integrity_verified: boolean
  payload: Record<string, unknown>
  observed_at: string
}

export interface RuleResult {
  rule_id: string
  outcome: 'pass' | 'warn' | 'fail'
  severity: string
  message: string
  remediation: string | null
}

export interface Decision {
  id: string
  release_id: string
  policy_version: string
  evidence_revision: number
  outcome: 'approved' | 'warning' | 'blocked'
  summary: string
  decided_at: string
  rule_results: RuleResult[]
}

export interface ReleaseDetail extends Release {
  workload: Workload
  evidence: Evidence[]
  decisions: Decision[]
  deployments: Deployment[]
  rollouts: ProgressiveRollout[]
}

export interface Workload {
  id: string
  tenant_id: string
  project_id: string
  name: string
  workload_type: 'application' | 'ai_agent' | 'mcp_server'
  profile: Record<string, unknown>
  created_at: string
}

export interface DeploymentVerification {
  id: string
  deployment_id: string
  check_name: string
  status: 'pass' | 'fail'
  observed_value: string
  expected_value: string
  checked_at: string
}

export interface Deployment {
  id: string
  tenant_id: string
  release_id: string
  environment: string
  namespace: string
  strategy: string
  state: 'pending' | 'syncing' | 'verifying' | 'healthy' | 'degraded' | 'failed' | 'rolled_back'
  sync_status: 'pending' | 'synced' | 'out_of_sync' | 'error'
  health_status: 'unknown' | 'healthy' | 'degraded'
  gitops_revision: string
  desired_digest: string
  observed_digest: string | null
  replicas_desired: number
  replicas_ready: number
  desired_manifest: Record<string, unknown>
  last_sync_at: string | null
  last_verified_at: string | null
  created_at: string
  verifications?: DeploymentVerification[]
}

export interface RolloutAnalysis {
  id: string
  rollout_id: string
  source: string
  error_rate_percent: number
  p95_latency_ms: number
  availability_percent: number
  sample_count: number
  passed: boolean
  failed_checks: string[]
  observed_at: string
}

export interface RolloutEvent {
  id: string
  rollout_id: string
  action: string
  from_state: string | null
  to_state: string
  actor_id: string
  reason: string
  details: Record<string, unknown>
  occurred_at: string
}

export interface ProgressiveRollout {
  id: string
  tenant_id: string
  deployment_id: string
  strategy: 'canary' | 'blue_green'
  state: 'progressing' | 'paused' | 'awaiting_approval' | 'promoted' | 'aborted' | 'rolled_back'
  current_step: string
  traffic_weight: number
  stable_digest: string
  candidate_digest: string
  auto_promote: boolean
  requires_approval: boolean
  approved_by: string | null
  thresholds: Record<string, number>
  last_decision: string | null
  decision_reason: string | null
  created_at: string
  updated_at: string
  finished_at: string | null
  analyses?: RolloutAnalysis[]
  events?: RolloutEvent[]
}

export interface AuditEvent {
  id: string
  actor_id: string
  action: string
  target_type: string
  target_id: string
  outcome: string
  details: Record<string, unknown>
  occurred_at: string
}

export interface BackgroundJob {
  id: string
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  result_id: string | null
  error_code: string | null
}

export type PortalRole =
  | 'platform_admin'
  | 'tenant_admin'
  | 'developer'
  | 'approver'
  | 'viewer'
  | 'ci_identity'

/** Roles a tenant admin can grant; platform and CI identities never use passwords. */
export type MemberRole = Extract<PortalRole, 'tenant_admin' | 'developer' | 'approver' | 'viewer'>

export interface TenantContext {
  id: string
  name: string
  /** The signed-in user's email, which is also their audit actor ID. */
  actor: string
  /** Absent for a legacy context, which falls back to development headers. */
  slug?: string
  displayName?: string
  token?: string
  role?: PortalRole
  expiresAt?: number
}

export interface LoginResponse {
  access_token: string
  token_type: 'Bearer'
  expires_at: number
  tenant_id: string
  tenant_name: string
  tenant_slug: string
  actor_id: string
  display_name: string
  role: PortalRole
}

export interface Organization {
  id: string
  slug: string
  name: string
  created_at: string
}

export interface NewOrganization {
  name: string
  slug: string
  adminName: string
  adminEmail: string
  adminPassword: string
}

export interface PortalUser {
  id: string
  tenant_id: string
  email: string
  display_name: string
  role: PortalRole
  created_by: string | null
  created_at: string
  last_login_at: string | null
}

export interface NewMember {
  email: string
  displayName: string
  password: string
  role: MemberRole
}

export interface ApiProblem {
  detail?: string | { code?: string; message?: string }
}

export interface AgentHealth {
  status: 'ready'
  service: string
  engine: string
  mcp: {
    status: 'ready'
    protocol: string
    tools: string[]
  }
}

export interface RuntimeWorkloadStatus {
  controlPlane: 'ready' | 'offline'
  agent: 'ready' | 'offline'
  mcpServer: 'ready' | 'offline'
  agentEngine: string | null
  mcpProtocol: string | null
  mcpTools: string[]
}

export interface AgentRunResult {
  service: string
  engine: string
  mcp_protocol: string
  discovered_tools: string[]
  tool_called: string
  tool_result: {
    recommendation?: string
    reasons?: string[]
    next_action?: string
    [key: string]: unknown
  }
  answer: string
  trace: Array<{ step: number; action: string; detail: string }>
}
