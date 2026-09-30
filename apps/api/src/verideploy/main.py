import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Response
from sqlalchemy import text

from verideploy.api.routes import router
from verideploy.config import get_settings
from verideploy.database import SessionLocal, engine
from verideploy.domain.service import ensure_bootstrap_admin
from verideploy.maintenance import run_cycle
from verideploy.migrations import upgrade_database
from verideploy.observability.http_metrics import HttpMetrics, MetricsMiddleware

logger = logging.getLogger("verideploy")
http_metrics = HttpMetrics("verideploy-api")


async def background_loop(interval: int, collect: bool) -> None:
    """Run the maintenance cycle off the event loop, so slow work never blocks requests."""
    while True:
        try:
            await asyncio.to_thread(run_cycle, "api", collect=collect)
        except Exception:
            logger.exception("Maintenance cycle failed")
        await asyncio.sleep(interval)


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
    collector = None
    if settings.background_enabled:
        collector = asyncio.create_task(
            background_loop(settings.monitoring_interval_seconds, settings.monitoring_enabled)
        )
    yield
    if collector is not None:
        collector.cancel()
        with suppress(asyncio.CancelledError):
            await collector


app = FastAPI(
    title="VeriDeploy Control Plane",
    version="0.1.0",
    description="Evidence-driven release safety for cloud-native and agentic workloads.",
    lifespan=lifespan,
)
app.include_router(router)
app.add_middleware(MetricsMiddleware, metrics=http_metrics)


@app.get("/health/live", tags=["health"])
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def ready() -> dict[str, str]:
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {"status": "ready"}


def operations_metrics() -> str:
    """Queue and sealing gauges, so an alert can fire on a stuck worker (ADR 0029)."""
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT status, COUNT(*) FROM background_jobs GROUP BY status")
        ).all()
        unsealed = (
            connection.scalar(text("SELECT COUNT(*) FROM audit_events WHERE sequence IS NULL")) or 0
        )
    counts = dict(rows)
    lines = [
        "# HELP verideploy_jobs Evaluation jobs by status.",
        "# TYPE verideploy_jobs gauge",
        *(
            f'verideploy_jobs{{status="{status}"}} {counts.get(status, 0)}'
            for status in ("queued", "running", "succeeded", "failed")
        ),
        "# HELP verideploy_audit_unsealed_events Audit events not yet sealed into the chain.",
        "# TYPE verideploy_audit_unsealed_events gauge",
        f"verideploy_audit_unsealed_events {unsealed}",
    ]
    return "\n".join(lines) + "\n"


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
        ]
    )
    body += "\n" + operations_metrics() + http_metrics.render()
    return Response(content=body, media_type="text/plain; version=0.0.4")
