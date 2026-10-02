import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.config import get_settings
from verideploy.database import bind_tenant
from verideploy.domain.enums import (
    DeploymentHealthStatus,
    DeploymentState,
    DeploymentSyncStatus,
    ProgressiveRolloutState,
    ReleaseState,
    Role,
    TenantStatus,
)
from verideploy.domain.lifecycle import transition
from verideploy.domain.models import (
    AuditEvent,
    BackgroundJob,
    Decision,
    Deployment,
    DeploymentVerification,
    Evidence,
    IdempotencyRecord,
    ProgressiveRollout,
    Project,
    Release,
    RolloutAnalysis,
    RolloutEvent,
    RuleResult,
    Team,
    TeamMember,
    Tenant,
    TenantControls,
    User,
    Workload,
    now,
)
from verideploy.domain.policy import evaluate, policy_version
from verideploy.schemas import (
    DeploymentCreate,
    DeploymentVerificationCreate,
    EvidenceCreate,
    LoginRequest,
    OrganizationCreate,
    OrganizationUpdate,
    PasswordChange,
    ProgressiveRolloutCreate,
    ProjectCreate,
    ProvenanceReportCreate,
    ReleaseCreate,
    RolloutActionCreate,
    RolloutAnalysisCreate,
    SBOMReportCreate,
    SecretReportCreate,
    SignatureReportCreate,
    TenantControlsUpdate,
    TenantCreate,
    UserCreate,
    UserUpdate,
    VulnerabilityReportCreate,
    WorkloadCreate,
)
from verideploy.security.passwords import DUMMY_HASH, hash_password, verify_password
from verideploy.security.tokens import sign_hs256_token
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


def audit(
    session: Session,
    identity: RequestIdentity,
    action: str,
    target,
    details=None,
    *,
    outcome: str = "success",
) -> None:
    session.add(
        AuditEvent(
            tenant_id=identity.tenant_id,
            actor_id=identity.actor_id,
            action=action,
            target_type=target.__class__.__name__.lower(),
            target_id=target.id,
            outcome=outcome,
            details=details or {},
        )
    )


def create_tenant(session: Session, data: TenantCreate) -> Tenant:
    tenant = Tenant(**data.model_dump())
    session.add(tenant)
    with translate_conflict(
        session,
        code="tenant_slug_conflict",
        message=f"An organization with the short name '{data.slug}' already exists.",
    ):
        session.flush()
        session.add(TenantControls(tenant_id=tenant.id))
    session.refresh(tenant)
    return tenant


def provision_organization(
    session: Session,
    *,
    name: str,
    slug: str,
    admin_name: str,
    admin_email: str,
    admin_password: str,
    admin_role: Role,
    created_by: str,
) -> tuple[Tenant, User]:
    """Add a tenant, its controls and its first admin to the session without committing."""
    tenant = Tenant(slug=slug, name=name)
    session.add(tenant)
    session.flush()
    # The new tenant's rows must be written under its own RLS context.
    identity = RequestIdentity(tenant_id=tenant.id, actor_id=created_by, role=admin_role.value)
    bind_tenant_context(session, identity)
    session.add(TenantControls(tenant_id=tenant.id))
    user = User(
        tenant_id=tenant.id,
        email=admin_email,
        display_name=admin_name,
        password_hash=hash_password(admin_password),
        role=admin_role.value,
        created_by=created_by,
    )
    session.add(user)
    session.flush()
    audit(session, identity, "organization.created", tenant, {"admin_email": admin_email})
    return tenant, user


def create_organization(
    session: Session, identity: RequestIdentity, data: OrganizationCreate
) -> Tenant:
    """Create an organization with its first admin. Callers must be platform admins."""
    with translate_conflict(
        session,
        code="tenant_slug_conflict",
        message=f"An organization with the short name '{data.slug}' already exists.",
    ):
        tenant, _ = provision_organization(
            session,
            name=data.name,
            slug=data.slug,
            admin_name=data.admin_name,
            admin_email=data.admin_email,
            admin_password=data.admin_password,
            admin_role=Role.TENANT_ADMIN,
            created_by=identity.actor_id,
        )
    session.refresh(tenant)
    return tenant


def list_organizations(session: Session) -> list[Tenant]:
    # tenants holds only names and slugs and is not tenant-owned, so it has no RLS policy.
    return list(session.scalars(select(Tenant).order_by(Tenant.created_at)))


def update_organization_status(
    session: Session, identity: RequestIdentity, tenant_id: str, data: OrganizationUpdate
) -> Tenant:
    """Suspend or reactivate an organization. Its data is kept either way."""
    tenant = session.get(Tenant, tenant_id)
    if tenant is None:
        raise not_found("Organization")
    if tenant.id == identity.tenant_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "code": "cannot_suspend_own_organization",
                "message": "Super admins cannot suspend the organization they are signed in to.",
            },
        )
    previous = tenant.status
    if previous == data.status.value:
        return tenant
    tenant.status = data.status.value
    action = (
        "organization.suspended"
        if data.status == TenantStatus.SUSPENDED
        else "organization.reactivated"
    )
    details = {"slug": tenant.slug, "previous": previous}
    # Record the change in the affected organization's own trail as well as the platform
    # admin's, so its members can see who suspended it. RLS checks each insert at flush time,
    # so the tenant context is switched around the first write.
    affected = RequestIdentity(tenant_id=tenant.id, actor_id=identity.actor_id, role=identity.role)
    bind_tenant_context(session, affected)
    audit(session, affected, action, tenant, details)
    session.flush()
    bind_tenant_context(session, identity)
    audit(session, identity, action, tenant, details)
    session.commit()
    session.refresh(tenant)
    return tenant


