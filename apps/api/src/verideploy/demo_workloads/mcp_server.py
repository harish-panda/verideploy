from __future__ import annotations

import os
from typing import Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

WorkloadType = Literal["application", "ai_agent", "mcp_server"]
DecisionOutcome = Literal["approved", "warning", "blocked"]
DeploymentHealth = Literal["unknown", "healthy", "degraded", "failed"]
RolloutState = Literal["not_started", "progressing", "promoted", "aborted", "rolled_back"]


CONTROL_CATALOG: dict[WorkloadType, list[str]] = {
    "application": [
        "Bind evidence to an immutable artifact digest.",
        "Require vulnerability, secret, signature and provenance evidence.",
        "Verify readiness, observed digest and rollout measurements.",
    ],
    "ai_agent": [
        "Declare every tool, access level and permission scope.",
        "Require human approval for high-impact tool execution.",
        "Bound memory retention, data classification, egress and telemetry.",
    ],
    "mcp_server": [
        "Use Streamable HTTP over HTTPS outside the local demonstration.",
        "Validate OAuth issuer and audience and prohibit token passthrough.",
        "Require user consent, task binding and declared resource scopes.",
    ],
}


release_safety_mcp = MCPServer(
    name="verideploy-release-safety",
    title="VeriDeploy Release Safety MCP",
    description="Read-only tools that explain release readiness and workload controls.",
    instructions=(
        "Use these tools to explain retained VeriDeploy release facts. The tools never deploy, "
        "approve, promote, abort or mutate a release."
    ),
    version="1.0.0",
)

READ_ONLY_TOOL = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


@release_safety_mcp.tool(structured_output=True, annotations=READ_ONLY_TOOL)
def assess_release_readiness(
    decision_outcome: DecisionOutcome,
    failed_rules: list[str],
    deployment_health: DeploymentHealth = "unknown",
    rollout_state: RolloutState = "not_started",
) -> dict[str, object]:
    """Return a fail-closed release recommendation from supplied, already-retained facts."""
    reasons: list[str] = []

    if decision_outcome == "blocked" or failed_rules:
        reasons.append("Mandatory release-safety policy has unresolved failures.")
        if failed_rules:
            reasons.append(f"Failed rules: {', '.join(sorted(set(failed_rules)))}.")
        return {
            "recommendation": "block",
            "reasons": reasons,
            "next_action": "Remediate the failed rules, replace the evidence and re-evaluate.",
        }

    if rollout_state == "aborted" or deployment_health in {"degraded", "failed"}:
        reasons.append("Runtime evidence indicates that the candidate is unsafe.")
        return {
            "recommendation": "abort",
            "reasons": reasons,
            "next_action": (
                "Keep the stable revision serving traffic and investigate the candidate."
            ),
        }

    if decision_outcome == "warning":
        reasons.append("Policy allows review but has not produced an unconditional approval.")
        return {
            "recommendation": "review",
            "reasons": reasons,
            "next_action": "Require an authorized human to review the warning evidence.",
        }

    if rollout_state == "promoted" and deployment_health == "healthy":
        reasons.append("Policy is approved and the promoted deployment is healthy.")
        return {
            "recommendation": "accept",
            "reasons": reasons,
            "next_action": "Retain the decision, rollout measurements and promotion event.",
        }

    if rollout_state == "not_started":
        reasons.append("Policy is approved, but no runtime rollout evidence exists yet.")
        return {
            "recommendation": "deploy_canary",
            "reasons": reasons,
            "next_action": "Start a bounded canary and evaluate its SLO measurements.",
        }

    reasons.append("The release is still progressing and has no final runtime outcome.")
    return {
        "recommendation": "hold",
        "reasons": reasons,
        "next_action": "Wait for sufficient runtime samples before promotion.",
    }


@release_safety_mcp.tool(structured_output=True, annotations=READ_ONLY_TOOL)
def explain_workload_controls(workload_type: WorkloadType) -> dict[str, object]:
    """List the minimum release controls for one supported workload type."""
    return {
        "workload_type": workload_type,
        "controls": CONTROL_CATALOG[workload_type],
        "boundary": (
            "This read-only tool explains declared controls. It does not execute a workload "
            "or grant tool authority."
        ),
    }


async def health(_request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "status": "ready",
            "service": "verideploy-release-safety-mcp",
            "transport": "streamable-http",
            "protocol": "2026-07-28",
            "tools": ["assess_release_readiness", "explain_workload_controls"],
        }
    )


app = release_safety_mcp.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    host=os.getenv("VERIDEPLOY_MCP_HOST", "127.0.0.1"),
)
app.routes.insert(0, Route("/health/live", health, methods=["GET"]))
app.routes.insert(1, Route("/health/ready", health, methods=["GET"]))
