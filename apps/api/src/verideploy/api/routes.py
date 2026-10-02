import json
from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Header,
    HTTPException,
    Query,
    Response,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity, require_roles
from verideploy.config import get_settings
from verideploy.database import get_session
from verideploy.domain import (
    compliance,
    delegation,
    governance,
    mfa,
    monitoring,
    queries,
    service,
    system,
    teams,
)
from verideploy.domain.enums import Role
from verideploy.domain.models import (
    Decision,
    Deployment,
    Evidence,
    ProgressiveRollout,
    RuleResult,
)
from verideploy.jobs import run_evaluation_job
from verideploy.schemas import (
    AuditChainRead,
    AuditEventRead,
    AuditStatsRead,
    BackgroundJobRead,
    CatalogProjectRead,
    ComplianceFramework,
    ComplianceReportRead,
    DecisionRead,
    DeploymentCreate,
    DeploymentDetail,
    DeploymentRead,
    DeploymentVerificationCreate,
    DeploymentVerificationRead,
    DirectoryUserRead,
    EvidenceBundleRead,
    EvidenceCreate,
    EvidenceRead,
    IdentityRead,
    InboxItemRead,
    LegalHoldUpdate,
    LoginRequest,
    LoginResponse,
    McpTokenRead,
    MetricBatchCreate,
    MetricIngestRead,
    MfaChallengeRead,
    MfaCodeRequest,
    MfaDisableRequest,
    MfaEnableRead,
    MfaSetupRead,
    MfaStatusRead,
    MfaVerifyRequest,
    MonitorAlertRead,
    MonitoringWindow,
    MonitorTargetRead,
    MonitorTargetUpdate,
    OrganizationCreate,
    OrganizationRead,
    OrganizationUpdate,
    PasswordChange,
    ProgressiveRolloutCreate,
    ProgressiveRolloutDetail,
    ProgressiveRolloutRead,
    ProjectCreate,
    ProjectOwnerUpdate,
    ProjectRead,
    ProvenanceReportCreate,
    ReleaseCreate,
    ReleaseDetail,
    ReleaseListItem,
    ReleaseRead,
    ReleaseStatsRead,
    RetentionApplyRead,
    RetentionPreviewRead,
    RolloutActionCreate,
    RolloutAnalysisCreate,
    RolloutAnalysisRead,
    RolloutApprovalCreate,
    RolloutEventRead,
    RuleResultRead,
    SBOMReportCreate,
    SecretReportCreate,
    ServiceHealthRead,
    ServiceMonitoringDetail,
    SignatureReportCreate,
    SystemStatusRead,
    TeamCreate,
    TeamDetail,
    TeamMemberCreate,
    TeamMemberRead,
    TeamMemberUpdate,
    TeamRead,
    TenantControlsRead,
    TenantControlsUpdate,
    TenantCreate,
    TenantRead,
    TokenExchangeRead,
    TokenExchangeRequest,
    UserCreate,
    UserRead,
    UserUpdate,
    VulnerabilityReportCreate,
    WorkloadCreate,
    WorkloadRead,
)

router = APIRouter(prefix="/api/v1")
DB = Annotated[Session, Depends(get_session)]
ReaderIdentity = Annotated[
    RequestIdentity,
    Depends(require_roles(*Role)),
]
RegistryWriterIdentity = Annotated[
    RequestIdentity,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.TENANT_ADMIN, Role.DEVELOPER)),
]
ReleaseWriterIdentity = Annotated[
    RequestIdentity,
    Depends(
        require_roles(Role.PLATFORM_ADMIN, Role.TENANT_ADMIN, Role.DEVELOPER, Role.CI_IDENTITY)
    ),
]
EvaluatorIdentity = Annotated[
    RequestIdentity,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.TENANT_ADMIN, Role.DEVELOPER, Role.APPROVER)),
]
DeploymentWriterIdentity = Annotated[
    RequestIdentity,
    Depends(
        require_roles(Role.PLATFORM_ADMIN, Role.TENANT_ADMIN, Role.DEVELOPER, Role.CI_IDENTITY)
    ),
]
RolloutApproverIdentity = Annotated[
    RequestIdentity,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.TENANT_ADMIN, Role.APPROVER)),
]
TenantAdminIdentity = Annotated[
    RequestIdentity,
    Depends(require_roles(Role.PLATFORM_ADMIN, Role.TENANT_ADMIN)),
]
PlatformAdminIdentity = Annotated[
    RequestIdentity,
    Depends(require_roles(Role.PLATFORM_ADMIN)),
]


