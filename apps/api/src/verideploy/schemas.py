from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from verideploy.domain.enums import (
    EvidenceKind,
    EvidenceStatus,
    Role,
    TeamRole,
    TenantStatus,
    WorkloadType,
)
from verideploy.domain.workload_profiles import validate_workload_profile


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TenantCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    name: str = Field(min_length=2, max_length=120)


class TenantRead(ORMModel):
    id: str
    slug: str
    name: str
    status: TenantStatus
    created_at: datetime


TENANT_SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]{1,62}$"
# Deliberately loose: the address is an account identifier here, not a delivery target.
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def normalize_email(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


Password = Annotated[str, Field(min_length=12, max_length=128)]
Email = Annotated[
    str, BeforeValidator(normalize_email), Field(max_length=120, pattern=EMAIL_PATTERN)
]
# Members can be given any tenant role except the cross-tenant platform role; CI
# identities authenticate with signed tokens, not passwords.
MemberRole = Literal[Role.TENANT_ADMIN, Role.DEVELOPER, Role.APPROVER, Role.VIEWER]


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(pattern=TENANT_SLUG_PATTERN)
    admin_name: str = Field(min_length=1, max_length=120)
    admin_email: Email
    admin_password: Password


class OrganizationRead(ORMModel):
    id: str
    slug: str
    name: str
    status: TenantStatus
    created_at: datetime


class OrganizationUpdate(BaseModel):
    status: TenantStatus


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class LoginRequest(BaseModel):
    tenant_slug: str = Field(min_length=1, max_length=63)
    email: Annotated[str, BeforeValidator(normalize_email), Field(min_length=3, max_length=120)]
    # No length rule here: a login must fail as "invalid credentials", not reveal policy.
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_at: int
    tenant_id: str
    tenant_name: str
    tenant_slug: str
    actor_id: str
    display_name: str
    role: Role
    # The organization requires two-step sign-in and this member has not set it up (ADR 0033).
    mfa_enrollment_required: bool = False
    # Present after the second step, so the portal can warn when few recovery codes are left.
    recovery_codes_remaining: int | None = None


class MfaChallengeRead(BaseModel):
    """A correct password for a member who uses two-step sign-in; send a code next."""

    mfa_required: Literal[True] = True
    mfa_token: str
    expires_at: int


class MfaVerifyRequest(BaseModel):
    mfa_token: str = Field(min_length=10, max_length=4000)
    # A 6-digit code from the app, or a recovery code such as "abcde-fghjk".
    code: str = Field(min_length=6, max_length=20)


class MfaStatusRead(BaseModel):
    enabled: bool
    enabled_at: datetime | None
    recovery_codes_remaining: int
    required_by_organization: bool


class MfaSetupRead(BaseModel):
    secret: str
    otpauth_uri: str
    issuer: str
    account: str


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class MfaEnableRead(BaseModel):
    # Shown once; only their digests are stored.
    recovery_codes: list[str]
    session: LoginResponse


class MfaDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=6, max_length=20)


class UserCreate(BaseModel):
    email: Email
    display_name: str = Field(min_length=1, max_length=120)
    password: Password
    role: MemberRole = Role.DEVELOPER


class UserRead(ORMModel):
    id: str
    tenant_id: str
    email: str
    display_name: str
    role: Role
    is_active: bool
    mfa_enabled: bool = False
    created_by: str | None
    created_at: datetime
    last_login_at: datetime | None


class DirectoryUserRead(ORMModel):
    """The member fields every signed-in user may see, for picking team members."""

    id: str
    email: str
    display_name: str
    role: Role
    is_active: bool


class UserUpdate(BaseModel):
    role: MemberRole | None = None
    is_active: bool | None = None


class IdentityRead(BaseModel):
    tenant_id: str
    actor_id: str
    role: str


class TenantControlsUpdate(BaseModel):
    max_projects: int | None = Field(default=None, ge=1, le=100)
    max_workloads_per_project: int | None = Field(default=None, ge=1, le=100)
    max_releases_per_workload: int | None = Field(default=None, ge=1, le=10_000)
    evidence_retention_days: int | None = Field(default=None, ge=7, le=3650)
    audit_retention_days: int | None = Field(default=None, ge=30, le=3650)
    require_team_ownership: bool | None = None
    require_mfa: bool | None = None


class TenantControlsRead(ORMModel):
    tenant_id: str
    max_projects: int
    max_workloads_per_project: int
    max_releases_per_workload: int
    evidence_retention_days: int
    audit_retention_days: int
    require_team_ownership: bool
    require_mfa: bool
    updated_by: str | None
    updated_at: datetime