def ensure_bootstrap_admin(session: Session) -> bool:
    """Seed the platform organization and its admin once; return whether anything was created.

    Keyed on the platform organization's slug rather than on any platform-admin row, so the
    check works under RLS and never recreates an account an operator removed on purpose.
    """
    settings = get_settings()
    password = settings.bootstrap_password()
    if password is None:
        return False
    if session.scalar(select(Tenant.id).where(Tenant.slug == settings.bootstrap_org_slug)):
        return False
    email = settings.bootstrap_admin_email.strip().lower()
    try:
        provision_organization(
            session,
            name=settings.bootstrap_org_name,
            slug=settings.bootstrap_org_slug,
            admin_name="Platform Admin",
            admin_email=email,
            admin_password=password,
            admin_role=Role.PLATFORM_ADMIN,
            created_by="system",
        )
        session.commit()
    except IntegrityError:
        # Another process seeded it first.
        session.rollback()
        return False
    return True


def change_password(session: Session, identity: RequestIdentity, data: PasswordChange) -> None:
    assert_tenant(session, identity)
    user = session.scalar(
        select(User).where(User.tenant_id == identity.tenant_id, User.email == identity.actor_id)
    )
    if user is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            {"code": "no_password_account", "message": "This identity has no password account."},
        )
    # 400 rather than 401: a wrong current password must not look like an expired session.
    if not verify_password(data.current_password, user.password_hash):
        audit(session, identity, "auth.password_change_failed", user, outcome="failure")
        session.commit()
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            {"code": "invalid_current_password", "message": "Your current password is incorrect."},
        )
    if data.current_password == data.new_password:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            {"code": "password_unchanged", "message": "Choose a password you have not used here."},
        )
    user.password_hash = hash_password(data.new_password)
    audit(session, identity, "auth.password_changed", user)
    session.commit()


def invalid_credentials() -> HTTPException:
    # One message for an unknown tenant, unknown email or wrong password, so the response
    # does not reveal which tenants or accounts exist.
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={
            "code": "invalid_credentials",
            "message": "Invalid organization, email or password.",
        },
    )


def authenticate(session: Session, data: LoginRequest) -> dict:
    """Verify a password and issue a signed session token carrying the stored role."""
    tenant = session.scalar(select(Tenant).where(Tenant.slug == data.tenant_slug.strip()))
    user = None
    if tenant is not None:
        # users is tenant-owned, so RLS must be bound before the lookup.
        bind_tenant_context(
            session, RequestIdentity(tenant_id=tenant.id, actor_id=data.email, role="")
        )
        user = session.scalar(
            select(User).where(User.tenant_id == tenant.id, User.email == data.email)
        )
    if user is None:
        verify_password(data.password, DUMMY_HASH)
        raise invalid_credentials()

    identity = RequestIdentity(tenant_id=tenant.id, actor_id=user.email, role=user.role)
    if not verify_password(data.password, user.password_hash):
        audit(session, identity, "auth.login_failed", user, outcome="failure")
        session.commit()
        raise invalid_credentials()
    # These checks follow the password check, so they reveal nothing to someone guessing.
    blocked = None
    if tenant.status == TenantStatus.SUSPENDED.value:
        blocked = ("organization_suspended", "This organization is suspended.")
    elif not user.is_active:
        blocked = ("account_deactivated", "This account has been deactivated by an admin.")
    if blocked is not None:
        audit(session, identity, "auth.login_denied", user, {"code": blocked[0]}, outcome="failure")
        session.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, {"code": blocked[0], "message": blocked[1]})

    if user.mfa_enabled_at is not None:
        # The password was right; the session waits for the second step (ADR 0033).
        from verideploy.domain import mfa

        audit(session, identity, "auth.mfa_challenged", user)
        session.commit()
        return mfa.challenge(tenant, user)
    user.last_login_at = now()
    audit(session, identity, "auth.login", user, {"role": user.role})
    session.commit()
    controls = session.scalar(select(TenantControls).where(TenantControls.tenant_id == tenant.id))
    return {
        **issue_session(tenant, user),
        "mfa_enrollment_required": bool(controls and controls.require_mfa),
    }


def issue_session(tenant: Tenant, user: User, *, amr: tuple[str, ...] = ("pwd",)) -> dict:
    """A one-hour API session; ``amr`` records whether the second step was proved (RFC 8176)."""
    settings = get_settings()
    token, expires_at = sign_hs256_token(
        subject=user.email,
        tenant_id=tenant.id,
        role=user.role,
        secret=settings.oidc_hs256_secret,
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        extra_claims={"amr": list(amr)},
    )
    return {
        "access_token": token,
        "expires_at": expires_at,
        "tenant_id": tenant.id,
        "tenant_name": tenant.name,
        "tenant_slug": tenant.slug,
        "actor_id": user.email,
        "display_name": user.display_name,
        "role": user.role,
    }


def list_users(session: Session, identity: RequestIdentity) -> list[User]:
    assert_tenant(session, identity)
    return list(
        session.scalars(
            select(User).where(User.tenant_id == identity.tenant_id).order_by(User.created_at)
        )
    )


