from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from verideploy.domain.enums import EvidenceKind, EvidenceStatus, WorkloadType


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


class EvidenceRead(ORMModel):
    id: str
    release_id: str
    kind: str
    status: str
    source: str
    content_hash: str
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
    evidence: list[EvidenceRead]
    decisions: list[DecisionRead]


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
