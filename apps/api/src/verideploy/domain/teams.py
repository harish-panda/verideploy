"""Teams, team membership and the project catalog (ADR 0025).

Teams let one organization hold many independent groups. Each team owns projects, and the
ownership check in ``service.authorize_team_use`` keeps a developer on one team from changing
another team's services. Everything here stays inside one tenant and relies on the same
tenant scoping and PostgreSQL row-level security as the rest of the schema.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.domain.enums import Role, TeamRole
from verideploy.domain.models import Project, Release, Team, TeamMember, User, Workload
from verideploy.domain.service import (
    assert_tenant,
    audit,
    get_team,
    not_found,
    team_role_of,
    translate_conflict,
)
from verideploy.schemas import (
    ProjectOwnerUpdate,
    TeamCreate,
    TeamMemberCreate,
    TeamMemberUpdate,
)

ORGANIZATION_ADMINS = {Role.PLATFORM_ADMIN.value, Role.TENANT_ADMIN.value}


def _team_counts(session: Session, identity: RequestIdentity) -> tuple[dict, dict]:
    members = dict(
        session.execute(
            select(TeamMember.team_id, func.count())
            .where(TeamMember.tenant_id == identity.tenant_id)
            .group_by(TeamMember.team_id)
        ).all()
    )
    projects = dict(
        session.execute(
            select(Project.team_id, func.count())
            .where(Project.tenant_id == identity.tenant_id, Project.team_id.is_not(None))
            .group_by(Project.team_id)
        ).all()
    )
    return members, projects


def _my_team_roles(session: Session, identity: RequestIdentity) -> dict[str, str]:
    return dict(
        session.execute(
            select(TeamMember.team_id, TeamMember.team_role)
            .join(User, User.id == TeamMember.user_id)
            .where(
                TeamMember.tenant_id == identity.tenant_id,
                User.email == identity.actor_id,
                User.is_active.is_(True),
            )
        ).all()
    )


def _team_read(team: Team, members: dict, projects: dict, roles: dict) -> dict:
    return {
        "id": team.id,
        "tenant_id": team.tenant_id,
        "slug": team.slug,
        "name": team.name,
        "description": team.description,
        "created_by": team.created_by,
        "created_at": team.created_at,
        "member_count": members.get(team.id, 0),
        "project_count": projects.get(team.id, 0),
        "my_team_role": roles.get(team.id),
    }


def list_teams(session: Session, identity: RequestIdentity) -> list[dict]:
    assert_tenant(session, identity)
    teams = session.scalars(
        select(Team).where(Team.tenant_id == identity.tenant_id).order_by(Team.name)
    )
    members, projects = _team_counts(session, identity)
    roles = _my_team_roles(session, identity)
    return [_team_read(team, members, projects, roles) for team in teams]


def create_team(session: Session, identity: RequestIdentity, data: TeamCreate) -> dict:
    assert_tenant(session, identity)
    team = Team(
        tenant_id=identity.tenant_id,
        slug=data.slug,
        name=data.name,
        description=data.description,
        created_by=identity.actor_id,
    )
    session.add(team)
    with translate_conflict(
        session,
        code="team_slug_conflict",
        message=f"A team with the short name '{data.slug}' already exists.",
    ):
        session.flush()
        audit(session, identity, "team.created", team, {"slug": team.slug})
    session.refresh(team)
    return _team_read(team, {}, {}, {})


def _team_members(session: Session, identity: RequestIdentity, team_id: str) -> list[dict]:
    rows = session.execute(
        select(TeamMember, User)
        .join(User, User.id == TeamMember.user_id)
        .where(TeamMember.tenant_id == identity.tenant_id, TeamMember.team_id == team_id)
        .order_by(User.display_name)
    ).all()
    return [
        {
            "user_id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "role": user.role,
            "is_active": user.is_active,
            "team_role": member.team_role,
            "added_by": member.added_by,
            "added_at": member.added_at,
        }
        for member, user in rows
    ]


def list_catalog(
    session: Session, identity: RequestIdentity, *, team_id: str | None = None
) -> list[dict]:
    """Return projects with their owning team, workloads and each workload's latest release."""
    assert_tenant(session, identity)
    query = select(Project).where(Project.tenant_id == identity.tenant_id)
    if team_id is not None:
        query = query.where(Project.team_id == team_id)
    projects = list(session.scalars(query.order_by(Project.name)))
    if not projects:
        return []
    project_ids = [project.id for project in projects]
    team_names = dict(
        session.execute(
            select(Team.id, Team.name).where(Team.tenant_id == identity.tenant_id)
        ).all()
    )
    workloads = list(
        session.scalars(
            select(Workload)
            .where(Workload.tenant_id == identity.tenant_id, Workload.project_id.in_(project_ids))
            .order_by(Workload.name)
        )
    )
    workload_ids = [workload.id for workload in workloads]
    counts: dict[str, int] = {}
    latest: dict[str, Release] = {}
    if workload_ids:
        counts = dict(
            session.execute(
                select(Release.workload_id, func.count())
                .where(
                    Release.tenant_id == identity.tenant_id,
                    Release.workload_id.in_(workload_ids),
                )
                .group_by(Release.workload_id)
            ).all()
        )
        # Newest first, so the first release seen for each workload is its latest one.
        for release in session.scalars(
            select(Release)
            .where(
                Release.tenant_id == identity.tenant_id,
                Release.workload_id.in_(workload_ids),
            )
            .order_by(Release.created_at.desc())
        ):
            latest.setdefault(release.workload_id, release)
    by_project: dict[str, list[dict]] = {project_id: [] for project_id in project_ids}
    for workload in workloads:
        by_project[workload.project_id].append(
            {
                "id": workload.id,
                "name": workload.name,
                "workload_type": workload.workload_type,
                "release_count": counts.get(workload.id, 0),
                "latest_release": latest.get(workload.id),
            }
        )
    return [
        {
            "id": project.id,
            "tenant_id": project.tenant_id,
            "team_id": project.team_id,
            "team_name": team_names.get(project.team_id) if project.team_id else None,
            "slug": project.slug,
            "name": project.name,
            "repository_url": project.repository_url,
            "created_at": project.created_at,
            "workloads": by_project[project.id],
        }
        for project in projects
    ]


