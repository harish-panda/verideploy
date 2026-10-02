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
  legal_hold?: boolean
  legal_hold_reason?: string | null
  legal_hold_by?: string | null
  legal_hold_at?: string | null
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
  /** Null until sealed into the organization's hash chain. */
  sequence?: number | null
  event_hash?: string | null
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
  /** The organization requires two-step sign-in and this member must set it up first (ADR 0033). */
  mfaEnrollmentRequired?: boolean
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
  mfa_enrollment_required?: boolean
  recovery_codes_remaining?: number | null
}

/** A correct password for a member who uses two-step sign-in; a code comes next. */
export interface MfaChallenge {
  mfa_required: true
  mfa_token: string
  expires_at: number
}

export interface MfaStatus {
  enabled: boolean
  enabled_at: string | null
  recovery_codes_remaining: number
  required_by_organization: boolean
}

export interface MfaSetup {
  secret: string
  otpauth_uri: string
  issuer: string
  account: string
}

export interface MfaEnabled {
  recovery_codes: string[]
  session: LoginResponse
}

export type OrganizationStatus = 'active' | 'suspended'

export interface Organization {
  id: string
  slug: string
  name: string
  status: OrganizationStatus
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
  is_active: boolean
  mfa_enabled?: boolean
  created_by: string | null
  created_at: string
  last_login_at: string | null
}

/** The member fields every signed-in user may see. */
export interface DirectoryUser {
  id: string
  email: string
  display_name: string
  role: PortalRole
  is_active: boolean
}

export interface NewMember {
  email: string
  displayName: string
  password: string
  role: MemberRole
}

export interface ApiProblem {
  detail?: string | { code?: string; message?: string; error?: string; error_description?: string } | { msg?: string; loc?: (string | number)[] }[]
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
  /** Present from agent 1.1 (ADR 0030). */
  safety?: {
    injection_flags: { source: string; pattern: string; excerpt: string }[]
    denied_tools: string[]
    output_guard: 'passed' | 'rejected' | 'not_needed'
    guard_reason: string | null
  }
}

export interface McpToken {
  access_token: string
  expires_at: number
  audience: string
  scope: string
}

export type TeamRole = 'maintainer' | 'member'

export interface Team {
  id: string
  tenant_id: string
  slug: string
  name: string
  description: string | null
  created_by: string
  created_at: string
  member_count: number
  project_count: number
  /** The signed-in user's role in this team, or null when they are not a member. */
  my_team_role: TeamRole | null
}

export interface TeamMember {
  user_id: string
  email: string
  display_name: string
  role: PortalRole
  is_active: boolean
  team_role: TeamRole
  added_by: string
  added_at: string
}

export interface CatalogWorkload {
  id: string
  name: string
  workload_type: Workload['workload_type']
  release_count: number
  latest_release: { id: string; state: ReleaseState; artifact_digest: string; created_at: string } | null
}

export interface CatalogProject {
  id: string
  tenant_id: string
  team_id: string | null
  team_name: string | null
  slug: string
  name: string
  repository_url: string
  created_at: string
  workloads: CatalogWorkload[]
}

export interface TeamDetail extends Team {
  members: TeamMember[]
  projects: CatalogProject[]
}

export interface TenantControls {
  tenant_id: string
  max_projects: number
  max_workloads_per_project: number
  max_releases_per_workload: number
  evidence_retention_days: number
  audit_retention_days: number
  require_team_ownership: boolean
  require_mfa?: boolean
  updated_by: string | null
  updated_at: string
}

// ---------- Service monitoring (ADR 0026) ----------

export type ServiceHealth = 'healthy' | 'degraded' | 'down' | 'no_data'
export type MonitoringWindow = '1h' | '6h' | '24h' | '7d'

export interface MonitorTarget {
  workload_id: string
  health_url: string | null
  metrics_url: string | null
  enabled: boolean
  slo_availability_percent: number
  slo_p95_latency_ms: number
  slo_error_rate_percent: number
  last_checked_at: string | null
  last_status: 'up' | 'down' | 'unknown'
  last_error: string | null
  updated_by: string
  updated_at: string
}

export interface MonitoringSummary {
  availability_percent: number | null
  p95_latency_ms: number | null
  error_rate_percent: number | null
  requests_per_minute: number
  probe_latency_ms: number | null
  cpu_percent: number | null
  memory_mb: number | null
}

export interface ReleaseMarker {
  deployment_id: string
  release_id: string
  artifact_digest: string
  release_state: ReleaseState
  strategy: string
  deployed_at: string
}

export interface MonitorAlert {
  id: string
  workload_id: string
  kind: 'availability' | 'latency' | 'error_rate'
  severity: 'warning' | 'critical'
  state: 'open' | 'acknowledged' | 'resolved'
  summary: string
  observed_value: number
  threshold: number
  release_id: string | null
  rollback_recommended: boolean
  opened_at: string
  acknowledged_by: string | null
  acknowledged_at: string | null
  resolved_at: string | null
  workload_name: string | null
  team_id: string | null
  team_name: string | null
}