def create_user(session: Session, identity: RequestIdentity, data: UserCreate) -> User:
    assert_tenant(session, identity)
    user = User(
        tenant_id=identity.tenant_id,
        email=data.email,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        role=Role(data.role).value,
        created_by=identity.actor_id,
    )
    session.add(user)
    with translate_conflict(
        session,
        code="user_email_conflict",
        message=f"A user with email '{data.email}' already exists in this organization.",
    ):
        session.flush()
        audit(session, identity, "user.created", user, {"email": data.email, "role": user.role})
    session.refresh(user)
    return user


def update_user(
    session: Session, identity: RequestIdentity, user_id: str, data: UserUpdate
) -> User:
    """Change a member's role or deactivate them; admins cannot lock themselves out."""
    assert_tenant(session, identity)
    user = session.scalar(
        select(User).where(User.id == user_id, User.tenant_id == identity.tenant_id)
    )
    if user is None:
        raise not_found("User")
    changes = data.model_dump(exclude_none=True)
    if not changes:
        return user
    if user.email == identity.actor_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "code": "cannot_change_own_account",
                "message": "Ask another admin to change your own role or access.",
            },
        )
    if user.role == Role.PLATFORM_ADMIN.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "code": "platform_admin_protected",
                "message": "Super admin accounts cannot be changed from member management.",
            },
        )
    previous = {"role": user.role, "is_active": user.is_active}
    if "role" in changes:
        user.role = Role(changes["role"]).value
    if "is_active" in changes:
        user.is_active = changes["is_active"]
    action = "user.updated"
    if previous["is_active"] and not user.is_active:
        action = "user.deactivated"
    elif not previous["is_active"] and user.is_active:
        action = "user.reactivated"
    audit(
        session,
        identity,
        action,
        user,
        {"email": user.email, "previous": previous, "role": user.role, "is_active": user.is_active},
    )
    session.commit()
    session.refresh(user)
    return user


def bind_tenant_context(session: Session, identity: RequestIdentity) -> None:
    bind_tenant(session, identity.tenant_id)


def assert_tenant(session: Session, identity: RequestIdentity) -> Tenant:
    bind_tenant_context(session, identity)
    tenant = session.get(Tenant, identity.tenant_id)
    if tenant is None:
        raise not_found("Organization")
    return tenant


def get_tenant_controls(session: Session, identity: RequestIdentity) -> TenantControls:
    assert_tenant(session, identity)
    controls = session.scalar(
        select(TenantControls).where(TenantControls.tenant_id == identity.tenant_id)
    )
    if controls is None:
        raise not_found("Tenant controls")
    return controls


def update_tenant_controls(
    session: Session,
    identity: RequestIdentity,
    data: TenantControlsUpdate,
) -> TenantControls:
    controls = get_tenant_controls(session, identity)
    if data.require_mfa and not controls.require_mfa:
        # An admin who turned this on without using it would lock themselves into enrollment.
        admin = session.scalar(
            select(User).where(
                User.tenant_id == identity.tenant_id, User.email == identity.actor_id
            )
        )
        if admin is not None and admin.mfa_enabled_at is None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                {
                    "code": "mfa_required_first",
                    "message": "Turn on two-step sign-in for your own account first.",
                },
            )
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(controls, field, value)
    controls.updated_by = identity.actor_id
    controls.updated_at = now()
    audit(
        session,
        identity,
        "tenant_controls.updated",
        controls,
        data.model_dump(exclude_none=True),
    )
    session.commit()
    session.refresh(controls)
    return controls


def _assert_quota(current: int, limit: int, resource: str) -> None:
    if current >= limit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": f"{resource}_quota_exceeded",
                "message": f"Tenant {resource} quota of {limit} has been reached.",
            },
        )


def get_team(session: Session, identity: RequestIdentity, team_id: str) -> Team:
    bind_tenant_context(session, identity)
    team = session.scalar(
        select(Team).where(Team.id == team_id, Team.tenant_id == identity.tenant_id)
    )
    if team is None:
        raise not_found("Team")
    return team


def team_role_of(session: Session, identity: RequestIdentity, team_id: str) -> str | None:
    """Return the caller's team role, or None. Deactivated members hold no team role."""
    return session.scalar(
        select(TeamMember.team_role)
        .join(User, User.id == TeamMember.user_id)
        .where(
            TeamMember.tenant_id == identity.tenant_id,
            TeamMember.team_id == team_id,
            User.tenant_id == identity.tenant_id,
            User.email == identity.actor_id,
            User.is_active.is_(True),
        )
    )


def _deny_project_change(
    session: Session,
    identity: RequestIdentity,
    target,
    *,
    code: str,
    message: str,
    team_id: str | None,
) -> HTTPException:
    # A denied change is a governance signal, so it is recorded before the request fails.
    audit(
        session,
        identity,
        "project.change_denied",
        target,
        {"code": code, "team_id": team_id},
        outcome="failure",
    )
    session.commit()
    return HTTPException(status.HTTP_403_FORBIDDEN, {"code": code, "message": message})


def authorize_team_use(
    session: Session, identity: RequestIdentity, team_id: str | None, target
) -> None:
    """Enforce team ownership for developers (ADR 0025).

    Only developers are team-scoped. Admins govern every team, approvers and viewers review
    across teams, and CI service accounts act for the whole organization. Reads stay
    organization-wide so that central governance keeps full visibility.
    """
    if identity.role != Role.DEVELOPER.value:
        return
    if team_id is None:
        if get_tenant_controls(session, identity).require_team_ownership:
            raise _deny_project_change(
                session,
                identity,
                target,
                code="team_ownership_required",
                message="This organization requires every project to have an owning team. "
                "Choose one of your teams, or ask an admin to assign one.",
                team_id=None,
            )
        return
    if team_role_of(session, identity, team_id) is None:
        team = get_team(session, identity, team_id)
        raise _deny_project_change(
            session,
            identity,
            target,
            code="team_membership_required",
            message=f"Only members of the {team.name} team can change its projects.",
            team_id=team_id,
        )