def get_team_detail(session: Session, identity: RequestIdentity, team_id: str) -> dict:
    team = get_team(session, identity, team_id)
    members, projects = _team_counts(session, identity)
    detail = _team_read(team, members, projects, _my_team_roles(session, identity))
    detail["members"] = _team_members(session, identity, team.id)
    detail["projects"] = list_catalog(session, identity, team_id=team.id)
    return detail


def _assert_can_manage_members(session: Session, identity: RequestIdentity, team: Team) -> None:
    if identity.role in ORGANIZATION_ADMINS:
        return
    if team_role_of(session, identity, team.id) == TeamRole.MAINTAINER.value:
        return
    raise HTTPException(
        status.HTTP_403_FORBIDDEN,
        {
            "code": "team_maintainer_required",
            "message": f"Only admins and maintainers of {team.name} can change its members.",
        },
    )


def _team_membership(
    session: Session, identity: RequestIdentity, team_id: str, user_id: str
) -> TeamMember:
    member = session.scalar(
        select(TeamMember).where(
            TeamMember.tenant_id == identity.tenant_id,
            TeamMember.team_id == team_id,
            TeamMember.user_id == user_id,
        )
    )
    if member is None:
        raise not_found("Team member")
    return member


def add_team_member(
    session: Session, identity: RequestIdentity, team_id: str, data: TeamMemberCreate
) -> list[dict]:
    team = get_team(session, identity, team_id)
    _assert_can_manage_members(session, identity, team)
    user = session.scalar(
        select(User).where(User.id == data.user_id, User.tenant_id == identity.tenant_id)
    )
    if user is None:
        raise not_found("User")
    if not user.is_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "user_inactive", "message": "Reactivate this member before adding them."},
        )
    member = TeamMember(
        tenant_id=identity.tenant_id,
        team_id=team.id,
        user_id=user.id,
        team_role=data.team_role.value,
        added_by=identity.actor_id,
    )
    session.add(member)
    with translate_conflict(
        session,
        code="team_member_conflict",
        message=f"{user.display_name} is already a member of {team.name}.",
    ):
        session.flush()
        audit(
            session,
            identity,
            "team.member_added",
            team,
            {"user_id": user.id, "email": user.email, "team_role": member.team_role},
        )
    return _team_members(session, identity, team.id)


def update_team_member(
    session: Session,
    identity: RequestIdentity,
    team_id: str,
    user_id: str,
    data: TeamMemberUpdate,
) -> list[dict]:
    team = get_team(session, identity, team_id)
    _assert_can_manage_members(session, identity, team)
    member = _team_membership(session, identity, team.id, user_id)
    previous = member.team_role
    member.team_role = data.team_role.value
    audit(
        session,
        identity,
        "team.member_updated",
        team,
        {"user_id": user_id, "previous": previous, "team_role": member.team_role},
    )
    session.commit()
    return _team_members(session, identity, team.id)


def remove_team_member(
    session: Session, identity: RequestIdentity, team_id: str, user_id: str
) -> None:
    team = get_team(session, identity, team_id)
    _assert_can_manage_members(session, identity, team)
    member = _team_membership(session, identity, team.id, user_id)
    session.delete(member)
    audit(session, identity, "team.member_removed", team, {"user_id": user_id})
    session.commit()


def update_project_owner(
    session: Session, identity: RequestIdentity, project_id: str, data: ProjectOwnerUpdate
) -> Project:
    """Assign or clear a project's owning team. Only organization admins may do this."""
    assert_tenant(session, identity)
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.tenant_id == identity.tenant_id)
    )
    if project is None:
        raise not_found("Project")
    if data.team_id is not None:
        get_team(session, identity, data.team_id)
    previous = project.team_id
    project.team_id = data.team_id
    audit(
        session,
        identity,
        "project.owner_changed",
        project,
        {"previous_team_id": previous, "team_id": project.team_id},
    )
    session.commit()
    session.refresh(project)
    return project
