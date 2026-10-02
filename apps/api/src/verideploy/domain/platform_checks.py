"""Platform checks: compliance evidence from how the organization runs VeriDeploy (ADR 0032).

Release rules show what each image passed. Frameworks such as ISO 27001, PCI DSS and HIPAA
also ask how the platform itself behaves: is the audit trail intact, is access revoked, are
promotions approved by someone else, are deployed services watched. Each check here reads the
organization's own records and returns a status with a plain explanation:

- ``met``: the records show the control working
- ``at_risk``: it works, but something needs attention
- ``failing``: the platform does not do it
- ``no_evidence``: nothing has happened yet that shows it either way

A check id can carry a parameter after a colon, such as ``audit_retention:365``.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.database import bind_tenant
from verideploy.domain import governance, service
from verideploy.domain.enums import Role
from verideploy.domain.models import (
    AuditEvent,
    Deployment,
    MonitorAlert,
    MonitorTarget,
    ProgressiveRollout,
    Project,
    Release,
    User,
    Workload,
    now,
)
from verideploy.domain.monitoring import as_utc

AGENTIC = ("ai_agent", "mcp_server")
STALE_ALERT = timedelta(hours=24)
ADMIN_ROLES = (Role.TENANT_ADMIN.value, Role.PLATFORM_ADMIN.value)

TITLES = {
    "audit_chain_intact": "Audit trail is tamper-evident and verifies",
    "audit_retention": "Audit events are kept long enough",
    "separation_of_duties": "Promotions are approved by someone other than the author",
    "access_revocation": "Deactivated people lose access at once",
    "privileged_access": "Admin access is limited",
    "team_ownership": "Every service has an accountable owner",
    "monitoring_coverage": "Deployed services are monitored",
    "alert_response": "Alerts are acknowledged within a day",
    "mfa": "Sign-in uses multi-factor authentication",
}


def _result(check_id: str, status: str, detail: str) -> dict:
    name = check_id.split(":", 1)[0]
    return {"id": check_id, "title": TITLES[name], "status": status, "detail": detail}


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def audit_chain_intact(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    chain = governance.check_chain(session, identity)
    if chain["sealed_events"] == 0:
        return "no_evidence", "No audit events have been sealed yet."
    if not chain["valid"]:
        first = chain["problems"][0]
        return "failing", (
            f"Verification found {_plural(chain['problem_count'], 'problem')}, first "
            f"{first['problem']} at event #{first['sequence']}. Export and investigate."
        )
    return "met", (
        f"{_plural(chain['sealed_events'], 'sealed event')} verified; every hash and link "
        "matches. Events are never deleted, so the chain stays whole."
    )


def audit_retention(session: Session, identity: RequestIdentity, days: str | None) -> tuple:
    required = int(days or 365)
    kept = service.get_tenant_controls(session, identity).audit_retention_days
    if kept >= required:
        return "met", f"Audit retention is {kept} days; this framework expects {required}."
    return "at_risk", (
        f"Audit retention is set to {kept} days but this framework expects {required}. "
        "VeriDeploy never deletes audit events, but raise the setting so reviews and exports "
        "cover the full period."
    )


def separation_of_duties(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    rows = session.execute(
        select(ProgressiveRollout.approved_by, Release.created_by)
        .join(Deployment, Deployment.id == ProgressiveRollout.deployment_id)
        .join(Release, Release.id == Deployment.release_id)
        .where(
            ProgressiveRollout.tenant_id == identity.tenant_id,
            ProgressiveRollout.approved_by.is_not(None),
        )
    ).all()
    if not rows:
        return "no_evidence", "No rollout has needed a manual approval yet."
    own = [approver for approver, author in rows if approver == author]
    if own:
        return "failing", f"{_plural(len(own), 'promotion')} approved by the release's own author."
    return "met", (
        f"{_plural(len(rows), 'promotion')} approved, each by someone other than the release "
        "author; the API refuses self-approval."
    )


def access_revocation(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    deactivated = session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.tenant_id == identity.tenant_id, User.is_active.is_(False))
    )
    refused = session.scalar(
        select(func.count())
        .select_from(AuditEvent)
        .where(AuditEvent.tenant_id == identity.tenant_id, AuditEvent.action == "auth.login_denied")
    )
    return "met", (
        f"{_plural(int(deactivated or 0), 'member')} deactivated and "
        f"{_plural(int(refused or 0), 'refused sign-in')} recorded. Deactivation and "
        "suspension are checked on every request, so existing sessions stop working too."
    )


def privileged_access(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    roles = list(
        session.scalars(
            select(User.role).where(User.tenant_id == identity.tenant_id, User.is_active.is_(True))
        )
    )
    if not roles:
        return "no_evidence", "This organization has no password members yet."
    admins = sum(role in ADMIN_ROLES for role in roles)
    # More than two admins and more than a fifth of the members is broader than least privilege.
    if admins > 2 and admins * 5 > len(roles):
        return "at_risk", (
            f"{admins} of {len(roles)} active members are admins. Give most people developer, "
            "approver or viewer roles."
        )
    return "met", f"{_plural(admins, 'admin')} among {_plural(len(roles), 'active member')}."


def team_ownership(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    projects = list(session.scalars(select(Project).where(Project.tenant_id == identity.tenant_id)))
    if not projects:
        return "no_evidence", "No services are registered yet."
    shared = [project.name for project in projects if project.team_id is None]
    if not shared:
        return "met", f"All {_plural(len(projects), 'project')} have an owning team."
    required = service.get_tenant_controls(session, identity).require_team_ownership
    names = ", ".join(shared[:5]) + (" and more" if len(shared) > 5 else "")
    return "at_risk", (
        f"{len(shared)} of {len(projects)} projects have no owning team ({names})."
        + ("" if required else " Requiring team ownership in Settings stops new ones.")
    )


def monitoring_coverage(session: Session, identity: RequestIdentity, scope: str | None) -> tuple:
    statement = (
        select(Workload)
        .join(Release, Release.workload_id == Workload.id)
        .join(Deployment, Deployment.release_id == Release.id)
        .where(Workload.tenant_id == identity.tenant_id)
        .distinct()
    )
    if scope == "agentic":
        statement = statement.where(Workload.workload_type.in_(AGENTIC))
    deployed = list(session.scalars(statement))
    if not deployed:
        return "no_evidence", "Nothing has been deployed yet."
    watched = set(
        session.scalars(
            select(MonitorTarget.workload_id).where(
                MonitorTarget.tenant_id == identity.tenant_id, MonitorTarget.enabled.is_(True)
            )
        )
    )
    missing = [workload.name for workload in deployed if workload.id not in watched]
    if not missing:
        return "met", f"All {_plural(len(deployed), 'deployed service')} are monitored."
    names = ", ".join(missing[:5]) + (" and more" if len(missing) > 5 else "")
    return "at_risk", (
        f"{len(missing)} of {len(deployed)} deployed services have no monitoring: {names}."
    )


def alert_response(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    bind_tenant(session, identity.tenant_id)
    cutoff = now() - STALE_ALERT
    open_alerts = list(
        session.scalars(
            select(MonitorAlert).where(
                MonitorAlert.tenant_id == identity.tenant_id, MonitorAlert.state == "open"
            )
        )
    )
    stale = [alert for alert in open_alerts if as_utc(alert.opened_at) < cutoff]
    if stale:
        return "at_risk", (
            f"{_plural(len(stale), 'alert')} open for more than a day without acknowledgement."
        )
    return "met", (
        "No alert has waited more than a day for acknowledgement"
        + (f"; {_plural(len(open_alerts), 'newer alert')} open." if open_alerts else ".")
    )


def mfa(session: Session, identity: RequestIdentity, _: str | None) -> tuple:
    members = list(
        session.scalars(
            select(User).where(User.tenant_id == identity.tenant_id, User.is_active.is_(True))
        )
    )
    if not members:
        return "no_evidence", "This organization has no password members yet."
    missing = [member for member in members if member.mfa_enabled_at is None]
    required = service.get_tenant_controls(session, identity).require_mfa
    enrolled = f"{len(members) - len(missing)} of {_plural(len(members), 'active member')}"
    if required and not missing:
        return "met", f"Two-step sign-in is required, and {enrolled} use it."
    if required:
        return "at_risk", (
            f"Two-step sign-in is required; {enrolled} use it so far. The rest must set it up "
            "before they can do anything else."
        )
    if not missing:
        return "at_risk", (
            f"All {_plural(len(members), 'active member')} use two-step sign-in, but it is not "
            "required, so new members can skip it. Require it in Settings."
        )
    return "failing", (
        f"Only {enrolled} use two-step sign-in and it is not required. Require it in Settings."
    )


CHECKS = {
    "audit_chain_intact": audit_chain_intact,
    "audit_retention": audit_retention,
    "separation_of_duties": separation_of_duties,
    "access_revocation": access_revocation,
    "privileged_access": privileged_access,
    "team_ownership": team_ownership,
    "monitoring_coverage": monitoring_coverage,
    "alert_response": alert_response,
    "mfa": mfa,
}


def run_checks(session: Session, identity: RequestIdentity, check_ids: list[str]) -> dict:
    """Run each distinct check once and return the results by check id."""
    results = {}
    for check_id in dict.fromkeys(check_ids):
        name, _, parameter = check_id.partition(":")
        status, detail = CHECKS[name](session, identity, parameter or None)
        results[check_id] = _result(check_id, status, detail)
    return results
