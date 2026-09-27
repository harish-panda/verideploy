import json
from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity, require_roles
from verideploy.database import get_session
from verideploy.domain import service
from verideploy.domain.enums import Role
from verideploy.domain.models import (
    AuditEvent,
    Decision,
    Deployment,
    Evidence,
    ProgressiveRollout,
    RuleResult,
)
from verideploy.jobs import run_evaluation_job
from verideploy.schemas import (
    AuditEventRead,
    BackgroundJobRead,
    DecisionRead,
    DeploymentCreate,
    DeploymentDetail,
    DeploymentRead,
    DeploymentVerificationCreate,
    DeploymentVerificationRead,
    EvidenceBundleRead,
    EvidenceCreate,
    EvidenceRead,
    IdentityRead,
    LoginRequest,
    LoginResponse,
    OrganizationCreate,
    OrganizationRead,
    PasswordChange,
    ProgressiveRolloutCreate,
    ProgressiveRolloutDetail,
    ProgressiveRolloutRead,
    ProjectCreate,
    ProjectRead,
    ProvenanceReportCreate,
    ReleaseCreate,
    ReleaseDetail,
    ReleaseRead,
    RetentionPreviewRead,
    RolloutActionCreate,
    RolloutAnalysisCreate,
    RolloutAnalysisRead,
    RolloutApprovalCreate,
    RolloutEventRead,
    RuleResultRead,
    SBOMReportCreate,
    SecretReportCreate,
    SignatureReportCreate,
    TenantControlsRead,
    TenantControlsUpdate,
    TenantCreate,
    TenantRead,
    UserCreate,
    UserRead,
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


@router.post("/auth/login", response_model=LoginResponse)
def login(data: LoginRequest, session: DB):
    """Exchange a tenant slug, email and password for a signed session token."""
    return service.authenticate(session, data)


@router.post("/auth/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, session: DB, identity: ReaderIdentity):
    """Change the signed-in user's password. Existing tokens stay valid until they expire."""
    service.change_password(session, identity, data)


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


@router.get("/organizations", response_model=list[OrganizationRead])
def list_organizations(session: DB, _: PlatformAdminIdentity):
    return service.list_organizations(session)


@router.post("/organizations", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
def create_organization(data: OrganizationCreate, session: DB, identity: PlatformAdminIdentity):
    """Create an organization and its first admin. Only platform admins may do this."""
    return service.create_organization(session, identity, data)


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
    return service.preview_retention(session, identity)


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, session: DB, identity: RegistryWriterIdentity):
    return service.create_project(session, identity, data)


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
    background_tasks.add_task(run_evaluation_job, job.id)
    return job


@router.get("/jobs/{job_id}", response_model=BackgroundJobRead)
def background_job(job_id: str, session: DB, identity: ReaderIdentity):
    return service.get_background_job(session, identity, job_id)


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


@router.get("/releases", response_model=list[ReleaseRead])
def releases(session: DB, identity: ReaderIdentity):
    return service.list_releases(session, identity)


@router.get("/audit-events", response_model=list[AuditEventRead])
def audit_events(session: DB, identity: ReaderIdentity):
    service.assert_tenant(session, identity)
    return list(
        session.scalars(
            select(AuditEvent)
            .where(AuditEvent.tenant_id == identity.tenant_id)
            .order_by(AuditEvent.occurred_at.desc())
        )
    )
