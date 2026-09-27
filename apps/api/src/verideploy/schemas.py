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

from verideploy.domain.enums import EvidenceKind, EvidenceStatus, Role, WorkloadType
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
    created_at: datetime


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
    created_by: str | None
    created_at: datetime
    last_login_at: datetime | None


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


class TenantControlsRead(ORMModel):
    tenant_id: str
    max_projects: int
    max_workloads_per_project: int
    max_releases_per_workload: int
    evidence_retention_days: int
    audit_retention_days: int
    updated_by: str | None
    updated_at: datetime


class RetentionPreviewRead(BaseModel):
    evidence_candidates: int
    audit_candidates: int
    evidence_cutoff: datetime
    audit_cutoff: datetime


class ProjectCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    name: str = Field(min_length=2, max_length=120)
    repository_url: str = Field(min_length=8, max_length=500)


class ProjectRead(ORMModel):
    id: str
    tenant_id: str
    slug: str
    name: str
    repository_url: str
    created_at: datetime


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