class RetentionPreviewRead(BaseModel):
    evidence_candidates: int
    # Old evidence kept because its release is on legal hold, and evidence already pruned.
    evidence_held: int = 0
    evidence_pruned: int = 0
    audit_candidates: int
    evidence_cutoff: datetime
    audit_cutoff: datetime


class ProjectCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    name: str = Field(min_length=2, max_length=120)
    repository_url: str = Field(min_length=8, max_length=500)
    # Omitted or null creates a project shared by the organization (ADR 0025).
    team_id: str | None = None


class ProjectRead(ORMModel):
    id: str
    tenant_id: str
    team_id: str | None
    slug: str
    name: str
    repository_url: str
    created_at: datetime


class ProjectOwnerUpdate(BaseModel):
    # Required so that an explicit null (unassign) is distinguishable from a missing field.
    team_id: str | None


class TeamCreate(BaseModel):
    slug: str = Field(pattern=TENANT_SLUG_PATTERN)
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)


class TeamRead(ORMModel):
    id: str
    tenant_id: str
    slug: str
    name: str
    description: str | None
    created_by: str
    created_at: datetime
    member_count: int = 0
    project_count: int = 0
    # The caller's own role in this team, or null when the caller is not a member.
    my_team_role: TeamRole | None = None


class TeamMemberCreate(BaseModel):
    user_id: str
    team_role: TeamRole = TeamRole.MEMBER


class TeamMemberUpdate(BaseModel):
    team_role: TeamRole


class TeamMemberRead(BaseModel):
    user_id: str
    email: str
    display_name: str
    role: Role
    is_active: bool
    team_role: TeamRole
    added_by: str
    added_at: datetime


class LatestReleaseRead(ORMModel):
    id: str
    state: str
    artifact_digest: str
    created_at: datetime


class CatalogWorkloadRead(BaseModel):
    id: str
    name: str
    workload_type: str
    release_count: int
    latest_release: LatestReleaseRead | None


class CatalogProjectRead(ProjectRead):
    team_name: str | None
    workloads: list[CatalogWorkloadRead]


class TeamDetail(TeamRead):
    members: list[TeamMemberRead]
    projects: list[CatalogProjectRead]


class WorkloadCreate(BaseModel):
    project_id: str
    name: str = Field(min_length=2, max_length=120)
    workload_type: WorkloadType
    profile: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def normalize_profile(self):
        self.profile = validate_workload_profile(self.workload_type, self.profile)
        return self


class WorkloadRead(ORMModel):
    id: str
    tenant_id: str
    project_id: str
    name: str
    workload_type: str
    profile: dict[str, Any]
    created_at: datetime


class ReleaseCreate(BaseModel):
    workload_id: str
    commit_sha: str = Field(pattern=r"^[0-9a-f]{7,64}$")
    artifact_digest: str

    @field_validator("artifact_digest")
    @classmethod
    def digest_must_be_immutable(cls, value: str) -> str:
        if not value.startswith("sha256:") or len(value) != 71:
            raise ValueError("artifact_digest must be a sha256 digest")
        return value


class EvidenceCreate(BaseModel):
    kind: EvidenceKind
    status: EvidenceStatus
    source: str = Field(min_length=2, max_length=120)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    payload: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_payload_for_kind(self):
        required_fields: dict[EvidenceKind, dict[str, type]] = {
            EvidenceKind.SBOM: {"components": int},
            EvidenceKind.VULNERABILITY_SCAN: {"critical": int, "high": int},
            EvidenceKind.SECRET_SCAN: {"findings": int},
            EvidenceKind.SIGNATURE: {"verified": bool},
            EvidenceKind.PROVENANCE: {"verified": bool, "builder_id": str},
        }
        for field_name, expected_type in required_fields[self.kind].items():
            value = self.payload.get(field_name)
            if type(value) is not expected_type:
                raise ValueError(
                    f"{self.kind.value} payload requires {field_name} as {expected_type.__name__}"
                )
            if expected_type is int and value < 0:
                raise ValueError(f"{field_name} cannot be negative")
        return self


class SBOMReportCreate(BaseModel):
    subject_digest: str
    report_format: Literal["cyclonedx-json"] = "cyclonedx-json"
    report: dict[str, Any]

    @field_validator("subject_digest")
    @classmethod
    def subject_must_be_immutable(cls, value: str) -> str:
        if not value.startswith("sha256:") or len(value) != 71:
            raise ValueError("subject_digest must be a sha256 digest")
        return value