@router.post("/auth/login", response_model=LoginResponse | MfaChallengeRead)
def login(data: LoginRequest, session: DB):
    """Exchange a tenant slug, email and password for a session, or for a two-step challenge."""
    return service.authenticate(session, data)


@router.post("/auth/mfa/verify", response_model=LoginResponse)
def verify_mfa(data: MfaVerifyRequest, session: DB):
    """Complete a two-step sign-in with an app code or a recovery code (ADR 0033)."""
    return mfa.complete_sign_in(session, data.mfa_token, data.code)


@router.get("/auth/mfa", response_model=MfaStatusRead)
def mfa_status(session: DB, identity: ReaderIdentity):
    return mfa.status_of(session, identity)


@router.post("/auth/mfa/setup", response_model=MfaSetupRead)
def mfa_setup(session: DB, identity: ReaderIdentity):
    """A new secret to add to an authenticator app; nothing changes until a code confirms it."""
    return mfa.start_setup(session, identity)


@router.post("/auth/mfa/enable", response_model=MfaEnableRead)
def mfa_enable(data: MfaCodeRequest, session: DB, identity: ReaderIdentity):
    """Confirm the app with one code; returns recovery codes, once, and a two-step session."""
    return mfa.enable(session, identity, data.code)


@router.post("/auth/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
def mfa_disable(data: MfaDisableRequest, session: DB, identity: ReaderIdentity):
    mfa.disable(session, identity, data.password, data.code)


@router.post("/auth/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, session: DB, identity: ReaderIdentity):
    """Change the signed-in user's password. Existing tokens stay valid until they expire."""
    service.change_password(session, identity, data)


@router.post("/auth/mcp-token", response_model=McpTokenRead)
def mcp_token(session: DB, identity: ReaderIdentity):
    """A short-lived, read-scoped token for the MCP server; the API itself refuses it."""
    return delegation.issue_mcp_token(session, identity)


@router.post("/auth/token-exchange", response_model=TokenExchangeRead)
def token_exchange(data: TokenExchangeRequest, session: DB):
    """RFC 8693 exchange: the MCP server trades a user's MCP token for a read-only API token."""
    return delegation.exchange_token(
        session,
        subject_token=data.subject_token,
        client_id=data.client_id,
        client_secret=data.client_secret,
        requested_scope=data.scope,
    )


@router.get("/auth/me", response_model=IdentityRead)
def current_identity(identity: ReaderIdentity):
    return IdentityRead(
        tenant_id=identity.tenant_id, actor_id=identity.actor_id, role=identity.role
    )


@router.get("/users", response_model=list[UserRead])
def list_users(session: DB, identity: TenantAdminIdentity):
    return service.list_users(session, identity)


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, session: DB, identity: TenantAdminIdentity):
    return service.create_user(session, identity, data)


@router.get("/users/directory", response_model=list[DirectoryUserRead])
def user_directory(session: DB, identity: ReaderIdentity):
    """Names and roles of the organization's members, without admin-only account details."""
    return service.list_users(session, identity)


@router.post("/users/{user_id}/mfa/reset", response_model=UserRead)
def reset_member_mfa(user_id: str, session: DB, identity: TenantAdminIdentity):
    """Clear a member's two-step sign-in so they can set it up again (lost phone)."""
    return mfa.reset_for_member(session, identity, user_id)


@router.patch("/users/{user_id}", response_model=UserRead)
def update_user(user_id: str, data: UserUpdate, session: DB, identity: TenantAdminIdentity):
    """Change a member's role or deactivate them. Deactivation takes effect immediately."""
    return service.update_user(session, identity, user_id, data)


@router.get("/teams", response_model=list[TeamRead])
def list_teams(session: DB, identity: ReaderIdentity):
    return teams.list_teams(session, identity)


@router.post("/teams", response_model=TeamRead, status_code=status.HTTP_201_CREATED)
def create_team(data: TeamCreate, session: DB, identity: TenantAdminIdentity):
    return teams.create_team(session, identity, data)


@router.get("/teams/{team_id}", response_model=TeamDetail)
def team_detail(team_id: str, session: DB, identity: ReaderIdentity):
    return teams.get_team_detail(session, identity, team_id)


# Membership routes admit any role; admins and the team's maintainers pass the inner check.
@router.post("/teams/{team_id}/members", response_model=list[TeamMemberRead])
def add_team_member(team_id: str, data: TeamMemberCreate, session: DB, identity: ReaderIdentity):
    return teams.add_team_member(session, identity, team_id, data)


@router.patch("/teams/{team_id}/members/{user_id}", response_model=list[TeamMemberRead])
def update_team_member(
    team_id: str, user_id: str, data: TeamMemberUpdate, session: DB, identity: ReaderIdentity
):
    return teams.update_team_member(session, identity, team_id, user_id, data)


@router.delete("/teams/{team_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_team_member(team_id: str, user_id: str, session: DB, identity: ReaderIdentity):
    teams.remove_team_member(session, identity, team_id, user_id)


@router.get("/organizations", response_model=list[OrganizationRead])
def list_organizations(session: DB, _: PlatformAdminIdentity):
    return service.list_organizations(session)


@router.post("/organizations", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
def create_organization(data: OrganizationCreate, session: DB, identity: PlatformAdminIdentity):
    """Create an organization and its first admin. Only platform admins may do this."""
    return service.create_organization(session, identity, data)


@router.patch("/organizations/{organization_id}", response_model=OrganizationRead)
def update_organization(
    organization_id: str, data: OrganizationUpdate, session: DB, identity: PlatformAdminIdentity
):
    """Suspend or reactivate an organization. Suspension blocks sign-in and every API call."""
    return service.update_organization_status(session, identity, organization_id, data)


@router.post("/tenants", response_model=TenantRead, status_code=status.HTTP_201_CREATED)
def create_tenant(data: TenantCreate, session: DB, _: PlatformAdminIdentity):
    """Create a bare tenant without members; kept for scripts. Platform admins only."""
    return service.create_tenant(session, data)


@router.get("/tenant-controls", response_model=TenantControlsRead)
def tenant_controls(session: DB, identity: ReaderIdentity):
    return service.get_tenant_controls(session, identity)


@router.patch("/tenant-controls", response_model=TenantControlsRead)
def update_tenant_controls(
    data: TenantControlsUpdate,
    session: DB,
    identity: TenantAdminIdentity,
):
    return service.update_tenant_controls(session, identity, data)


@router.get("/retention-preview", response_model=RetentionPreviewRead)
def retention_preview(session: DB, identity: ReaderIdentity):
    return governance.preview_retention(session, identity)


@router.post("/retention/apply", response_model=RetentionApplyRead)
def apply_retention(session: DB, identity: TenantAdminIdentity):
    """Remove raw reports from evidence past retention, except releases on legal hold."""
    return governance.apply_retention(session, identity)


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, session: DB, identity: RegistryWriterIdentity):
    return service.create_project(session, identity, data)


@router.get("/projects", response_model=list[CatalogProjectRead])
def project_catalog(session: DB, identity: ReaderIdentity):
    """List every project with its owning team, workloads and latest releases."""
    return teams.list_catalog(session, identity)


@router.patch("/projects/{project_id}", response_model=ProjectRead)
def update_project_owner(
    project_id: str, data: ProjectOwnerUpdate, session: DB, identity: TenantAdminIdentity
):
    return teams.update_project_owner(session, identity, project_id, data)


@router.post("/workloads", response_model=WorkloadRead, status_code=status.HTTP_201_CREATED)
def create_workload(data: WorkloadCreate, session: DB, identity: RegistryWriterIdentity):
    return service.create_workload(session, identity, data)


@router.get("/workloads", response_model=list[WorkloadRead])
def workloads(session: DB, identity: ReaderIdentity):
    return service.list_workloads(session, identity)


@router.get("/workloads/{workload_id}", response_model=WorkloadRead)
def workload_detail(workload_id: str, session: DB, identity: ReaderIdentity):
    return service.get_workload(session, identity, workload_id)


@router.post("/releases", response_model=ReleaseRead, status_code=status.HTTP_201_CREATED)
def create_release(
    data: ReleaseCreate,
    session: DB,
    identity: ReleaseWriterIdentity,
    response: Response,
    idempotency_key: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=8,
            max_length=128,
            pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]+$",
        ),
    ],
):
    release, replayed = service.create_release(session, identity, data, idempotency_key)
    response.headers["Idempotency-Replayed"] = str(replayed).lower()
    return release


