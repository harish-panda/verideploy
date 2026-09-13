from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.domain.enums import ReleaseState
from verideploy.domain.lifecycle import transition
from verideploy.domain.models import (
    AuditEvent,
    BackgroundJob,
    Decision,
    Evidence,
    IdempotencyRecord,
    Project,
    Release,
    RuleResult,
    Tenant,
    Workload,
)
from verideploy.domain.policy import POLICY_VERSION, evaluate
from verideploy.schemas import (
    EvidenceCreate,
    ProjectCreate,
    ProvenanceReportCreate,
    ReleaseCreate,
    SBOMReportCreate,
    SecretReportCreate,
    SignatureReportCreate,
    TenantCreate,
    VulnerabilityReportCreate,
    WorkloadCreate,
)
from verideploy.supply_chain.normalizers import (
    InvalidScannerReport,
    NormalizedEvidence,
    normalize_cosign_verification,
    normalize_gitleaks_json,
    normalize_slsa_provenance,
    normalize_syft_cyclonedx,
    normalize_trivy_json,
)


def not_found(resource: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{resource} not found")


@contextmanager
def translate_conflict(session: Session, *, code: str, message: str) -> Iterator[None]:
    """Convert expected uniqueness failures into a stable API contract."""
    try:
        yield
        session.commit()
    except IntegrityError as error:
        # SQLAlchemy sessions cannot be reused after a failed flush until rolled back.
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": code, "message": message},
        ) from error


def audit(session: Session, identity: RequestIdentity, action: str, target, details=None) -> None:
    session.add(
        AuditEvent(
            tenant_id=identity.tenant_id,
            actor_id=identity.actor_id,
            action=action,
            target_type=target.__class__.__name__.lower(),
            target_id=target.id,
            outcome="success",
            details=details or {},
        )
    )


def create_tenant(session: Session, data: TenantCreate) -> Tenant:
    tenant = Tenant(**data.model_dump())
    session.add(tenant)
    with translate_conflict(
        session,
        code="tenant_slug_conflict",
        message=f"A tenant with slug '{data.slug}' already exists.",
    ):
        session.flush()
    session.refresh(tenant)
    return tenant


def assert_tenant(session: Session, identity: RequestIdentity) -> Tenant:
    tenant = session.get(Tenant, identity.tenant_id)
    if tenant is None:
        raise not_found("Tenant")
    return tenant


def create_project(session: Session, identity: RequestIdentity, data: ProjectCreate) -> Project:
    assert_tenant(session, identity)
    project = Project(tenant_id=identity.tenant_id, **data.model_dump())
    session.add(project)
    with translate_conflict(
        session,
        code="project_slug_conflict",
        message=f"A project with slug '{data.slug}' already exists in this tenant.",
    ):
        session.flush()
        audit(session, identity, "project.created", project)
    session.refresh(project)
    return project


def create_workload(session: Session, identity: RequestIdentity, data: WorkloadCreate) -> Workload:
    project = session.scalar(
        select(Project).where(
            Project.id == data.project_id, Project.tenant_id == identity.tenant_id
        )
    )
    if project is None:
        raise not_found("Project")
    workload = Workload(
        tenant_id=identity.tenant_id,
        project_id=data.project_id,
        name=data.name,
        workload_type=data.workload_type.value,
        profile=data.profile,
    )
    session.add(workload)
    with translate_conflict(
        session,
        code="workload_name_conflict",
        message=f"A workload named '{data.name}' already exists in this project.",
    ):
        session.flush()
        audit(session, identity, "workload.created", workload)
    session.refresh(workload)
    return workload


def release_request_hash(data: ReleaseCreate) -> str:
    canonical_request = data.model_dump_json(exclude_none=False)
    return sha256(canonical_request.encode()).hexdigest()


def idempotency_conflict() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "idempotency_key_reused",
            "message": "This Idempotency-Key was already used with a different request.",
        },
    )