def authorize_workload_change(
    session: Session, identity: RequestIdentity, workload: Workload
) -> None:
    if identity.role != Role.DEVELOPER.value:
        return
    project = session.scalar(
        select(Project).where(
            Project.id == workload.project_id, Project.tenant_id == identity.tenant_id
        )
    )
    if project is None:
        raise not_found("Project")
    authorize_team_use(session, identity, project.team_id, project)


def authorize_release_change(session: Session, identity: RequestIdentity, release: Release) -> None:
    if identity.role != Role.DEVELOPER.value:
        return
    authorize_workload_change(
        session, identity, get_workload(session, identity, release.workload_id)
    )


def get_release_for_change(session: Session, identity: RequestIdentity, release_id: str) -> Release:
    release = get_release(session, identity, release_id)
    authorize_release_change(session, identity, release)
    return release


def get_deployment_for_change(
    session: Session, identity: RequestIdentity, deployment_id: str
) -> Deployment:
    deployment = get_deployment(session, identity, deployment_id)
    if identity.role == Role.DEVELOPER.value:
        authorize_release_change(
            session, identity, get_release(session, identity, deployment.release_id)
        )
    return deployment


def get_rollout_for_change(
    session: Session, identity: RequestIdentity, rollout_id: str
) -> ProgressiveRollout:
    rollout = get_progressive_rollout(session, identity, rollout_id)
    if identity.role == Role.DEVELOPER.value:
        get_deployment_for_change(session, identity, rollout.deployment_id)
    return rollout


def create_project(session: Session, identity: RequestIdentity, data: ProjectCreate) -> Project:
    tenant = assert_tenant(session, identity)
    if data.team_id is not None:
        get_team(session, identity, data.team_id)
    authorize_team_use(session, identity, data.team_id, tenant)
    controls = get_tenant_controls(session, identity)
    project_count = session.scalar(
        select(func.count()).select_from(Project).where(Project.tenant_id == identity.tenant_id)
    )
    _assert_quota(int(project_count or 0), controls.max_projects, "project")
    project = Project(tenant_id=identity.tenant_id, **data.model_dump())
    session.add(project)
    with translate_conflict(
        session,
        code="project_slug_conflict",
        message=f"A project with slug '{data.slug}' already exists in this organization.",
    ):
        session.flush()
        audit(session, identity, "project.created", project, {"team_id": project.team_id})
    session.refresh(project)
    return project


def create_workload(session: Session, identity: RequestIdentity, data: WorkloadCreate) -> Workload:
    bind_tenant_context(session, identity)
    project = session.scalar(
        select(Project).where(
            Project.id == data.project_id, Project.tenant_id == identity.tenant_id
        )
    )
    if project is None:
        raise not_found("Project")
    authorize_team_use(session, identity, project.team_id, project)
    controls = get_tenant_controls(session, identity)
    workload_count = session.scalar(
        select(func.count())
        .select_from(Workload)
        .where(
            Workload.tenant_id == identity.tenant_id,
            Workload.project_id == data.project_id,
        )
    )
    _assert_quota(int(workload_count or 0), controls.max_workloads_per_project, "workload")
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


def get_workload(session: Session, identity: RequestIdentity, workload_id: str) -> Workload:
    bind_tenant_context(session, identity)
    workload = session.scalar(
        select(Workload).where(
            Workload.id == workload_id,
            Workload.tenant_id == identity.tenant_id,
        )
    )
    if workload is None:
        raise not_found("Workload")
    return workload


def list_workloads(session: Session, identity: RequestIdentity) -> list[Workload]:
    assert_tenant(session, identity)
    return list(
        session.scalars(
            select(Workload)
            .where(Workload.tenant_id == identity.tenant_id)
            .order_by(Workload.created_at.desc())
        )
    )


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
    bind_tenant_context(session, identity)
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
    authorize_workload_change(session, identity, workload)
    controls = get_tenant_controls(session, identity)
    release_count = session.scalar(
        select(func.count())
        .select_from(Release)
        .where(
            Release.tenant_id == identity.tenant_id,
            Release.workload_id == data.workload_id,
        )
    )
    _assert_quota(int(release_count or 0), controls.max_releases_per_workload, "release")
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
    bind_tenant_context(session, identity)
    release = session.scalar(
        select(Release).where(Release.id == release_id, Release.tenant_id == identity.tenant_id)
    )
    if release is None:
        raise not_found("Release")
    return release


def enqueue_evaluation(
    session: Session, identity: RequestIdentity, release_id: str
) -> BackgroundJob:
    release = get_release_for_change(session, identity, release_id)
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
    bind_tenant_context(session, identity)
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
    release = get_release_for_change(session, identity, release_id)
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
    release = get_release_for_change(session, identity, release_id)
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
    release = get_release_for_change(session, identity, release_id)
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
    release = get_release_for_change(session, identity, release_id)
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
    release = get_release_for_change(session, identity, release_id)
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
    release = get_release_for_change(session, identity, release_id)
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


def _deployment_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", value.casefold()).strip("-")
    return slug[:40] or "workload"