class ScannerReportCreate(BaseModel):
    subject_digest: str
    tool_version: str = Field(min_length=1, max_length=80)
    report: Any

    @field_validator("subject_digest")
    @classmethod
    def subject_must_be_immutable(cls, value: str) -> str:
        if not value.startswith("sha256:") or len(value) != 71:
            raise ValueError("subject_digest must be a sha256 digest")
        return value


class VulnerabilityReportCreate(ScannerReportCreate):
    report_format: Literal["trivy-json"] = "trivy-json"
    report: dict[str, Any]


class SecretReportCreate(ScannerReportCreate):
    report_format: Literal["gitleaks-json"] = "gitleaks-json"
    report: list[dict[str, Any]]


class SignatureReportCreate(ScannerReportCreate):
    report_format: Literal["cosign-verify-json"] = "cosign-verify-json"
    verified: bool
    report: list[dict[str, Any]] = Field(default_factory=list)
    failure_reason: (
        Literal["no_matching_signature", "identity_mismatch", "verification_error"] | None
    ) = None

    @model_validator(mode="after")
    def verification_result_is_complete(self):
        if self.verified and not self.report:
            raise ValueError("a successful Cosign verification requires a report")
        if not self.verified and self.failure_reason is None:
            raise ValueError("a failed Cosign verification requires failure_reason")
        return self


class ProvenanceReportCreate(ScannerReportCreate):
    report_format: Literal["slsa-provenance-v1"] = "slsa-provenance-v1"
    verified: bool
    report: dict[str, Any]
    failure_reason: (
        Literal["missing_provenance", "subject_mismatch", "verification_error"] | None
    ) = None

    @model_validator(mode="after")
    def verification_result_is_complete(self):
        if not self.verified and self.failure_reason is None:
            raise ValueError("a failed provenance verification requires failure_reason")
        return self


class EvidenceRead(ORMModel):
    id: str
    release_id: str
    kind: str
    status: str
    source: str
    content_hash: str
    subject_digest: str | None
    report_format: str | None
    schema_version: str | None
    tool_version: str | None
    integrity_verified: bool
    payload: dict[str, Any]
    observed_at: datetime


class RuleResultRead(ORMModel):
    rule_id: str
    outcome: str
    severity: str
    message: str
    remediation: str | None


class DecisionRead(ORMModel):
    id: str
    release_id: str
    policy_version: str
    evidence_revision: int
    outcome: str
    summary: str
    decided_at: datetime
    rule_results: list[RuleResultRead] = Field(default_factory=list)


class ReleaseRead(ORMModel):
    id: str
    tenant_id: str
    workload_id: str
    commit_sha: str
    artifact_digest: str
    state: str
    evidence_revision: int
    created_by: str
    created_at: datetime


class ReleaseDetail(ReleaseRead):
    # Kept off ReleaseRead so that placing a hold never changes an evidence bundle's hash.
    legal_hold: bool = False
    legal_hold_reason: str | None = None
    legal_hold_by: str | None = None
    legal_hold_at: datetime | None = None
    workload: WorkloadRead
    evidence: list[EvidenceRead]
    decisions: list[DecisionRead]
    deployments: list["DeploymentRead"] = Field(default_factory=list)
    rollouts: list["ProgressiveRolloutRead"] = Field(default_factory=list)


class EvidenceBundleRead(BaseModel):
    bundle_version: Literal["1"] = "1"
    release: ReleaseRead
    evidence: list[EvidenceRead]
    decision: DecisionRead
    bundle_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class DeploymentCreate(BaseModel):
    environment: str = Field(pattern=r"^[a-z][a-z0-9-]{1,39}$")
    namespace: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9-]{1,62}$")
    strategy: Literal["rolling", "canary", "blue_green"] = "rolling"
    replicas: int = Field(default=1, ge=1, le=5)


class DeploymentCheckCreate(BaseModel):
    check_name: Literal["rollout_complete", "readiness", "image_digest", "telemetry"]
    status: Literal["pass", "fail"]
    observed_value: str = Field(min_length=1, max_length=500)
    expected_value: str = Field(min_length=1, max_length=500)


class DeploymentVerificationCreate(BaseModel):
    observed_digest: str
    checks: list[DeploymentCheckCreate] = Field(min_length=1, max_length=10)

    @field_validator("observed_digest")
    @classmethod
    def observed_digest_must_be_immutable(cls, value: str) -> str:
        if not value.startswith("sha256:") or len(value) != 71:
            raise ValueError("observed_digest must be a sha256 digest")
        return value


