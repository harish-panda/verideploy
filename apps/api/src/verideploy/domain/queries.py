"""Filtered, paginated reads for releases and audit events, and the approver inbox.

Lists are filtered, counted and paged in the database, so the portal never downloads a whole
organization's history to show one page. Every query is scoped to the caller's tenant; the
inbox is also shaped by the caller's role, but it only shows what they can already read.
"""

from datetime import datetime

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.domain import service
from verideploy.domain.enums import ProgressiveRolloutState, ReleaseState, Role
from verideploy.domain.models import (
    AuditEvent,
    Deployment,
    MonitorAlert,
    ProgressiveRollout,
    Project,
    Release,
    Team,
    Workload,
)
from verideploy.domain.monitoring import as_utc

MAX_PAGE = 500
PENDING_STATES = (ReleaseState.EVIDENCE_PENDING.value, ReleaseState.EVALUATING.value)
APPROVER_ROLES = {Role.PLATFORM_ADMIN.value, Role.TENANT_ADMIN.value, Role.APPROVER.value}
STATUS_ORDER = {"blocked": 0, "warning": 1, "evaluating": 2, "evidence_pending": 3, "approved": 4}


def _like(value: str) -> str:
    # Escape LIKE wildcards so a search for "50%" matches literally.
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped.lower()}%"


def _release_query(
    identity: RequestIdentity,
    *,
    team_id: str | None,
    workload_id: str | None,
    query: str | None,
) -> Select:
    statement = (
        select(Release, Workload, Project, Team)
        .join(Workload, Workload.id == Release.workload_id)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(Release.tenant_id == identity.tenant_id)
    )
    if team_id == "shared":
        statement = statement.where(Project.team_id.is_(None))
    elif team_id:
        statement = statement.where(Project.team_id == team_id)
    if workload_id:
        statement = statement.where(Release.workload_id == workload_id)
    if query and query.strip():
        pattern = _like(query.strip())
        statement = statement.where(
            or_(
                *(
                    func.lower(column).like(pattern, escape="\\")
                    for column in (
                        Release.artifact_digest,
                        Release.commit_sha,
                        Release.created_by,
                        Workload.name,
                        Project.name,
                    )
                )
            )
        )
    return statement


def _state_filter(statement: Select, state: str | None) -> Select:
    if state == "pending":
        return statement.where(Release.state.in_(PENDING_STATES))
    if state:
        return statement.where(Release.state == state)
    return statement


def release_item(release: Release, workload: Workload, project: Project, team: Team | None) -> dict:
    return {
        "id": release.id,
        "tenant_id": release.tenant_id,
        "workload_id": release.workload_id,
        "commit_sha": release.commit_sha,
        "artifact_digest": release.artifact_digest,
        "state": release.state,
        "evidence_revision": release.evidence_revision,
        "created_by": release.created_by,
        "created_at": release.created_at,
        "workload_name": workload.name,
        "workload_type": workload.workload_type,
        "project_id": project.id,
        "project_name": project.name,
        "team_id": team.id if team else None,
        "team_name": team.name if team else None,
    }


def list_releases(
    session: Session,
    identity: RequestIdentity,
    *,
    state: str | None = None,
    team_id: str | None = None,
    workload_id: str | None = None,
    query: str | None = None,
    sort: str = "newest",
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict], int]:
    """Return one page of releases with their service and team, and the filtered total."""
    service.assert_tenant(session, identity)
    statement = _state_filter(
        _release_query(identity, team_id=team_id, workload_id=workload_id, query=query), state
    )
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    ordering = {
        "newest": (Release.created_at.desc(),),
        "oldest": (Release.created_at.asc(),),
        # Blocked first, because that is what needs attention.
        "status": (
            case(STATUS_ORDER, value=Release.state, else_=9).asc(),
            Release.created_at.desc(),
        ),
        "author": (func.lower(Release.created_by).asc(), Release.created_at.desc()),
    }[sort]
    rows = session.execute(
        statement.order_by(*ordering, Release.id).limit(min(limit, MAX_PAGE)).offset(offset)
    )
    return [release_item(*row) for row in rows], int(total)


