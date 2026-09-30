from enum import StrEnum


class WorkloadType(StrEnum):
    APPLICATION = "application"
    AI_AGENT = "ai_agent"
    MCP_SERVER = "mcp_server"


class ReleaseState(StrEnum):
    DRAFT = "draft"
    EVIDENCE_PENDING = "evidence_pending"
    EVALUATING = "evaluating"
    APPROVED = "approved"
    WARNING = "warning"
    BLOCKED = "blocked"


class EvidenceKind(StrEnum):
    SBOM = "sbom"
    VULNERABILITY_SCAN = "vulnerability_scan"
    SECRET_SCAN = "secret_scan"
    SIGNATURE = "signature"
    PROVENANCE = "provenance"


class EvidenceStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    UNAVAILABLE = "unavailable"


class DecisionOutcome(StrEnum):
    APPROVED = "approved"
    WARNING = "warning"
    BLOCKED = "blocked"


class RuleOutcome(StrEnum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


class Role(StrEnum):
    PLATFORM_ADMIN = "platform_admin"
    TENANT_ADMIN = "tenant_admin"
    DEVELOPER = "developer"
    APPROVER = "approver"
    VIEWER = "viewer"
    CI_IDENTITY = "ci_identity"


class TeamRole(StrEnum):
    MAINTAINER = "maintainer"
    MEMBER = "member"


class TenantStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class DeploymentState(StrEnum):
    PENDING = "pending"
    SYNCING = "syncing"
    VERIFYING = "verifying"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class DeploymentSyncStatus(StrEnum):
    PENDING = "pending"
    SYNCED = "synced"
    OUT_OF_SYNC = "out_of_sync"
    ERROR = "error"


class DeploymentHealthStatus(StrEnum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"


class ProgressiveRolloutState(StrEnum):
    PROGRESSING = "progressing"
    PAUSED = "paused"
    AWAITING_APPROVAL = "awaiting_approval"
    PROMOTED = "promoted"
    ABORTED = "aborted"
    ROLLED_BACK = "rolled_back"