class DeploymentVerificationRead(ORMModel):
    id: str
    deployment_id: str
    check_name: str
    status: str
    observed_value: str
    expected_value: str
    checked_at: datetime


class DeploymentRead(ORMModel):
    id: str
    tenant_id: str
    release_id: str
    environment: str
    namespace: str
    strategy: str
    state: str
    sync_status: str
    health_status: str
    gitops_revision: str
    desired_digest: str
    observed_digest: str | None
    replicas_desired: int
    replicas_ready: int
    desired_manifest: dict[str, Any]
    last_sync_at: datetime | None
    last_verified_at: datetime | None
    created_at: datetime


class DeploymentDetail(DeploymentRead):
    verifications: list[DeploymentVerificationRead]


class RolloutThresholds(BaseModel):
    max_error_rate_percent: float = Field(default=1.0, ge=0, le=100)
    max_p95_latency_ms: float = Field(default=500.0, gt=0, le=120_000)
    min_availability_percent: float = Field(default=99.0, ge=0, le=100)
    min_sample_count: int = Field(default=100, ge=1, le=1_000_000)


class ProgressiveRolloutCreate(BaseModel):
    stable_digest: str
    auto_promote: bool = True
    requires_manual_approval: bool = False
    thresholds: RolloutThresholds = Field(default_factory=RolloutThresholds)

    @field_validator("stable_digest")
    @classmethod
    def stable_digest_must_be_immutable(cls, value: str) -> str:
        if not value.startswith("sha256:") or len(value) != 71:
            raise ValueError("stable_digest must be a sha256 digest")
        return value


class RolloutAnalysisCreate(BaseModel):
    source: str = Field(min_length=2, max_length=120)
    error_rate_percent: float = Field(ge=0, le=100)
    p95_latency_ms: float = Field(ge=0, le=120_000)
    availability_percent: float = Field(ge=0, le=100)
    sample_count: int = Field(ge=0, le=1_000_000)


class RolloutActionCreate(BaseModel):
    action: Literal["pause", "resume", "abort", "rollback"]
    reason: str = Field(min_length=5, max_length=500)