export interface ServiceHealthEntry {
  workload: {
    id: string
    name: string
    workload_type: Workload['workload_type']
    project_id: string
    project_name: string
    team_id: string | null
    team_name: string | null
  }
  status: ServiceHealth
  summary: MonitoringSummary
  open_alerts: number
  current_release: ReleaseMarker | null
  last_seen_at: string | null
  target: MonitorTarget | null
  sparkline: (number | null)[]
}

export interface SeriesPoint {
  t: string
  requests: number
  errors: number
  error_rate_percent: number | null
  p95_latency_ms: number | null
  availability_percent: number | null
  probe_latency_ms: number | null
  cpu_percent: number | null
  memory_mb: number | null
}

export interface ServiceMonitoringDetail extends ServiceHealthEntry {
  window: MonitoringWindow
  step_seconds: number
  series: SeriesPoint[]
  releases: ReleaseMarker[]
  alerts: MonitorAlert[]
  slo: {
    window_days: number
    availability_percent: number | null
    availability_target: number
    error_budget_remaining_percent: number | null
  }
}

export interface MonitorTargetUpdate {
  health_url: string | null
  metrics_url: string | null
  enabled: boolean
  slo_availability_percent: number
  slo_p95_latency_ms: number
  slo_error_rate_percent: number
}

// ---------- Filtered lists and the inbox (roadmap phase B) ----------

export interface ReleaseListItem extends Release {
  workload_name: string
  workload_type: Workload['workload_type']
  project_id: string
  project_name: string
  team_id: string | null
  team_name: string | null
}

export interface ReleaseStats {
  all: number
  approved: number
  warning: number
  blocked: number
  pending: number
}

export interface AuditStats {
  all: number
  success: number
  failure: number
}

export interface Page<T> {
  items: T[]
  total: number
}

export interface InboxItem {
  kind: 'rollout_approval' | 'release_review' | 'rollback_recommended'
  id: string
  /** Every open alert a rollback decision groups; acknowledging covers them all. */
  alert_ids?: string[]
  title: string
  detail: string
  release_id: string | null
  artifact_digest: string | null
  workload_id: string
  workload_name: string
  team_name: string | null
  requested_by: string
  waiting_since: string
  environment: string | null
  can_act: boolean
  blocked_reason: string | null
}

// ---------- Audit integrity, retention and compliance (ADR 0028) ----------

export interface AuditChain {
  valid: boolean
  sealed_events: number
  unsealed_events: number
  head_sequence: number
  head_hash: string
  checked_at: string
  problems: { sequence: number; event_id: string | null; problem: 'modified' | 'missing_before' | 'out_of_order' | 'relinked' | 'head_mismatch' }[]
}

export interface RetentionPreview {
  evidence_candidates: number
  evidence_held: number
  evidence_pruned: number
  audit_candidates: number
  evidence_cutoff: string
  audit_cutoff: string
}

export type ComplianceFramework = 'nist-ssdf' | 'soc2' | 'iso-27001' | 'pci-dss' | 'hipaa' | 'eu-cra' | 'ai-governance'
export type ControlStatus = 'met' | 'at_risk' | 'failing' | 'no_evidence'

/** Evidence from how the organization runs VeriDeploy (ADR 0032). */
export interface PlatformCheck {
  id: string
  title: string
  status: ControlStatus
  detail: string
}

export interface ComplianceControl {
  id: string
  title: string
  rules: string[]
  checks: PlatformCheck[]
  status: ControlStatus
  findings: { workload_id: string; workload_name: string; team_name: string | null; release_id: string; rule_id: string; outcome: string; message: string; remediation: string | null }[]
}

export interface ComplianceReport {
  framework: ComplianceFramework
  framework_name: string
  scope: string
  note: string | null
  services_evaluated: number
  counts: Record<ControlStatus, number>
  controls: ComplianceControl[]
  platform_checks: PlatformCheck[]
  disclaimer: string
}

// ---------- Platform operations (ADR 0029) ----------

export interface SystemStatus {
  database: { dialect: string; revision: string; head_revision: string; up_to_date: boolean }
  jobs: { dispatch: string; queued: number; running: number; succeeded: number; failed: number; oldest_queued_seconds: number | null }
  audit: { unsealed_events: number; oldest_unsealed_seconds: number | null }
  monitoring: { enabled: boolean; targets: number; last_collected_at: string | null }
  background_enabled: boolean
  processes: { id: string; role: string; hostname: string; started_at: string; last_seen_at: string; alive: boolean; jobs_processed: number; last_cycle_ms: number }[]
}