def _desired_manifest(
    *,
    workload: Workload,
    release: Release,
    namespace: str,
    replicas: int,
    strategy: str,
) -> dict:
    name = _deployment_slug(workload.name)
    labels = {"app.kubernetes.io/name": name, "app.kubernetes.io/managed-by": "verideploy"}
    pod_template = {
        "metadata": {"labels": labels},
        "spec": {
            "containers": [
                {
                    "name": name,
                    "image": f"verideploy-api@{release.artifact_digest}",
                    "ports": [{"name": "http", "containerPort": 8000}],
                    "resources": {
                        "requests": {"cpu": "50m", "memory": "96Mi"},
                        "limits": {"cpu": "250m", "memory": "256Mi"},
                    },
                    "readinessProbe": {"httpGet": {"path": "/health/ready", "port": "http"}},
                    "livenessProbe": {"httpGet": {"path": "/health/live", "port": "http"}},
                }
            ]
        },
    }
    manifest = {
        "apiVersion": "apps/v1" if strategy == "rolling" else "argoproj.io/v1alpha1",
        "kind": "Deployment" if strategy == "rolling" else "Rollout",
        "metadata": {"name": name, "namespace": namespace, "labels": labels},
        "spec": {
            "replicas": replicas,
            "selector": {"matchLabels": {"app.kubernetes.io/name": name}},
            "template": pod_template,
            "revisionHistoryLimit": 5,
            "rollbackWindow": {"revisions": 3},
        },
    }
    if strategy == "rolling":
        manifest["spec"].pop("rollbackWindow")
        manifest["spec"]["strategy"] = {
            "type": "RollingUpdate",
            "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1},
        }
    elif strategy == "canary":
        manifest["spec"]["strategy"] = {
            "canary": {
                "stableService": f"{name}-stable",
                "canaryService": f"{name}-canary",
                "steps": [
                    {"setWeight": 10},
                    {"pause": {"duration": "30s"}},
                    {"analysis": {"templates": [{"templateName": "verideploy-slo"}]}},
                    {"setWeight": 50},
                    {"pause": {}},
                    {"setWeight": 100},
                ],
            }
        }
    else:
        manifest["spec"]["strategy"] = {
            "blueGreen": {
                "activeService": f"{name}-active",
                "previewService": f"{name}-preview",
                "autoPromotionEnabled": False,
                "scaleDownDelaySeconds": 30,
                "prePromotionAnalysis": {"templates": [{"templateName": "verideploy-slo"}]},
            }
        }
    return manifest


def default_namespace(
    session: Session, identity: RequestIdentity, tenant: Tenant, workload: Workload
) -> str:
    """Give each team its own namespace so Kubernetes quotas and RBAC can follow ownership."""
    team_slug = session.scalar(
        select(Team.slug)
        .join(Project, Project.team_id == Team.id)
        .where(Project.id == workload.project_id, Project.tenant_id == identity.tenant_id)
    )
    name = f"vd-{tenant.slug}-{team_slug}" if team_slug else f"vd-{tenant.slug}"
    # Truncation must not leave a trailing hyphen, which is not a valid DNS label.
    return name[:63].rstrip("-")


def _deployment_detail_hash(manifest: dict, release: Release, environment: str) -> str:
    canonical = json.dumps(
        {
            "artifact_digest": release.artifact_digest,
            "environment": environment,
            "manifest": manifest,
        },
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return sha256(canonical).hexdigest()


def _current_approved_decision(
    session: Session, identity: RequestIdentity, release: Release
) -> Decision:
    decision = session.scalar(
        select(Decision)
        .where(
            Decision.release_id == release.id,
            Decision.tenant_id == identity.tenant_id,
            Decision.evidence_revision == release.evidence_revision,
        )
        .order_by(Decision.decided_at.desc())
    )
    if (
        decision is None
        or decision.outcome != "approved"
        or release.state != ReleaseState.APPROVED.value
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "release_not_approved",
                "message": "Only a current approved release can enter GitOps delivery.",
            },
        )
    return decision


def create_deployment(
    session: Session,
    identity: RequestIdentity,
    release_id: str,
    data: DeploymentCreate,
) -> Deployment:
    release = get_release_for_change(session, identity, release_id)
    _current_approved_decision(session, identity, release)
    existing = session.scalar(
        select(Deployment).where(
            Deployment.release_id == release.id,
            Deployment.tenant_id == identity.tenant_id,
            Deployment.environment == data.environment,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "deployment_already_exists",
                "message": "This release already has a deployment for the requested environment.",
            },
        )
    workload = session.scalar(
        select(Workload).where(
            Workload.id == release.workload_id,
            Workload.tenant_id == identity.tenant_id,
        )
    )
    if workload is None:
        raise not_found("Workload")
    tenant = assert_tenant(session, identity)
    namespace = data.namespace or default_namespace(session, identity, tenant, workload)
    manifest = _desired_manifest(
        workload=workload,
        release=release,
        namespace=namespace,
        replicas=data.replicas,
        strategy=data.strategy,
    )
    deployment = Deployment(
        tenant_id=identity.tenant_id,
        release_id=release.id,
        environment=data.environment,
        namespace=namespace,
        strategy=data.strategy,
        state=DeploymentState.PENDING.value,
        sync_status=DeploymentSyncStatus.PENDING.value,
        health_status=DeploymentHealthStatus.UNKNOWN.value,
        gitops_revision=_deployment_detail_hash(manifest, release, data.environment),
        desired_digest=release.artifact_digest,
        replicas_desired=data.replicas,
        replicas_ready=0,
        desired_manifest=manifest,
    )
    session.add(deployment)
    session.flush()
    audit(
        session,
        identity,
        "deployment.requested",
        deployment,
        {
            "release_id": release.id,
            "environment": data.environment,
            "gitops_revision": deployment.gitops_revision,
            "desired_digest": deployment.desired_digest,
        },
    )
    session.commit()
    session.refresh(deployment)
    return deployment