def replayed_release(
    session: Session,
    identity: RequestIdentity,
    idempotency_key: str,
    request_hash: str,
) -> Release | None:
    record = session.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.tenant_id == identity.tenant_id,
            IdempotencyRecord.operation == "release.create",
            IdempotencyRecord.key == idempotency_key,
        )
    )
    if record is None:
        return None
    if record.request_hash != request_hash:
        raise idempotency_conflict()
    release = session.scalar(
        select(Release).where(
            Release.id == record.resource_id,
            Release.tenant_id == identity.tenant_id,
        )
    )
    if release is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "idempotency_target_missing", "message": "Stored release is missing."},
        )
    return release


def create_release(
    session: Session,
    identity: RequestIdentity,
    data: ReleaseCreate,
    idempotency_key: str,
) -> tuple[Release, bool]:
    request_hash = release_request_hash(data)
    replay = replayed_release(session, identity, idempotency_key, request_hash)
    if replay is not None:
        return replay, True
    workload = session.scalar(
        select(Workload).where(
            Workload.id == data.workload_id, Workload.tenant_id == identity.tenant_id
        )
    )
    if workload is None:
        raise not_found("Workload")
    release = Release(
        tenant_id=identity.tenant_id,
        workload_id=data.workload_id,
        commit_sha=data.commit_sha,
        artifact_digest=data.artifact_digest,
        state=ReleaseState.EVIDENCE_PENDING.value,
        created_by=identity.actor_id,
    )
    session.add(release)
    try:
        session.flush()
        audit(session, identity, "release.created", release, {"digest": release.artifact_digest})
        session.add(
            IdempotencyRecord(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                operation="release.create",
                key=idempotency_key,
                request_hash=request_hash,
                resource_type="release",
                resource_id=release.id,
            )
        )
        session.commit()
    except IntegrityError as error:
        session.rollback()
        replay = replayed_release(session, identity, idempotency_key, request_hash)
        if replay is not None:
            return replay, True
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "release_artifact_conflict",
                "message": "A release for this workload and artifact digest already exists.",
            },
        ) from error
    session.refresh(release)
    return release, False


def get_release(session: Session, identity: RequestIdentity, release_id: str) -> Release:
    release = session.scalar(
        select(Release).where(Release.id == release_id, Release.tenant_id == identity.tenant_id)
    )
    if release is None:
        raise not_found("Release")
    return release


def list_releases(session: Session, identity: RequestIdentity) -> list[Release]:
    assert_tenant(session, identity)
    return list(
        session.scalars(
            select(Release)
            .where(Release.tenant_id == identity.tenant_id)
            .order_by(Release.created_at.desc())
        )
    )


def enqueue_evaluation(
    session: Session, identity: RequestIdentity, release_id: str
) -> BackgroundJob:
    release = get_release(session, identity, release_id)
    job = BackgroundJob(
        tenant_id=identity.tenant_id,
        actor_id=identity.actor_id,
        job_type="release.evaluate",
        target_type="release",
        target_id=release.id,
        status="queued",
    )
    session.add(job)
    session.flush()
    audit(session, identity, "evaluation.queued", job, {"release_id": release.id})
    session.commit()
    session.refresh(job)
    return job


def get_background_job(session: Session, identity: RequestIdentity, job_id: str) -> BackgroundJob:
    job = session.scalar(
        select(BackgroundJob).where(
            BackgroundJob.id == job_id,
            BackgroundJob.tenant_id == identity.tenant_id,
        )
    )
    if job is None:
        raise not_found("Background job")
    return job


