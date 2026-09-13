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
  evidence: Evidence[]
  decisions: Decision[]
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

export interface TenantContext {
  id: string
  name: string
  actor: string
}

export interface ApiProblem {
  detail?: string | { code?: string; message?: string }
}