def get_deployment(session: Session, identity: RequestIdentity, deployment_id: str) -> Deployment:
    bind_tenant_context(session, identity)
    deployment = session.scalar(
        select(Deployment).where(
            Deployment.id == deployment_id,
            Deployment.tenant_id == identity.tenant_id,
        )
    )
    if deployment is None:
        raise not_found("Deployment")
    return deployment


def sync_deployment(session: Session, identity: RequestIdentity, deployment_id: str) -> Deployment:
    deployment = get_deployment_for_change(session, identity, deployment_id)
    release = get_release(session, identity, deployment.release_id)
    _current_approved_decision(session, identity, release)
    deployment.state = DeploymentState.VERIFYING.value
    deployment.sync_status = DeploymentSyncStatus.SYNCED.value
    deployment.last_sync_at = now()
    audit(
        session,
        identity,
        "deployment.synced",
        deployment,
        {
            "gitops_revision": deployment.gitops_revision,
            "desired_digest": deployment.desired_digest,
        },
    )
    session.commit()
    session.refresh(deployment)
    return deployment


def verify_deployment(
    session: Session,
    identity: RequestIdentity,
    deployment_id: str,
    data: DeploymentVerificationCreate,
) -> Deployment:
    deployment = get_deployment_for_change(session, identity, deployment_id)
    if deployment.sync_status != DeploymentSyncStatus.SYNCED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "deployment_not_synced",
                "message": (
                    "Synchronize the GitOps revision before submitting runtime verification."
                ),
            },
        )
    checks = list(data.checks)
    digest_matches = data.observed_digest == deployment.desired_digest
    for check in checks:
        session.add(
            DeploymentVerification(
                tenant_id=identity.tenant_id,
                deployment_id=deployment.id,
                check_name=check.check_name,
                status=check.status,
                observed_value=check.observed_value,
                expected_value=check.expected_value,
            )
        )
    if not digest_matches:
        session.add(
            DeploymentVerification(
                tenant_id=identity.tenant_id,
                deployment_id=deployment.id,
                check_name="image_digest",
                status="fail",
                observed_value=data.observed_digest,
                expected_value=deployment.desired_digest,
            )
        )
    passed = digest_matches and all(check.status == "pass" for check in checks)
    deployment.observed_digest = data.observed_digest
    deployment.last_verified_at = now()
    deployment.replicas_ready = deployment.replicas_desired if passed else 0
    deployment.health_status = (
        DeploymentHealthStatus.HEALTHY.value if passed else DeploymentHealthStatus.DEGRADED.value
    )
    deployment.state = DeploymentState.HEALTHY.value if passed else DeploymentState.DEGRADED.value
    audit(
        session,
        identity,
        "deployment.verified",
        deployment,
        {
            "health_status": deployment.health_status,
            "observed_digest": data.observed_digest,
            "checks": len(checks),
        },
    )
    session.commit()
    session.refresh(deployment)
    return deployment


def list_deployment_verifications(
    session: Session, identity: RequestIdentity, deployment_id: str
) -> list[DeploymentVerification]:
    get_deployment(session, identity, deployment_id)
    return list(
        session.scalars(
            select(DeploymentVerification)
            .where(
                DeploymentVerification.deployment_id == deployment_id,
                DeploymentVerification.tenant_id == identity.tenant_id,
            )
            .order_by(DeploymentVerification.checked_at.asc())
        )
    )


def _record_rollout_event(
    session: Session,
    identity: RequestIdentity,
    rollout: ProgressiveRollout,
    *,
    action: str,
    from_state: str | None,
    reason: str,
    details: dict | None = None,
) -> None:
    session.add(
        RolloutEvent(
            tenant_id=identity.tenant_id,
            rollout_id=rollout.id,
            action=action,
            from_state=from_state,
            to_state=rollout.state,
            actor_id=identity.actor_id,
            reason=reason,
            details=details or {},
        )
    )


def get_progressive_rollout(
    session: Session, identity: RequestIdentity, rollout_id: str
) -> ProgressiveRollout:
    bind_tenant_context(session, identity)
    rollout = session.scalar(
        select(ProgressiveRollout).where(
            ProgressiveRollout.id == rollout_id,
            ProgressiveRollout.tenant_id == identity.tenant_id,
        )
    )
    if rollout is None:
        raise not_found("Progressive rollout")
    return rollout