class RolloutApprovalCreate(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class RolloutAnalysisRead(ORMModel):
    id: str
    rollout_id: str
    source: str
    error_rate_percent: float
    p95_latency_ms: float
    availability_percent: float
    sample_count: int
    passed: bool
    failed_checks: list[str]
    observed_at: datetime


class RolloutEventRead(ORMModel):
    id: str
    rollout_id: str
    action: str
    from_state: str | None
    to_state: str
    actor_id: str
    reason: str
    details: dict[str, Any]
    occurred_at: datetime


class ProgressiveRolloutRead(ORMModel):
    id: str
    tenant_id: str
    deployment_id: str
    strategy: str
    state: str
    current_step: str
    traffic_weight: int
    stable_digest: str
    candidate_digest: str
    auto_promote: bool
    requires_approval: bool
    approved_by: str | None
    thresholds: dict[str, Any]
    last_decision: str | None
    decision_reason: str | None
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None


class ProgressiveRolloutDetail(ProgressiveRolloutRead):
    analyses: list[RolloutAnalysisRead]
    events: list[RolloutEventRead]


class AuditEventRead(ORMModel):
    id: str
    actor_id: str
    action: str
    target_type: str
    target_id: str
    outcome: str
    details: dict[str, Any]
    occurred_at: datetime
    # Null until the event is sealed into the organization's hash chain (ADR 0028).
    sequence: int | None = None
    event_hash: str | None = None


class BackgroundJobRead(ORMModel):
    id: str
    tenant_id: str
    actor_id: str
    job_type: str
    target_type: str
    target_id: str
    status: str
    result_id: str | None
    error_code: str | None
    attempts: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


ReleaseDetail.model_rebuild()


# ---------- Service monitoring (ADR 0026) ----------

MonitoringWindow = Literal["1h", "6h", "24h", "7d"]
ServiceHealth = Literal["healthy", "degraded", "down", "no_data"]


class MonitorTargetUpdate(BaseModel):
    health_url: str | None = Field(default=None, max_length=500)
    metrics_url: str | None = Field(default=None, max_length=500)
    enabled: bool = True
    slo_availability_percent: float = Field(default=99.5, ge=50, le=99.999)
    slo_p95_latency_ms: int = Field(default=500, ge=10, le=60_000)
    slo_error_rate_percent: float = Field(default=1.0, ge=0.01, le=50)


class MonitorTargetRead(ORMModel):
    workload_id: str
    health_url: str | None
    metrics_url: str | None
    enabled: bool
    slo_availability_percent: float
    slo_p95_latency_ms: int
    slo_error_rate_percent: float
    last_checked_at: datetime | None
    last_status: str
    last_error: str | None
    updated_by: str
    updated_at: datetime


class MetricSampleCreate(BaseModel):
    """One interval of telemetry pushed by a service, a pipeline or a load generator."""

    at: datetime
    request_count: int = Field(default=0, ge=0, le=10_000_000)
    error_count: int = Field(default=0, ge=0, le=10_000_000)
    # Either exact per-bucket counts, or latency samples that are scaled to request_count.
    latency_buckets: list[int] | None = None
    latency_samples_ms: list[float] | None = Field(default=None, max_length=5000)
    probe_count: int = Field(default=0, ge=0, le=10_000)
    probe_failures: int = Field(default=0, ge=0, le=10_000)
    probe_latency_ms: float | None = Field(default=None, ge=0, le=600_000)
    cpu_percent: float | None = Field(default=None, ge=0, le=6400)
    memory_mb: float | None = Field(default=None, ge=0, le=1_048_576)

    @model_validator(mode="after")
    def counts_are_consistent(self):
        if self.error_count > self.request_count:
            raise ValueError("error_count cannot exceed request_count")
        if self.probe_failures > self.probe_count:
            raise ValueError("probe_failures cannot exceed probe_count")
        if self.latency_buckets is not None and self.latency_samples_ms is not None:
            raise ValueError("send latency_buckets or latency_samples_ms, not both")
        if self.latency_buckets is not None:
            from verideploy.observability.http_metrics import BUCKET_COUNT

            if len(self.latency_buckets) != BUCKET_COUNT or min(self.latency_buckets) < 0:
                raise ValueError(f"latency_buckets needs {BUCKET_COUNT} non-negative counts")
            if sum(self.latency_buckets) > self.request_count:
                raise ValueError("latency_buckets cannot count more requests than request_count")
        if self.latency_samples_ms is not None and min(self.latency_samples_ms, default=0) < 0:
            raise ValueError("latency samples must be non-negative")
        return self


class MetricBatchCreate(BaseModel):
    source: str = Field(min_length=2, max_length=80)
    points: list[MetricSampleCreate] = Field(min_length=1, max_length=240)


class MonitorAlertRead(ORMModel):
    id: str
    workload_id: str
    kind: str
    severity: str
    state: str
    summary: str
    observed_value: float
    threshold: float
    release_id: str | None
    rollback_recommended: bool
    opened_at: datetime
    acknowledged_by: str | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    workload_name: str | None = None
    team_id: str | None = None
    team_name: str | None = None


class MetricIngestRead(BaseModel):
    accepted: int
    opened_alerts: list[MonitorAlertRead]


class MonitoredWorkloadRead(BaseModel):
    id: str
    name: str
    workload_type: str
    project_id: str
    project_name: str
    team_id: str | None
    team_name: str | None


class MonitoringSummaryRead(BaseModel):
    availability_percent: float | None
    p95_latency_ms: float | None
    error_rate_percent: float | None
    requests_per_minute: float
    probe_latency_ms: float | None
    cpu_percent: float | None
    memory_mb: float | None


class SeriesPointRead(BaseModel):
    t: datetime
    requests: int
    errors: int
    error_rate_percent: float | None
    p95_latency_ms: float | None
    availability_percent: float | None
    probe_latency_ms: float | None
    cpu_percent: float | None
    memory_mb: float | None


class ReleaseMarkerRead(BaseModel):
    deployment_id: str
    release_id: str
    artifact_digest: str
    release_state: str
    strategy: str
    deployed_at: datetime


class SloStatusRead(BaseModel):
    window_days: int
    availability_percent: float | None
    availability_target: float
    error_budget_remaining_percent: float | None


class ServiceHealthRead(BaseModel):
    workload: MonitoredWorkloadRead
    status: ServiceHealth
    summary: MonitoringSummaryRead
    open_alerts: int
    current_release: ReleaseMarkerRead | None
    last_seen_at: datetime | None
    target: MonitorTargetRead | None
    # Per-minute latency over the last hour for inline trend lines; null marks no data.
    sparkline: list[float | None]


class ServiceMonitoringDetail(ServiceHealthRead):
    window: MonitoringWindow
    step_seconds: int
    series: list[SeriesPointRead]
    releases: list[ReleaseMarkerRead]
    alerts: list[MonitorAlertRead]
    slo: SloStatusRead


# ---------- Filtered lists and the inbox (roadmap phase B) ----------


class ReleaseListItem(ReleaseRead):
    """A release plus the service and team it belongs to, for list views."""

    workload_name: str
    workload_type: str
    project_id: str
    project_name: str
    team_id: str | None
    team_name: str | None


class ReleaseStatsRead(BaseModel):
    all: int
    approved: int
    warning: int
    blocked: int
    pending: int


class AuditStatsRead(BaseModel):
    all: int
    success: int
    failure: int


class InboxItemRead(BaseModel):
    kind: Literal["rollout_approval", "release_review", "rollback_recommended"]
    id: str
    # For a rollback decision, every open alert it groups; acknowledging covers them all.
    alert_ids: list[str] = []
    title: str
    detail: str
    release_id: str | None
    artifact_digest: str | None
    workload_id: str
    workload_name: str
    team_name: str | None
    requested_by: str
    waiting_since: datetime
    environment: str | None
    can_act: bool
    blocked_reason: str | None


# ---------- Audit integrity, retention and compliance (ADR 0028) ----------


class ChainProblemRead(BaseModel):
    sequence: int
    event_id: str | None
    problem: Literal["modified", "missing_before", "out_of_order", "relinked", "head_mismatch"]


class AuditChainRead(BaseModel):
    valid: bool
    sealed_events: int
    unsealed_events: int
    head_sequence: int
    head_hash: str
    checked_at: datetime
    problems: list[ChainProblemRead]


class LegalHoldUpdate(BaseModel):
    hold: bool
    reason: str | None = Field(default=None, max_length=500)


class RetentionApplyRead(BaseModel):
    evidence_pruned: int
    evidence_held: int
    evidence_cutoff: datetime


ComplianceFramework = Literal[
    "nist-ssdf", "soc2", "iso-27001", "pci-dss", "hipaa", "eu-cra", "ai-governance"
]


class ComplianceFindingRead(BaseModel):
    workload_id: str
    workload_name: str
    team_name: str | None
    release_id: str
    rule_id: str
    outcome: str
    message: str
    remediation: str | None


class ComplianceCheckRead(BaseModel):
    """A platform check: evidence from how the organization runs VeriDeploy (ADR 0032)."""

    id: str
    title: str
    status: Literal["met", "at_risk", "failing", "no_evidence"]
    detail: str


class ComplianceControlRead(BaseModel):
    id: str
    title: str
    rules: list[str]
    checks: list[ComplianceCheckRead]
    status: Literal["met", "at_risk", "failing", "no_evidence"]
    findings: list[ComplianceFindingRead]


class ComplianceReportRead(BaseModel):
    framework: ComplianceFramework
    framework_name: str
    scope: str
    note: str | None
    services_evaluated: int
    counts: dict[str, int]
    controls: list[ComplianceControlRead]
    platform_checks: list[ComplianceCheckRead]
    disclaimer: str


# ---------- Platform operations (ADR 0029) ----------


class ProcessRead(BaseModel):
    id: str
    role: str
    hostname: str
    started_at: datetime
    last_seen_at: datetime
    alive: bool
    jobs_processed: int
    last_cycle_ms: float


class SystemStatusRead(BaseModel):
    database: dict[str, Any]
    jobs: dict[str, Any]
    audit: dict[str, Any]
    monitoring: dict[str, Any]
    background_enabled: bool
    processes: list[ProcessRead]


# ---------- MCP tokens and token exchange (ADR 0030) ----------


class McpTokenRead(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_at: int
    audience: str
    scope: str


class TokenExchangeRequest(BaseModel):
    """RFC 8693 token exchange, sent as JSON rather than a form body."""

    grant_type: Literal["urn:ietf:params:oauth:grant-type:token-exchange"]
    subject_token: str = Field(min_length=10, max_length=4096)
    subject_token_type: Literal["urn:ietf:params:oauth:token-type:access_token"]
    client_id: str = Field(min_length=1, max_length=120)
    client_secret: str = Field(min_length=1, max_length=256)
    scope: str | None = Field(default=None, max_length=300)


class TokenExchangeRead(BaseModel):
    access_token: str
    issued_token_type: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    scope: str