def _persist_evidence(
    session: Session,
    identity: RequestIdentity,
    release: Release,
    *,
    kind: str,
    evidence_status: str,
    source: str,
    content_hash: str,
    payload: dict,
    subject_digest: str | None = None,
    report_format: str | None = None,
    schema_version: str | None = None,
    tool_version: str | None = None,
    integrity_verified: bool = False,
) -> Evidence:
    existing = session.scalar(
        select(Evidence).where(
            Evidence.release_id == release.id,
            Evidence.tenant_id == identity.tenant_id,
            Evidence.kind == kind,
        )
    )
    if existing:
        existing.status = evidence_status
        existing.source = source
        existing.content_hash = content_hash
        existing.subject_digest = subject_digest
        existing.report_format = report_format
        existing.schema_version = schema_version
        existing.tool_version = tool_version
        existing.integrity_verified = integrity_verified
        existing.payload = payload
        evidence = existing
        action = "evidence.replaced"
    else:
        evidence = Evidence(
            tenant_id=identity.tenant_id,
            release_id=release.id,
            kind=kind,
            status=evidence_status,
            source=source,
            content_hash=content_hash,
            subject_digest=subject_digest,
            report_format=report_format,
            schema_version=schema_version,
            tool_version=tool_version,
            integrity_verified=integrity_verified,
            payload=payload,
        )
        session.add(evidence)
        action = "evidence.added"
    previous_state = release.state
    release.evidence_revision += 1
    if ReleaseState(release.state) in {
        ReleaseState.APPROVED,
        ReleaseState.WARNING,
        ReleaseState.BLOCKED,
    }:
        release.state = transition(release.state, ReleaseState.EVIDENCE_PENDING)
    session.flush()
    audit(
        session,
        identity,
        action,
        evidence,
        {
            "release_id": release.id,
            "kind": kind,
            "content_hash": content_hash,
            "evidence_revision": release.evidence_revision,
            "integrity_verified": integrity_verified,
            "subject_digest": subject_digest,
        },
    )
    if release.state != previous_state:
        audit(
            session,
            identity,
            "release.decision_invalidated",
            release,
            {
                "previous_state": previous_state,
                "evidence_revision": release.evidence_revision,
            },
        )
    session.commit()
    session.refresh(evidence)
    return evidence


def add_evidence(
    session: Session, identity: RequestIdentity, release_id: str, data: EvidenceCreate
) -> Evidence:
    release = get_release(session, identity, release_id)
    return _persist_evidence(
        session,
        identity,
        release,
        kind=data.kind.value,
        evidence_status=data.status.value,
        source=data.source,
        content_hash=data.content_hash,
        payload=data.payload,
    )


def add_sbom_report(
    session: Session, identity: RequestIdentity, release_id: str, data: SBOMReportCreate
) -> Evidence:
    release = get_release(session, identity, release_id)
    if data.subject_digest != release.artifact_digest:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "evidence_subject_mismatch",
                "message": "The SBOM subject digest does not match this release artifact.",
            },
        )
    try:
        normalized = normalize_syft_cyclonedx(data.report, data.subject_digest)
    except InvalidScannerReport as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "invalid_scanner_report", "message": str(error)},
        ) from error
    return _persist_evidence(
        session,
        identity,
        release,
        kind=normalized.kind.value,
        evidence_status=normalized.status.value,
        source=normalized.source,
        content_hash=normalized.content_hash,
        payload=normalized.payload,
        subject_digest=normalized.subject_digest,
        report_format=normalized.report_format,
        schema_version=normalized.schema_version,
        tool_version=normalized.tool_version,
        integrity_verified=True,
    )


def _assert_evidence_subject(release: Release, subject_digest: str, label: str) -> None:
    if subject_digest != release.artifact_digest:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "evidence_subject_mismatch",
                "message": f"The {label} subject digest does not match this release artifact.",
            },
        )


def _normalize_or_422(factory) -> NormalizedEvidence:
    try:
        return factory()
    except InvalidScannerReport as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "invalid_scanner_report", "message": str(error)},
        ) from error


def _persist_normalized(
    session: Session,
    identity: RequestIdentity,
    release: Release,
    normalized: NormalizedEvidence,
) -> Evidence:
    return _persist_evidence(
        session,
        identity,
        release,
        kind=normalized.kind.value,
        evidence_status=normalized.status.value,
        source=normalized.source,
        content_hash=normalized.content_hash,
        payload=normalized.payload,
        subject_digest=normalized.subject_digest,
        report_format=normalized.report_format,
        schema_version=normalized.schema_version,
        tool_version=normalized.tool_version,
        integrity_verified=True,
    )