def release_stats(
    session: Session,
    identity: RequestIdentity,
    *,
    team_id: str | None = None,
    workload_id: str | None = None,
    query: str | None = None,
) -> dict[str, int]:
    """Count releases per status tab under the same non-status filters as the list."""
    service.assert_tenant(session, identity)
    statement = _release_query(identity, team_id=team_id, workload_id=workload_id, query=query)
    by_state = dict(
        session.execute(
            statement.with_only_columns(Release.state, func.count()).group_by(Release.state)
        ).all()
    )
    return {
        "all": sum(by_state.values()),
        "approved": by_state.get(ReleaseState.APPROVED.value, 0),
        "warning": by_state.get(ReleaseState.WARNING.value, 0),
        "blocked": by_state.get(ReleaseState.BLOCKED.value, 0),
        "pending": sum(by_state.get(state, 0) for state in PENDING_STATES),
    }


def _audit_query(
    identity: RequestIdentity,
    *,
    query: str | None,
    action: str | None,
    actor: str | None,
    since: datetime | None,
) -> Select:
    statement = select(AuditEvent).where(AuditEvent.tenant_id == identity.tenant_id)
    if action:
        # "release" matches release.created, release.evaluated and so on.
        statement = statement.where(
            or_(AuditEvent.action == action, AuditEvent.action.like(f"{action}.%"))
        )
    if actor:
        statement = statement.where(AuditEvent.actor_id == actor)
    if since is not None:
        statement = statement.where(AuditEvent.occurred_at >= since)
    if query and query.strip():
        pattern = _like(query.strip())
        statement = statement.where(
            or_(
                *(
                    func.lower(column).like(pattern, escape="\\")
                    for column in (
                        AuditEvent.action,
                        AuditEvent.actor_id,
                        AuditEvent.target_type,
                        AuditEvent.target_id,
                    )
                )
            )
        )
    return statement


def list_audit_events(
    session: Session,
    identity: RequestIdentity,
    *,
    outcome: str | None = None,
    query: str | None = None,
    action: str | None = None,
    actor: str | None = None,
    since: datetime | None = None,
    order: str = "newest",
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AuditEvent], int]:
    service.assert_tenant(session, identity)
    statement = _audit_query(identity, query=query, action=action, actor=actor, since=since)
    if outcome:
        statement = statement.where(AuditEvent.outcome == outcome)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    ordering = AuditEvent.occurred_at.asc() if order == "oldest" else AuditEvent.occurred_at.desc()
    events = session.scalars(
        statement.order_by(ordering, AuditEvent.id).limit(min(limit, MAX_PAGE)).offset(offset)
    )
    return list(events), int(total)


def audit_stats(
    session: Session,
    identity: RequestIdentity,
    *,
    query: str | None = None,
    action: str | None = None,
    actor: str | None = None,
    since: datetime | None = None,
) -> dict[str, int]:
    service.assert_tenant(session, identity)
    statement = _audit_query(identity, query=query, action=action, actor=actor, since=since)
    by_outcome = dict(
        session.execute(
            statement.with_only_columns(AuditEvent.outcome, func.count()).group_by(
                AuditEvent.outcome
            )
        ).all()
    )
    return {
        "all": sum(by_outcome.values()),
        "success": by_outcome.get("success", 0),
        "failure": sum(count for outcome, count in by_outcome.items() if outcome != "success"),
    }


