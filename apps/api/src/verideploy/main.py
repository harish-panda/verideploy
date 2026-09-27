import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from sqlalchemy import text

from verideploy.api.routes import router
from verideploy.config import get_settings
from verideploy.database import SessionLocal, engine
from verideploy.domain.service import ensure_bootstrap_admin
from verideploy.migrations import upgrade_database

logger = logging.getLogger("verideploy")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.assert_safe_for_environment()
    upgrade_database()
    with SessionLocal() as session:
        if ensure_bootstrap_admin(session):
            logger.warning(
                "Seeded platform admin %s in organization '%s'; change its password.",
                settings.bootstrap_admin_email,
                settings.bootstrap_org_slug,
            )
    yield


app = FastAPI(
    title="VeriDeploy Control Plane",
    version="0.1.0",
    description="Evidence-driven release safety for cloud-native and agentic workloads.",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/health/live", tags=["health"])
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def ready() -> dict[str, str]:
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {"status": "ready"}


@app.get("/metrics")
def metrics() -> Response:
    """Expose small, label-free Prometheus metrics for the local delivery demo."""
    with engine.connect() as connection:
        releases = connection.scalar(text("SELECT COUNT(*) FROM releases")) or 0
        decisions = connection.scalar(text("SELECT COUNT(*) FROM decisions")) or 0
        deployments = connection.scalar(text("SELECT COUNT(*) FROM deployments")) or 0
        healthy = (
            connection.scalar(
                text("SELECT COUNT(*) FROM deployments WHERE health_status = 'healthy'")
            )
            or 0
        )
        rollouts = connection.scalar(text("SELECT COUNT(*) FROM progressive_rollouts")) or 0
        promoted = (
            connection.scalar(
                text("SELECT COUNT(*) FROM progressive_rollouts WHERE state = 'promoted'")
            )
            or 0
        )
        aborted = (
            connection.scalar(
                text("SELECT COUNT(*) FROM progressive_rollouts WHERE state = 'aborted'")
            )
            or 0
        )
        agents = (
            connection.scalar(
                text("SELECT COUNT(*) FROM workloads WHERE workload_type = 'ai_agent'")
            )
            or 0
        )
        mcp_servers = (
            connection.scalar(
                text("SELECT COUNT(*) FROM workloads WHERE workload_type = 'mcp_server'")
            )
            or 0
        )
    body = "\n".join(
        [
            "# HELP verideploy_releases_total Release records observed by the control plane.",
            "# TYPE verideploy_releases_total gauge",
            f"verideploy_releases_total {releases}",
            "# HELP verideploy_decisions_total Decision records evaluated by policy.",
            "# TYPE verideploy_decisions_total gauge",
            f"verideploy_decisions_total {decisions}",
            "# HELP verideploy_deployments_total GitOps deployment records created.",
            "# TYPE verideploy_deployments_total gauge",
            f"verideploy_deployments_total {deployments}",
            "# HELP verideploy_deployments_healthy Healthy runtime deployments.",
            "# TYPE verideploy_deployments_healthy gauge",
            f"verideploy_deployments_healthy {healthy}",
            "# HELP verideploy_rollouts_total Progressive rollout records.",
            "# TYPE verideploy_rollouts_total gauge",
            f"verideploy_rollouts_total {rollouts}",
            "# HELP verideploy_rollouts_promoted Progressive rollouts promoted.",
            "# TYPE verideploy_rollouts_promoted gauge",
            f"verideploy_rollouts_promoted {promoted}",
            "# HELP verideploy_rollouts_aborted Progressive rollouts aborted by safety checks.",
            "# TYPE verideploy_rollouts_aborted gauge",
            f"verideploy_rollouts_aborted {aborted}",
            "# HELP verideploy_ai_agents_total Registered AI-agent workload profiles.",
            "# TYPE verideploy_ai_agents_total gauge",
            f"verideploy_ai_agents_total {agents}",
            "# HELP verideploy_mcp_servers_total Registered MCP-server workload profiles.",
            "# TYPE verideploy_mcp_servers_total gauge",
            f"verideploy_mcp_servers_total {mcp_servers}",
            "",
        ]
    )
    return Response(content=body, media_type="text/plain; version=0.0.4")