def add_vulnerability_report(
    session: Session,
    identity: RequestIdentity,
    release_id: str,
    data: VulnerabilityReportCreate,
) -> Evidence:
    release = get_release(session, identity, release_id)
    _assert_evidence_subject(release, data.subject_digest, "vulnerability report")
    normalized = _normalize_or_422(
        lambda: normalize_trivy_json(data.report, data.subject_digest, data.tool_version)
    )
    return _persist_normalized(session, identity, release, normalized)


def add_secret_report(
    session: Session,
    identity: RequestIdentity,
    release_id: str,
    data: SecretReportCreate,
) -> Evidence:
    release = get_release(session, identity, release_id)
    _assert_evidence_subject(release, data.subject_digest, "secret report")
    normalized = _normalize_or_422(
        lambda: normalize_gitleaks_json(data.report, data.subject_digest, data.tool_version)
    )
    return _persist_normalized(session, identity, release, normalized)


def add_signature_report(
    session: Session,
    identity: RequestIdentity,
    release_id: str,
    data: SignatureReportCreate,
) -> Evidence:
    release = get_release(session, identity, release_id)
    _assert_evidence_subject(release, data.subject_digest, "signature report")
    normalized = _normalize_or_422(
        lambda: normalize_cosign_verification(
            data.report,
            data.subject_digest,
            data.tool_version,
            data.verified,
            data.failure_reason,
        )
    )
    return _persist_normalized(session, identity, release, normalized)


def add_provenance_report(
    session: Session,
    identity: RequestIdentity,
    release_id: str,
    data: ProvenanceReportCreate,
) -> Evidence:
    release = get_release(session, identity, release_id)
    _assert_evidence_subject(release, data.subject_digest, "provenance report")
    normalized = _normalize_or_422(
        lambda: normalize_slsa_provenance(
            data.report,
            data.subject_digest,
            data.tool_version,
            data.verified,
            data.failure_reason,
        )
    )
    return _persist_normalized(session, identity, release, normalized)


def evaluate_release(session: Session, identity: RequestIdentity, release_id: str) -> Decision:
    release = get_release(session, identity, release_id)
    latest_decision = session.scalar(
        select(Decision)
        .where(
            Decision.release_id == release.id,
            Decision.tenant_id == identity.tenant_id,
            Decision.evidence_revision == release.evidence_revision,
        )
        .order_by(Decision.decided_at.desc())
    )
    if latest_decision is not None:
        return latest_decision

    release.state = transition(release.state, ReleaseState.EVALUATING)
    evidence = list(
        session.scalars(
            select(Evidence).where(
                Evidence.release_id == release.id, Evidence.tenant_id == identity.tenant_id
            )
        )
    )
    outcome, evaluated_rules = evaluate(evidence, release.artifact_digest)
    summary = {
        "approved": "All mandatory release-safety gates passed.",
        "warning": "Mandatory gates passed, but reviewable warnings remain.",
        "blocked": "One or more mandatory release-safety gates failed.",
    }[outcome.value]
    decision = Decision(
        tenant_id=identity.tenant_id,
        release_id=release.id,
        evidence_revision=release.evidence_revision,
        policy_version=POLICY_VERSION,
        outcome=outcome.value,
        summary=summary,
    )
    session.add(decision)
    session.flush()
    for rule in evaluated_rules:
        session.add(
            RuleResult(
                tenant_id=identity.tenant_id,
                decision_id=decision.id,
                rule_id=rule.rule_id,
                outcome=rule.outcome.value,
                severity=rule.severity,
                message=rule.message,
                remediation=rule.remediation,
            )
        )
    release.state = transition(release.state, ReleaseState(outcome.value))
    audit(
        session,
        identity,
        "release.evaluated",
        release,
        {"decision_id": decision.id, "outcome": outcome.value},
    )
    session.commit()
    session.refresh(decision)
    return decision