def inbox(session: Session, identity: RequestIdentity) -> list[dict]:
    """Everything waiting on a person, oldest first, with whether the caller can act on it."""
    service.assert_tenant(session, identity)
    tenant_id = identity.tenant_id
    items: list[dict] = []

    rollouts = session.execute(
        select(ProgressiveRollout, Deployment, Release, Workload, Project, Team)
        .join(Deployment, Deployment.id == ProgressiveRollout.deployment_id)
        .join(Release, Release.id == Deployment.release_id)
        .join(Workload, Workload.id == Release.workload_id)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(
            ProgressiveRollout.tenant_id == tenant_id,
            ProgressiveRollout.state == ProgressiveRolloutState.AWAITING_APPROVAL.value,
        )
    )
    for rollout, deployment, release, workload, _, team in rollouts:
        blocked_reason = None
        if identity.role not in APPROVER_ROLES:
            blocked_reason = "Only approvers and admins can promote a rollout."
        elif release.created_by == identity.actor_id:
            blocked_reason = "You created this release, so someone else must approve it."
        items.append(
            {
                "kind": "rollout_approval",
                "id": rollout.id,
                "title": f"Promote {workload.name} to 100% of traffic",
                "detail": rollout.decision_reason
                or "Runtime checks passed and a person must approve the promotion.",
                "release_id": release.id,
                "artifact_digest": release.artifact_digest,
                "workload_id": workload.id,
                "workload_name": workload.name,
                "team_name": team.name if team else None,
                "requested_by": release.created_by,
                "waiting_since": rollout.updated_at,
                "environment": deployment.environment,
                "can_act": blocked_reason is None,
                "blocked_reason": blocked_reason,
            }
        )

    reviews = session.execute(
        select(Release, Workload, Project, Team)
        .join(Workload, Workload.id == Release.workload_id)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(Release.tenant_id == tenant_id, Release.state == ReleaseState.WARNING.value)
    )
    for release, workload, _, team in reviews:
        items.append(
            {
                "kind": "release_review",
                "id": release.id,
                "title": f"Review warnings on {workload.name}",
                "detail": "Mandatory gates passed, but reviewable warnings remain. It cannot be "
                "deployed until new evidence clears them.",
                "release_id": release.id,
                "artifact_digest": release.artifact_digest,
                "workload_id": workload.id,
                "workload_name": workload.name,
                "team_name": team.name if team else None,
                "requested_by": release.created_by,
                "waiting_since": release.created_at,
                "environment": None,
                "can_act": False,
                "blocked_reason": None,
            }
        )

    alerts = session.execute(
        select(MonitorAlert, Workload, Project, Team)
        .join(Workload, Workload.id == MonitorAlert.workload_id)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(
            MonitorAlert.tenant_id == tenant_id,
            MonitorAlert.state == "open",
            MonitorAlert.rollback_recommended.is_(True),
        )
        .order_by(MonitorAlert.opened_at)
    )
    # One decision per service: several broken objectives after one deploy are one rollback.
    grouped: dict[str, list] = {}
    for alert, workload, _, team in alerts:
        grouped.setdefault(workload.id, []).append((alert, workload, team))
    can_acknowledge = identity.role != Role.VIEWER.value
    for entries in grouped.values():
        first, workload, team = entries[0]
        kinds = [alert.kind.replace("_", " ") for alert, _, _ in entries]
        detail = first.summary
        if len(entries) > 1:
            detail += f" {len(entries)} objectives are broken: {', '.join(kinds)}."
        items.append(
            {
                "kind": "rollback_recommended",
                "id": first.id,
                "alert_ids": [alert.id for alert, _, _ in entries],
                "title": f"Decide on a rollback for {workload.name}",
                "detail": detail,
                "release_id": first.release_id,
                "artifact_digest": None,
                "workload_id": workload.id,
                "workload_name": workload.name,
                "team_name": team.name if team else None,
                "requested_by": "system:monitor",
                "waiting_since": first.opened_at,
                "environment": None,
                "can_act": can_acknowledge,
                "blocked_reason": None if can_acknowledge else "Viewers cannot acknowledge alerts.",
            }
        )
    return sorted(items, key=lambda item: as_utc(item["waiting_since"]))