@router.post("/releases/{release_id}/evidence", response_model=EvidenceRead)
def add_evidence(
    release_id: str, data: EvidenceCreate, session: DB, identity: ReleaseWriterIdentity
):
    return service.add_evidence(session, identity, release_id, data)


@router.post("/releases/{release_id}/evidence/sbom", response_model=EvidenceRead)
def add_sbom_report(
    release_id: str, data: SBOMReportCreate, session: DB, identity: ReleaseWriterIdentity
):
    return service.add_sbom_report(session, identity, release_id, data)


@router.post("/releases/{release_id}/evidence/vulnerabilities", response_model=EvidenceRead)
def add_vulnerability_report(
    release_id: str,
    data: VulnerabilityReportCreate,
    session: DB,
    identity: ReleaseWriterIdentity,
):
    return service.add_vulnerability_report(session, identity, release_id, data)


@router.post("/releases/{release_id}/evidence/secrets", response_model=EvidenceRead)
def add_secret_report(
    release_id: str, data: SecretReportCreate, session: DB, identity: ReleaseWriterIdentity
):
    return service.add_secret_report(session, identity, release_id, data)


@router.post("/releases/{release_id}/evidence/signature", response_model=EvidenceRead)
def add_signature_report(
    release_id: str, data: SignatureReportCreate, session: DB, identity: ReleaseWriterIdentity
):
    return service.add_signature_report(session, identity, release_id, data)


