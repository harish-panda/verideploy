from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from verideploy.database import Base


def new_id() -> str:
    return str(uuid4())


def now() -> datetime:
    return datetime.now(UTC)


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    slug: Mapped[str] = mapped_column(String(63), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    # "active" or "suspended"; a suspended organization cannot sign in or call the API.
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class TenantControls(Base):
    __tablename__ = "tenant_controls"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), unique=True, index=True)
    max_projects: Mapped[int] = mapped_column(Integer, default=25)
    max_workloads_per_project: Mapped[int] = mapped_column(Integer, default=25)
    max_releases_per_workload: Mapped[int] = mapped_column(Integer, default=100)
    evidence_retention_days: Mapped[int] = mapped_column(Integer, default=90)
    audit_retention_days: Mapped[int] = mapped_column(Integer, default=365)
    # When set, developers can only use projects owned by one of their teams (ADR 0025).
    require_team_ownership: Mapped[bool] = mapped_column(Boolean, default=False)
    # When set, every member must use two-step sign-in (ADR 0033).
    require_mfa: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class User(Base):
    """A tenant member who signs in with an email and password (ADR 0022)."""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    # Stored lower-cased; it is also the actor ID written to the audit trail.
    email: Mapped[str] = mapped_column(String(120))
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(30))
    # Deactivated members keep their audit history and team links but cannot sign in.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Two-step sign-in (ADR 0033). Secrets are AES-GCM sealed; recovery codes are SHA-256 digests.
    mfa_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mfa_pending_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mfa_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_recovery_hashes: Mapped[list] = mapped_column(JSON, default=list)
    # The last TOTP time step accepted, so a code cannot be used twice.
    mfa_last_step: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mfa_failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    mfa_locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @property
    def mfa_enabled(self) -> bool:
        return self.mfa_enabled_at is not None


