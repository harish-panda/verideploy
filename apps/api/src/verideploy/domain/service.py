from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.domain.enums import ReleaseState
from verideploy.domain.lifecycle import transition
from verideploy.domain.models import (
    AuditEvent,
    Decision,
    Evidence,
    Project,
    Release,
    RuleResult,
    Tenant,
    Workload,
)
from verideploy.domain.policy import evaluate
from verideploy.schemas import (
    EvidenceCreate,
    ProjectCreate,
    ReleaseCreate,
    TenantCreate,
    WorkloadCreate,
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


def create_release(session: Session, identity: RequestIdentity, data: ReleaseCreate) -> Release:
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
    with translate_conflict(
        session,
        code="release_artifact_conflict",
        message="A release for this workload and artifact digest already exists.",
    ):
        session.flush()
        audit(session, identity, "release.created", release, {"digest": release.artifact_digest})
    session.refresh(release)
    return release


def get_release(session: Session, identity: RequestIdentity, release_id: str) -> Release:
    release = session.scalar(
        select(Release).where(Release.id == release_id, Release.tenant_id == identity.tenant_id)
    )
    if release is None:
        raise not_found("Release")
    return release


def add_evidence(
    session: Session, identity: RequestIdentity, release_id: str, data: EvidenceCreate
) -> Evidence:
    release = get_release(session, identity, release_id)
    existing = session.scalar(
        select(Evidence).where(
            Evidence.release_id == release.id,
            Evidence.tenant_id == identity.tenant_id,
            Evidence.kind == data.kind.value,
        )
    )
    if existing:
        existing.status = data.status.value
        existing.source = data.source
        existing.content_hash = data.content_hash
        existing.payload = data.payload
        evidence = existing
        action = "evidence.replaced"
    else:
        evidence = Evidence(
            tenant_id=identity.tenant_id,
            release_id=release.id,
            kind=data.kind.value,
            status=data.status.value,
            source=data.source,
            content_hash=data.content_hash,
            payload=data.payload,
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
            "kind": data.kind.value,
            "evidence_revision": release.evidence_revision,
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
    outcome, evaluated_rules = evaluate(evidence)
    summary = {
        "approved": "All mandatory release-safety gates passed.",
        "warning": "Mandatory gates passed, but reviewable warnings remain.",
        "blocked": "One or more mandatory release-safety gates failed.",
    }[outcome.value]
    decision = Decision(
        tenant_id=identity.tenant_id,
        release_id=release.id,
        evidence_revision=release.evidence_revision,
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