@router.post("/releases/{release_id}/evidence/provenance", response_model=EvidenceRead)
def add_provenance_report(
    release_id: str, data: ProvenanceReportCreate, session: DB, identity: ReleaseWriterIdentity
):
    return service.add_provenance_report(session, identity, release_id, data)


def decision_read(session: Session, decision: Decision) -> DecisionRead:
    rules = list(session.scalars(select(RuleResult).where(RuleResult.decision_id == decision.id)))
    return DecisionRead(
        **DecisionRead.model_validate(decision).model_dump(exclude={"rule_results"}),
        rule_results=[RuleResultRead.model_validate(rule) for rule in rules],
    )


@router.post("/releases/{release_id}/evaluate", response_model=DecisionRead)
def evaluate_release(release_id: str, session: DB, identity: EvaluatorIdentity):
    return decision_read(session, service.evaluate_release(session, identity, release_id))


@router.post(
    "/releases/{release_id}/evaluation-jobs",
    response_model=BackgroundJobRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def enqueue_evaluation(
    release_id: str,
    background_tasks: BackgroundTasks,
    session: DB,
    identity: EvaluatorIdentity,
):
    job = service.enqueue_evaluation(session, identity, release_id)
    # With a separate worker the API only records the job; otherwise it runs it right after
    # the response. Either way the claim is atomic, so a job never runs twice at once.
    if get_settings().job_dispatch != "worker":
        background_tasks.add_task(run_evaluation_job, job.id)
    return job


@router.get("/jobs/{job_id}", response_model=BackgroundJobRead)
def background_job(job_id: str, session: DB, identity: ReaderIdentity):
    return service.get_background_job(session, identity, job_id)


ReleaseStateFilter = Literal[
    "approved", "warning", "blocked", "pending", "evidence_pending", "evaluating"
]
PageLimit = Annotated[int, Query(ge=1, le=queries.MAX_PAGE)]
PageOffset = Annotated[int, Query(ge=0)]
SearchText = Annotated[str | None, Query(max_length=120)]


@router.get("/releases", response_model=list[ReleaseListItem])
def releases(
    session: DB,
    identity: ReaderIdentity,
    response: Response,
    state: ReleaseStateFilter | None = None,
    team_id: Annotated[str | None, Query(description="A team ID, or 'shared'")] = None,
    workload_id: str | None = None,
    q: SearchText = None,
    sort: Literal["newest", "oldest", "status", "author"] = "newest",
    limit: PageLimit = 100,
    offset: PageOffset = 0,
):
    """One page of releases with their service and team; X-Total-Count holds the total."""
    items, total = queries.list_releases(
        session,
        identity,
        state=state,
        team_id=team_id,
        workload_id=workload_id,
        query=q,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/releases/stats", response_model=ReleaseStatsRead)
def release_stats(
    session: DB,
    identity: ReaderIdentity,
    team_id: str | None = None,
    workload_id: str | None = None,
    q: SearchText = None,
):
    """Release counts per status tab, under the same filters as the list."""
    return queries.release_stats(
        session, identity, team_id=team_id, workload_id=workload_id, query=q
    )


@router.get("/releases/{release_id}", response_model=ReleaseDetail)
def release_detail(release_id: str, session: DB, identity: ReaderIdentity):
    release = service.get_release(session, identity, release_id)
    workload = service.get_workload(session, identity, release.workload_id)
    evidence = list(
        session.scalars(
            select(Evidence).where(
                Evidence.release_id == release.id,
                Evidence.tenant_id == identity.tenant_id,
            )
        )
    )
    decisions = list(
        session.scalars(
            select(Decision).where(
                Decision.release_id == release.id,
                Decision.tenant_id == identity.tenant_id,
            )
        )
    )
    deployments = list(
        session.scalars(
            select(Deployment)
            .where(
                Deployment.release_id == release.id,
                Deployment.tenant_id == identity.tenant_id,
            )
            .order_by(Deployment.created_at.desc())
        )
    )
    deployment_ids = [item.id for item in deployments]
    rollouts = (
        list(
            session.scalars(
                select(ProgressiveRollout)
                .where(
                    ProgressiveRollout.deployment_id.in_(deployment_ids),
                    ProgressiveRollout.tenant_id == identity.tenant_id,
                )
                .order_by(ProgressiveRollout.created_at.desc())
            )
        )
        if deployment_ids
        else []
    )
    return ReleaseDetail(
        **ReleaseRead.model_validate(release).model_dump(),
        legal_hold=release.legal_hold,
        legal_hold_reason=release.legal_hold_reason,
        legal_hold_by=release.legal_hold_by,
        legal_hold_at=release.legal_hold_at,
        workload=WorkloadRead.model_validate(workload),
        evidence=[EvidenceRead.model_validate(item) for item in evidence],
        decisions=[decision_read(session, item) for item in decisions],
        deployments=[DeploymentRead.model_validate(item) for item in deployments],
        rollouts=[ProgressiveRolloutRead.model_validate(item) for item in rollouts],
    )


def deployment_detail_read(
    session: Session, identity: RequestIdentity, deployment: Deployment
) -> DeploymentDetail:
    return DeploymentDetail(
        **DeploymentRead.model_validate(deployment).model_dump(),
        verifications=[
            DeploymentVerificationRead.model_validate(item)
            for item in service.list_deployment_verifications(session, identity, deployment.id)
        ],
    )


@router.post(
    "/releases/{release_id}/deployments",
    response_model=DeploymentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_deployment(
    release_id: str,
    data: DeploymentCreate,
    session: DB,
    identity: DeploymentWriterIdentity,
):
    return service.create_deployment(session, identity, release_id, data)


@router.post("/deployments/{deployment_id}/sync", response_model=DeploymentRead)
def sync_deployment(deployment_id: str, session: DB, identity: DeploymentWriterIdentity):
    return service.sync_deployment(session, identity, deployment_id)


@router.post("/deployments/{deployment_id}/verify", response_model=DeploymentDetail)
def verify_deployment(
    deployment_id: str,
    data: DeploymentVerificationCreate,
    session: DB,
    identity: DeploymentWriterIdentity,
):
    deployment = service.verify_deployment(session, identity, deployment_id, data)
    return deployment_detail_read(session, identity, deployment)


@router.get("/deployments/{deployment_id}", response_model=DeploymentDetail)
def deployment_detail(deployment_id: str, session: DB, identity: ReaderIdentity):
    deployment = service.get_deployment(session, identity, deployment_id)
    return deployment_detail_read(session, identity, deployment)


@router.get(
    "/deployments/{deployment_id}/verifications",
    response_model=list[DeploymentVerificationRead],
)
def deployment_verifications(deployment_id: str, session: DB, identity: ReaderIdentity):
    return [
        DeploymentVerificationRead.model_validate(item)
        for item in service.list_deployment_verifications(session, identity, deployment_id)
    ]


def progressive_rollout_detail_read(
    session: Session, identity: RequestIdentity, rollout: ProgressiveRollout
) -> ProgressiveRolloutDetail:
    return ProgressiveRolloutDetail(
        **ProgressiveRolloutRead.model_validate(rollout).model_dump(),
        analyses=[
            RolloutAnalysisRead.model_validate(item)
            for item in service.list_rollout_analyses(session, identity, rollout.id)
        ],
        events=[
            RolloutEventRead.model_validate(item)
            for item in service.list_rollout_events(session, identity, rollout.id)
        ],
    )


@router.post(
    "/deployments/{deployment_id}/rollouts",
    response_model=ProgressiveRolloutRead,
    status_code=status.HTTP_201_CREATED,
)
def create_progressive_rollout(
    deployment_id: str,
    data: ProgressiveRolloutCreate,
    session: DB,
    identity: DeploymentWriterIdentity,
):
    return service.create_progressive_rollout(session, identity, deployment_id, data)


@router.get("/rollouts/{rollout_id}", response_model=ProgressiveRolloutDetail)
def progressive_rollout_detail(rollout_id: str, session: DB, identity: ReaderIdentity):
    rollout = service.get_progressive_rollout(session, identity, rollout_id)
    return progressive_rollout_detail_read(session, identity, rollout)


@router.post("/rollouts/{rollout_id}/analyses", response_model=ProgressiveRolloutDetail)
def analyze_progressive_rollout(
    rollout_id: str,
    data: RolloutAnalysisCreate,
    session: DB,
    identity: DeploymentWriterIdentity,
):
    rollout = service.record_rollout_analysis(session, identity, rollout_id, data)
    return progressive_rollout_detail_read(session, identity, rollout)


@router.post("/rollouts/{rollout_id}/actions", response_model=ProgressiveRolloutDetail)
def act_on_progressive_rollout(
    rollout_id: str,
    data: RolloutActionCreate,
    session: DB,
    identity: DeploymentWriterIdentity,
):
    rollout = service.act_on_progressive_rollout(session, identity, rollout_id, data)
    return progressive_rollout_detail_read(session, identity, rollout)


@router.post("/rollouts/{rollout_id}/approve", response_model=ProgressiveRolloutDetail)
def approve_progressive_rollout(
    rollout_id: str,
    data: RolloutApprovalCreate,
    session: DB,
    identity: RolloutApproverIdentity,
):
    rollout = service.approve_progressive_rollout(session, identity, rollout_id, data.reason)
    return progressive_rollout_detail_read(session, identity, rollout)


@router.get("/releases/{release_id}/evidence-bundle", response_model=EvidenceBundleRead)
def evidence_bundle(release_id: str, session: DB, identity: ReaderIdentity):
    release = service.get_release(session, identity, release_id)
    evidence = list(
        session.scalars(
            select(Evidence)
            .where(
                Evidence.release_id == release.id,
                Evidence.tenant_id == identity.tenant_id,
            )
            .order_by(Evidence.kind)
        )
    )
    decision = session.scalar(
        select(Decision)
        .where(
            Decision.release_id == release.id,
            Decision.tenant_id == identity.tenant_id,
            Decision.evidence_revision == release.evidence_revision,
        )
        .order_by(Decision.decided_at.desc())
    )
    if decision is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "evidence_bundle_not_ready",
                "message": "Evaluate the current evidence revision before exporting its bundle.",
            },
        )
    release_data = ReleaseRead.model_validate(release)
    evidence_data = [EvidenceRead.model_validate(item) for item in evidence]
    decision_data = decision_read(session, decision)
    decision_data.rule_results.sort(key=lambda rule: rule.rule_id)
    canonical = {
        "bundle_version": "1",
        "release": release_data.model_dump(mode="json"),
        "evidence": [item.model_dump(mode="json") for item in evidence_data],
        "decision": decision_data.model_dump(mode="json"),
    }
    bundle_hash = sha256(
        json.dumps(canonical, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
    return EvidenceBundleRead(**canonical, bundle_hash=bundle_hash)


# ---------- Service monitoring (ADR 0026) ----------


@router.get("/monitoring/services", response_model=list[ServiceHealthRead])
def monitored_services(session: DB, identity: ReaderIdentity):
    """Every monitored service with its health status and last-hour summary."""
    return monitoring.list_service_health(session, identity)


@router.post("/monitoring/runtime-lab", response_model=list[ServiceHealthRead])
def monitor_runtime_lab(session: DB, identity: TenantAdminIdentity):
    """Register the local API, agent and MCP processes as monitored services."""
    return monitoring.register_runtime_lab(session, identity)


@router.get("/monitoring/alerts", response_model=list[MonitorAlertRead])
def monitoring_alerts(
    session: DB,
    identity: ReaderIdentity,
    state: Literal["active", "open", "acknowledged", "resolved"] | None = None,
):
    return monitoring.list_alerts(session, identity, state)


@router.post("/monitoring/alerts/{alert_id}/acknowledge", response_model=MonitorAlertRead)
def acknowledge_alert(alert_id: str, session: DB, identity: EvaluatorIdentity):
    return monitoring.acknowledge_alert(session, identity, alert_id)


@router.get("/workloads/{workload_id}/monitoring", response_model=ServiceMonitoringDetail)
def workload_monitoring(
    workload_id: str, session: DB, identity: ReaderIdentity, window: MonitoringWindow = "1h"
):
    return monitoring.get_service_monitoring(session, identity, workload_id, window)


@router.put("/workloads/{workload_id}/monitor", response_model=MonitorTargetRead)
def configure_monitoring(
    workload_id: str, data: MonitorTargetUpdate, session: DB, identity: RegistryWriterIdentity
):
    """Set health and metrics URLs and service-level objectives for one workload."""
    return monitoring.configure_target(session, identity, workload_id, data)


@router.post("/workloads/{workload_id}/metrics", response_model=MetricIngestRead)
def push_metrics(
    workload_id: str, data: MetricBatchCreate, session: DB, identity: ReleaseWriterIdentity
):
    """Accept pushed telemetry intervals and evaluate the workload's objectives."""
    return monitoring.ingest_metrics(session, identity, workload_id, data)


# ---------- Audit trail and inbox (roadmap phase B) ----------


@router.get("/audit-events", response_model=list[AuditEventRead])
def audit_events(
    session: DB,
    identity: ReaderIdentity,
    response: Response,
    outcome: Literal["success", "failure"] | None = None,
    q: SearchText = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    actor: Annotated[str | None, Query(max_length=120)] = None,
    since: datetime | None = None,
    order: Literal["newest", "oldest"] = "newest",
    limit: PageLimit = 100,
    offset: PageOffset = 0,
):
    """One page of the audit trail; X-Total-Count holds the filtered total."""
    events, total = queries.list_audit_events(
        session,
        identity,
        outcome=outcome,
        query=q,
        action=action,
        actor=actor,
        since=since,
        order=order,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return events


@router.get("/audit-events/stats", response_model=AuditStatsRead)
def audit_event_stats(
    session: DB,
    identity: ReaderIdentity,
    q: SearchText = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    actor: Annotated[str | None, Query(max_length=120)] = None,
    since: datetime | None = None,
):
    return queries.audit_stats(session, identity, query=q, action=action, actor=actor, since=since)


@router.get("/inbox", response_model=list[InboxItemRead])
def inbox(session: DB, identity: ReaderIdentity):
    """Rollouts awaiting approval, releases with warnings and recommended rollbacks."""
    return queries.inbox(session, identity)


# ---------- Audit integrity, legal holds and compliance (ADR 0028) ----------


@router.get("/audit-events/verify", response_model=AuditChainRead)
def verify_audit_chain(session: DB, identity: ReaderIdentity):
    """Seal pending events and recompute the organization's whole audit hash chain."""
    return governance.verify_chain(session, identity)


@router.get("/audit-events/export")
def export_audit_events(
    session: DB,
    identity: ReaderIdentity,
    format: Literal["json", "csv"] = "json",
    outcome: Literal["success", "failure"] | None = None,
    q: SearchText = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    actor: Annotated[str | None, Query(max_length=120)] = None,
    since: datetime | None = None,
):
    """Download the audit trail with its chain hashes, oldest first."""
    content, media_type, filename = governance.export_audit(
        session,
        identity,
        export_format=format,
        filters={"outcome": outcome, "q": q, "action": action, "actor": actor, "since": since},
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.put("/releases/{release_id}/legal-hold", response_model=ReleaseDetail)
def set_legal_hold(
    release_id: str, data: LegalHoldUpdate, session: DB, identity: TenantAdminIdentity
):
    """Place or release a legal hold, which exempts the release's evidence from retention."""
    governance.set_legal_hold(session, identity, release_id, data.hold, data.reason)
    return release_detail(release_id, session, identity)


@router.get("/compliance/report", response_model=ComplianceReportRead)
def compliance_report(
    session: DB,
    identity: ReaderIdentity,
    framework: ComplianceFramework = "nist-ssdf",
    team_id: str | None = None,
):
    """Indicative control status from each service's latest release decision."""
    return compliance.compliance_report(session, identity, framework, team_id)


@router.get("/system/status", response_model=SystemStatusRead)
def system_status(session: DB, _: PlatformAdminIdentity):
    """Queue depth, sealing lag, migration state and live processes. Super admins only."""
    return system.system_status(session)