class Team(Base):
    """A group of members that owns projects inside one organization (ADR 0025)."""

    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("tenant_id", "slug"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(63))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class TeamMember(Base):
    __tablename__ = "team_members"
    __table_args__ = (UniqueConstraint("tenant_id", "team_id", "user_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # "maintainer" can manage the team's members; "member" can change the team's services.
    team_role: Mapped[str] = mapped_column(String(20))
    added_by: Mapped[str] = mapped_column(String(120))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (UniqueConstraint("tenant_id", "slug"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    # NULL means the project is shared by the organization rather than owned by one team.
    team_id: Mapped[str | None] = mapped_column(ForeignKey("teams.id"), index=True, nullable=True)
    slug: Mapped[str] = mapped_column(String(63))
    name: Mapped[str] = mapped_column(String(120))
    repository_url: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Workload(Base):
    __tablename__ = "workloads"
    __table_args__ = (UniqueConstraint("tenant_id", "project_id", "name"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    workload_type: Mapped[str] = mapped_column(String(30))
    profile: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Release(Base):
    __tablename__ = "releases"
    __table_args__ = (
        UniqueConstraint("tenant_id", "workload_id", "artifact_digest"),
        Index("ix_release_tenant_created", "tenant_id", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    workload_id: Mapped[str] = mapped_column(ForeignKey("workloads.id"), index=True)
    commit_sha: Mapped[str] = mapped_column(String(64))
    artifact_digest: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(30), default="evidence_pending")
    evidence_revision: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    # A legal hold exempts the release's evidence from retention pruning (ADR 0028).
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False)
    legal_hold_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    legal_hold_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    legal_hold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("tenant_id", "release_id", "kind"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    release_id: Mapped[str] = mapped_column(ForeignKey("releases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(120))
    content_hash: Mapped[str] = mapped_column(String(64))
    subject_digest: Mapped[str | None] = mapped_column(String(100), nullable=True)
    report_format: Mapped[str | None] = mapped_column(String(80), nullable=True)
    schema_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    tool_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    integrity_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    # Retention removed the raw report; the content hash and summary facts remain.
    pruned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Decision(Base):
    __tablename__ = "decisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    release_id: Mapped[str] = mapped_column(ForeignKey("releases.id"), index=True)
    policy_version: Mapped[str] = mapped_column(String(30), default="phase5-workload-v1")
    evidence_revision: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(20))
    summary: Mapped[str] = mapped_column(String(500))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RuleResult(Base):
    __tablename__ = "rule_results"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    decision_id: Mapped[str] = mapped_column(ForeignKey("decisions.id"), index=True)
    rule_id: Mapped[str] = mapped_column(String(80))
    outcome: Mapped[str] = mapped_column(String(20))
    severity: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(500))
    remediation: Mapped[str | None] = mapped_column(String(500), nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (UniqueConstraint("tenant_id", "sequence"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    actor_id: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str] = mapped_column(String(50))
    target_id: Mapped[str] = mapped_column(String(36))
    outcome: Mapped[str] = mapped_column(String(20))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    # Set when the event is sealed into the organization's hash chain (ADR 0028); an unsealed
    # event has all three empty.
    sequence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    previous_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)


class AuditChainHead(Base):
    """The last sealed event of one organization's audit chain."""

    __tablename__ = "audit_chain_heads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), unique=True, index=True)
    sequence: Mapped[int] = mapped_column(Integer, default=0)
    event_hash: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("tenant_id", "operation", "key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    actor_id: Mapped[str] = mapped_column(String(120))
    operation: Mapped[str] = mapped_column(String(80))
    key: Mapped[str] = mapped_column(String(128))
    request_hash: Mapped[str] = mapped_column(String(64))
    resource_type: Mapped[str] = mapped_column(String(50))
    resource_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class BackgroundJob(Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        Index("ix_background_job_tenant_created", "tenant_id", "created_at"),
        # The worker polls for the oldest queued jobs across every organization.
        Index("ix_background_job_status_created", "status", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    actor_id: Mapped[str] = mapped_column(String(120))
    job_type: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str] = mapped_column(String(50))
    target_id: Mapped[str] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    result_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Deployment(Base):
    __tablename__ = "deployments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "release_id", "environment"),
        Index("ix_deployment_tenant_created", "tenant_id", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    release_id: Mapped[str] = mapped_column(ForeignKey("releases.id"), index=True)
    environment: Mapped[str] = mapped_column(String(40))
    namespace: Mapped[str] = mapped_column(String(63))
    strategy: Mapped[str] = mapped_column(String(30), default="rolling")
    state: Mapped[str] = mapped_column(String(30), default="pending")
    sync_status: Mapped[str] = mapped_column(String(20), default="pending")
    health_status: Mapped[str] = mapped_column(String(20), default="unknown")
    gitops_revision: Mapped[str] = mapped_column(String(64))
    desired_digest: Mapped[str] = mapped_column(String(100))
    observed_digest: Mapped[str | None] = mapped_column(String(100), nullable=True)
    replicas_desired: Mapped[int] = mapped_column(Integer, default=1)
    replicas_ready: Mapped[int] = mapped_column(Integer, default=0)
    desired_manifest: Mapped[dict] = mapped_column(JSON, default=dict)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class DeploymentVerification(Base):
    __tablename__ = "deployment_verifications"
    __table_args__ = (
        Index("ix_deployment_verification_tenant_checked", "tenant_id", "checked_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    deployment_id: Mapped[str] = mapped_column(ForeignKey("deployments.id"), index=True)
    check_name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20))
    observed_value: Mapped[str] = mapped_column(String(500))
    expected_value: Mapped[str] = mapped_column(String(500))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ProgressiveRollout(Base):
    __tablename__ = "progressive_rollouts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "deployment_id"),
        Index("ix_progressive_rollout_tenant_created", "tenant_id", "created_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    deployment_id: Mapped[str] = mapped_column(ForeignKey("deployments.id"), index=True)
    strategy: Mapped[str] = mapped_column(String(30))
    state: Mapped[str] = mapped_column(String(30), default="progressing")
    current_step: Mapped[str] = mapped_column(String(40), default="initial_traffic")
    traffic_weight: Mapped[int] = mapped_column(Integer, default=0)
    stable_digest: Mapped[str] = mapped_column(String(100))
    candidate_digest: Mapped[str] = mapped_column(String(100))
    auto_promote: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    thresholds: Mapped[dict] = mapped_column(JSON, default=dict)
    last_decision: Mapped[str | None] = mapped_column(String(30), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RolloutAnalysis(Base):
    __tablename__ = "rollout_analyses"
    __table_args__ = (Index("ix_rollout_analysis_tenant_observed", "tenant_id", "observed_at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    rollout_id: Mapped[str] = mapped_column(ForeignKey("progressive_rollouts.id"), index=True)
    source: Mapped[str] = mapped_column(String(120))
    error_rate_percent: Mapped[float] = mapped_column(Float)
    p95_latency_ms: Mapped[float] = mapped_column(Float)
    availability_percent: Mapped[float] = mapped_column(Float)
    sample_count: Mapped[int] = mapped_column(Integer)
    passed: Mapped[bool] = mapped_column(Boolean)
    failed_checks: Mapped[list] = mapped_column(JSON, default=list)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class RolloutEvent(Base):
    __tablename__ = "rollout_events"
    __table_args__ = (Index("ix_rollout_event_tenant_occurred", "tenant_id", "occurred_at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    rollout_id: Mapped[str] = mapped_column(ForeignKey("progressive_rollouts.id"), index=True)
    action: Mapped[str] = mapped_column(String(50))
    from_state: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_state: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[str] = mapped_column(String(120))
    reason: Mapped[str] = mapped_column(String(500))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MonitorTarget(Base):
    """How one workload is monitored and what its service-level objectives are (ADR 0026)."""

    __tablename__ = "monitor_targets"
    __table_args__ = (UniqueConstraint("tenant_id", "workload_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    workload_id: Mapped[str] = mapped_column(ForeignKey("workloads.id"), index=True)
    # Probed and scraped by the collector; both must pass the host allowlist.
    health_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metrics_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    slo_availability_percent: Mapped[float] = mapped_column(Float, default=99.5)
    slo_p95_latency_ms: Mapped[int] = mapped_column(Integer, default=500)
    slo_error_rate_percent: Mapped[float] = mapped_column(Float, default=1.0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # "up", "down" or "unknown"; last_error is a short stable code, never response content.
    last_status: Mapped[str] = mapped_column(String(20), default="unknown")
    last_error: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # Cumulative counters from the previous scrape, used to turn totals into per-minute deltas.
    scrape_state: Mapped[dict] = mapped_column(JSON, default=dict)
    # Only the process holding an unexpired lease collects this target, so replicas never
    # double-count.
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MetricPoint(Base):
    """One minute of merged runtime telemetry for one workload."""

    __tablename__ = "metric_points"
    __table_args__ = (
        UniqueConstraint("tenant_id", "workload_id", "bucket_start"),
        Index("ix_metric_point_workload_bucket", "tenant_id", "workload_id", "bucket_start"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    workload_id: Mapped[str] = mapped_column(ForeignKey("workloads.id"), index=True)
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    # Non-cumulative counts per latency bucket, so minutes merge exactly into any window.
    latency_buckets: Mapped[list] = mapped_column(JSON, default=list)
    latency_sum_ms: Mapped[float] = mapped_column(Float, default=0.0)
    probe_count: Mapped[int] = mapped_column(Integer, default=0)
    probe_failures: Mapped[int] = mapped_column(Integer, default=0)
    probe_latency_sum_ms: Mapped[float] = mapped_column(Float, default=0.0)
    cpu_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    memory_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class MonitorAlert(Base):
    __tablename__ = "monitor_alerts"
    __table_args__ = (
        Index("ix_monitor_alert_tenant_state", "tenant_id", "state"),
        Index("ix_monitor_alert_workload", "tenant_id", "workload_id", "kind"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    workload_id: Mapped[str] = mapped_column(ForeignKey("workloads.id"), index=True)
    # "availability", "latency" or "error_rate".
    kind: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(20))
    # "open", "acknowledged" or "resolved".
    state: Mapped[str] = mapped_column(String(20), default="open")
    summary: Mapped[str] = mapped_column(String(500))
    observed_value: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    # The release running when the breach began; set when a recent deploy is the likely cause.
    release_id: Mapped[str | None] = mapped_column(ForeignKey("releases.id"), nullable=True)
    rollback_recommended: Mapped[bool] = mapped_column(Boolean, default=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    acknowledged_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProcessHeartbeat(Base):
    """A running API or worker process, refreshed every background cycle (ADR 0029).

    Platform-level operational state with no tenant data, so it is not tenant-owned.
    """

    __tablename__ = "process_heartbeats"
    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    hostname: Mapped[str] = mapped_column(String(255))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    jobs_processed: Mapped[int] = mapped_column(Integer, default=0)
    last_cycle_ms: Mapped[float] = mapped_column(Float, default=0.0)
