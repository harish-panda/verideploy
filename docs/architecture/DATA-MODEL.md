# Data Model and Tenant Boundaries

## Ownership Hierarchy

`Tenant → TenantControls / Project → Workload → Release → Evidence/Decision/Deployment → ProgressiveRollout`

## Entities

- **tenant:** id, slug, name, status, created_at.
- **tenant_controls:** tenant_id, project/workload/release quotas, evidence/audit retention windows, updated_by and updated_at.
- **user:** id, external_subject, display_name, email, status.
- **membership:** tenant_id, user_id, role, status; unique per tenant/user.
- **project:** id, tenant_id, slug, repository, owner; unique tenant/slug.
- **environment:** id, tenant_id, name, classification, deployment_target.
- **workload:** id, tenant_id, project_id, type, name and a versioned type-specific profile. Agentic profiles declare tools, access, scopes, endpoints, secret references, memory, consent and authorization controls.
- **release:** id, tenant_id, workload_id, commit_sha, artifact_digest, state, created_by, correlation_id.
- **artifact:** id, tenant_id, release_id, type, digest, registry_ref.
- **evidence:** id, tenant_id, release_id, kind, source, schema_version, content_hash, object_ref, observed_at, expires_at, status.
- **policy/policy_version:** tenant/global owner, version, rules, status, effective dates.
- **rule_result:** release_id, decision_id, rule_id, outcome, severity, evidence_ids, message, remediation.
- **release_decision:** id, tenant_id, release_id, policy_version_id, outcome, decided_at, supersedes_id.
- **approval:** decision_id, tenant_id, actor_id, action, reason, expires_at.
- **deployment:** id, release_id, tenant_id, environment, namespace, strategy, state, sync_status, health_status, gitops_revision, desired_digest, observed_digest, replicas_desired, replicas_ready, desired_manifest, last_sync_at, last_verified_at, created_at. A tenant/release/environment unique constraint prevents duplicate delivery records.
- **deployment_verification:** id, deployment_id, tenant_id, check_name, status, observed_value, expected_value, checked_at. Runtime proof is append-only per verification request and remains queryable for incident review.
- **progressive_rollout:** id, tenant_id, deployment_id, strategy, state, current_step, traffic_weight, stable_digest, candidate_digest, thresholds, auto_promote, requires_approval, approved_by, last_decision, decision_reason and timestamps.
- **rollout_analysis:** id, tenant_id, rollout_id, source, error_rate_percent, p95_latency_ms, availability_percent, sample_count, passed, failed_checks and observed_at. Each observation is immutable runtime evidence.
- **rollout_event:** id, tenant_id, rollout_id, action, from_state, to_state, actor_id, reason, details and occurred_at. Promotion and recovery history remains reconstructable.
- **audit_event:** tenant_id, actor_type/id, action, target_type/id, correlation_id, occurred_at, outcome, metadata.

## Isolation Rules

Tenant ID is copied onto every tenant-owned row, validated against parent relationships, included in unique indexes and queries, and encoded in object-storage/GitOps paths. Service authorization is primary. PostgreSQL RLS policies additionally compare each row to transaction setting `verideploy.tenant_id` for non-owner application roles. Platform-global policies are read-only to tenants. Audit export and cache keys are tenant-bound.

## Retention

Metadata and local evidence remain through project reviews. Tenant controls define retention windows and a read-only preview reports eligible rows. Automated deletion is deliberately deferred so the semester system cannot silently remove decision proof. Secrets are redacted before storage/display.