def create_progressive_rollout(
    session: Session,
    identity: RequestIdentity,
    deployment_id: str,
    data: ProgressiveRolloutCreate,
) -> ProgressiveRollout:
    deployment = get_deployment_for_change(session, identity, deployment_id)
    release = get_release(session, identity, deployment.release_id)
    _current_approved_decision(session, identity, release)
    if deployment.strategy not in {"canary", "blue_green"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "progressive_strategy_required",
                "message": "Create a canary or blue-green deployment before starting a rollout.",
            },
        )
    if (
        deployment.sync_status != DeploymentSyncStatus.SYNCED.value
        or deployment.health_status != DeploymentHealthStatus.HEALTHY.value
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "deployment_not_verified",
                "message": "Synchronize and verify the candidate before progressive delivery.",
            },
        )
    if data.stable_digest == deployment.desired_digest:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "stable_candidate_digest_match",
                "message": "Stable and candidate digests must identify different artifacts.",
            },
        )
    existing = session.scalar(
        select(ProgressiveRollout).where(
            ProgressiveRollout.deployment_id == deployment.id,
            ProgressiveRollout.tenant_id == identity.tenant_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "rollout_already_exists",
                "message": "This deployment already has a progressive rollout.",
            },
        )
    requires_approval = data.requires_manual_approval or not data.auto_promote
    rollout = ProgressiveRollout(
        tenant_id=identity.tenant_id,
        deployment_id=deployment.id,
        strategy=deployment.strategy,
        state=ProgressiveRolloutState.PROGRESSING.value,
        current_step="initial_traffic" if deployment.strategy == "canary" else "preview",
        traffic_weight=10 if deployment.strategy == "canary" else 0,
        stable_digest=data.stable_digest,
        candidate_digest=deployment.desired_digest,
        auto_promote=data.auto_promote,
        requires_approval=requires_approval,
        thresholds=data.thresholds.model_dump(),
    )
    deployment.state = DeploymentState.VERIFYING.value
    session.add(rollout)
    session.flush()
    _record_rollout_event(
        session,
        identity,
        rollout,
        action="started",
        from_state=None,
        reason="Progressive delivery started for the verified candidate.",
        details={
            "strategy": rollout.strategy,
            "traffic_weight": rollout.traffic_weight,
            "thresholds": rollout.thresholds,
        },
    )
    audit(
        session,
        identity,
        "rollout.started",
        rollout,
        {"deployment_id": deployment.id, "strategy": rollout.strategy},
    )
    session.commit()
    session.refresh(rollout)
    return rollout


def list_rollout_analyses(
    session: Session, identity: RequestIdentity, rollout_id: str
) -> list[RolloutAnalysis]:
    get_progressive_rollout(session, identity, rollout_id)
    return list(
        session.scalars(
            select(RolloutAnalysis)
            .where(
                RolloutAnalysis.rollout_id == rollout_id,
                RolloutAnalysis.tenant_id == identity.tenant_id,
            )
            .order_by(RolloutAnalysis.observed_at.asc())
        )
    )


def list_rollout_events(
    session: Session, identity: RequestIdentity, rollout_id: str
) -> list[RolloutEvent]:
    get_progressive_rollout(session, identity, rollout_id)
    return list(
        session.scalars(
            select(RolloutEvent)
            .where(
                RolloutEvent.rollout_id == rollout_id,
                RolloutEvent.tenant_id == identity.tenant_id,
            )
            .order_by(RolloutEvent.occurred_at.asc())
        )
    )


def record_rollout_analysis(
    session: Session,
    identity: RequestIdentity,
    rollout_id: str,
    data: RolloutAnalysisCreate,
) -> ProgressiveRollout:
    rollout = get_rollout_for_change(session, identity, rollout_id)
    if rollout.state != ProgressiveRolloutState.PROGRESSING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "rollout_not_progressing",
                "message": "Metric analysis is accepted only while a rollout is progressing.",
            },
        )
    thresholds = rollout.thresholds
    failed_checks = []
    if data.error_rate_percent > thresholds["max_error_rate_percent"]:
        failed_checks.append("error_rate")
    if data.p95_latency_ms > thresholds["max_p95_latency_ms"]:
        failed_checks.append("p95_latency")
    if data.availability_percent < thresholds["min_availability_percent"]:
        failed_checks.append("availability")
    if data.sample_count < thresholds["min_sample_count"]:
        failed_checks.append("sample_count")
    passed = not failed_checks
    analysis = RolloutAnalysis(
        tenant_id=identity.tenant_id,
        rollout_id=rollout.id,
        source=data.source,
        error_rate_percent=data.error_rate_percent,
        p95_latency_ms=data.p95_latency_ms,
        availability_percent=data.availability_percent,
        sample_count=data.sample_count,
        passed=passed,
        failed_checks=failed_checks,
    )
    session.add(analysis)
    deployment = get_deployment(session, identity, rollout.deployment_id)
    previous_state = rollout.state
    if not passed:
        rollout.state = ProgressiveRolloutState.ABORTED.value
        rollout.current_step = "stable_restored"
        rollout.traffic_weight = 0
        rollout.last_decision = "abort"
        rollout.decision_reason = "Runtime thresholds failed: " + ", ".join(failed_checks)
        rollout.finished_at = now()
        deployment.state = DeploymentState.DEGRADED.value
        deployment.health_status = DeploymentHealthStatus.DEGRADED.value
    elif rollout.requires_approval:
        rollout.state = ProgressiveRolloutState.AWAITING_APPROVAL.value
        rollout.current_step = "manual_approval"
        rollout.traffic_weight = 50 if rollout.strategy == "canary" else 0
        rollout.last_decision = "pause"
        rollout.decision_reason = "Runtime thresholds passed; manual approval is required."
    else:
        rollout.state = ProgressiveRolloutState.PROMOTED.value
        rollout.current_step = "completed"
        rollout.traffic_weight = 100
        rollout.last_decision = "promote"
        rollout.decision_reason = "All runtime thresholds passed."
        rollout.finished_at = now()
        deployment.state = DeploymentState.HEALTHY.value
        deployment.health_status = DeploymentHealthStatus.HEALTHY.value
    rollout.updated_at = now()
    session.flush()
    _record_rollout_event(
        session,
        identity,
        rollout,
        action="analysis_passed" if passed else "analysis_failed",
        from_state=previous_state,
        reason=rollout.decision_reason,
        details={
            "analysis_id": analysis.id,
            "failed_checks": failed_checks,
            "traffic_weight": rollout.traffic_weight,
        },
    )
    audit(
        session,
        identity,
        "rollout.analyzed",
        rollout,
        {"passed": passed, "failed_checks": failed_checks, "source": data.source},
    )
    session.commit()
    session.refresh(rollout)
    return rollout


def approve_progressive_rollout(
    session: Session,
    identity: RequestIdentity,
    rollout_id: str,
    reason: str,
) -> ProgressiveRollout:
    rollout = get_progressive_rollout(session, identity, rollout_id)
    if rollout.state != ProgressiveRolloutState.AWAITING_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "rollout_not_awaiting_approval",
                "message": "Only a rollout awaiting approval can be promoted manually.",
            },
        )
    deployment = get_deployment(session, identity, rollout.deployment_id)
    release = get_release(session, identity, deployment.release_id)
    if release.created_by == identity.actor_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "separation_of_duties_required",
                "message": "The release creator cannot approve its production promotion.",
            },
        )
    previous_state = rollout.state
    rollout.state = ProgressiveRolloutState.PROMOTED.value
    rollout.current_step = "completed"
    rollout.traffic_weight = 100
    rollout.approved_by = identity.actor_id
    rollout.last_decision = "promote"
    rollout.decision_reason = reason
    rollout.updated_at = now()
    rollout.finished_at = now()
    deployment.state = DeploymentState.HEALTHY.value
    deployment.health_status = DeploymentHealthStatus.HEALTHY.value
    _record_rollout_event(
        session,
        identity,
        rollout,
        action="approved",
        from_state=previous_state,
        reason=reason,
        details={"traffic_weight": 100},
    )
    audit(session, identity, "rollout.approved", rollout, {"approved_by": identity.actor_id})
    session.commit()
    session.refresh(rollout)
    return rollout


def act_on_progressive_rollout(
    session: Session,
    identity: RequestIdentity,
    rollout_id: str,
    data: RolloutActionCreate,
) -> ProgressiveRollout:
    rollout = get_rollout_for_change(session, identity, rollout_id)
    allowed: dict[str, tuple[set[str], str]] = {
        "pause": (
            {ProgressiveRolloutState.PROGRESSING.value},
            ProgressiveRolloutState.PAUSED.value,
        ),
        "resume": (
            {ProgressiveRolloutState.PAUSED.value},
            ProgressiveRolloutState.PROGRESSING.value,
        ),
        "abort": (
            {
                ProgressiveRolloutState.PROGRESSING.value,
                ProgressiveRolloutState.PAUSED.value,
                ProgressiveRolloutState.AWAITING_APPROVAL.value,
            },
            ProgressiveRolloutState.ABORTED.value,
        ),
        "rollback": (
            {
                ProgressiveRolloutState.PROMOTED.value,
                ProgressiveRolloutState.ABORTED.value,
            },
            ProgressiveRolloutState.ROLLED_BACK.value,
        ),
    }
    sources, target = allowed[data.action]
    if rollout.state not in sources:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "invalid_rollout_transition",
                "message": f"Cannot {data.action} a rollout in state {rollout.state}.",
            },
        )
    previous_state = rollout.state
    rollout.state = target
    rollout.current_step = {
        "pause": "operator_pause",
        "resume": "runtime_analysis",
        "abort": "stable_restored",
        "rollback": "stable_restored",
    }[data.action]
    if data.action in {"abort", "rollback"}:
        rollout.traffic_weight = 0
        rollout.last_decision = data.action
        rollout.finished_at = now()
    rollout.decision_reason = data.reason
    rollout.updated_at = now()
    deployment = get_deployment(session, identity, rollout.deployment_id)
    if data.action == "rollback":
        deployment.state = DeploymentState.ROLLED_BACK.value
        deployment.health_status = DeploymentHealthStatus.HEALTHY.value
        deployment.observed_digest = rollout.stable_digest
    elif data.action == "abort":
        deployment.state = DeploymentState.DEGRADED.value
        deployment.health_status = DeploymentHealthStatus.DEGRADED.value
    _record_rollout_event(
        session,
        identity,
        rollout,
        action=data.action,
        from_state=previous_state,
        reason=data.reason,
        details={"traffic_weight": rollout.traffic_weight},
    )
    audit(session, identity, f"rollout.{data.action}", rollout)
    session.commit()
    session.refresh(rollout)
    return rollout


def evaluate_release(
    session: Session, identity: RequestIdentity, release_id: str, *, authorize: bool = True
) -> Decision:
    # The job runner passes authorize=False: the request that queued the job was authorized,
    # and the runner does not know the enqueuing actor's real role.
    release = (
        get_release_for_change(session, identity, release_id)
        if authorize
        else get_release(session, identity, release_id)
    )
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
    workload = get_workload(session, identity, release.workload_id)
    outcome, evaluated_rules = evaluate(evidence, release.artifact_digest, workload)
    summary = {
        "approved": "All mandatory release-safety gates passed.",
        "warning": "Mandatory gates passed, but reviewable warnings remain.",
        "blocked": "One or more mandatory release-safety gates failed.",
    }[outcome.value]
    decision = Decision(
        tenant_id=identity.tenant_id,
        release_id=release.id,
        evidence_revision=release.evidence_revision,
        policy_version=policy_version(workload),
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
