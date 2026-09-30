import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient
from mcp import Client
from verideploy.demo_workloads.agent import (
    AgentRunRequest,
    LocalFirstComposer,
    ReleaseAdvisorAgent,
    create_test_app,
)
from verideploy.demo_workloads.mcp_server import (
    assess_release_readiness,
    explain_workload_controls,
    health,
    release_safety_mcp,
)


def test_mcp_server_exposes_structured_release_tools() -> None:
    async def exercise() -> object:
        async with Client(release_safety_mcp) as client:
            listed = await client.list_tools()
            assert client.protocol_version == "2026-07-28"
            assert {tool.name for tool in listed.tools} == {
                "assess_release_readiness",
                "explain_workload_controls",
                "get_release_decision",
                "list_releases_needing_attention",
                "get_service_health",
            }
            assert all(tool.annotations.read_only_hint is True for tool in listed.tools)
            assert all(tool.annotations.destructive_hint is False for tool in listed.tools)
            return await client.call_tool(
                "assess_release_readiness",
                {
                    "decision_outcome": "blocked",
                    "failed_rules": ["vulnerabilities.no_critical"],
                    "deployment_health": "unknown",
                    "rollout_state": "not_started",
                },
            )

    result = asyncio.run(exercise())
    assert result.is_error is False
    assert result.structured_content["recommendation"] == "block"
    assert "vulnerabilities.no_critical" in result.structured_content["reasons"][1]


def test_agent_discovers_and_calls_mcp_tool() -> None:
    async def exercise():
        agent = ReleaseAdvisorAgent(release_safety_mcp)
        return await agent.run(
            AgentRunRequest.model_validate(
                {
                    "question": "Should this release be accepted?",
                    "snapshot": {
                        "workload_type": "application",
                        "decision_outcome": "approved",
                        "failed_rules": [],
                        "deployment_health": "healthy",
                        "rollout_state": "promoted",
                    },
                }
            )
        )

    result = asyncio.run(exercise())
    assert result.engine == "deterministic-offline"
    assert result.mcp_protocol == "2026-07-28"
    assert result.tool_called == "assess_release_readiness"
    assert result.tool_result["recommendation"] == "accept"
    assert [item.action for item in result.trace] == [
        "inspect",
        "discover",
        "authorize",
        "call_tool",
        "screen",
        "explain",
    ]
    assert result.safety.injection_flags == [] and result.safety.denied_tools == []


def test_agent_http_api_reports_both_runtimes() -> None:
    with TestClient(create_test_app()) as client:
        health = client.get("/health/ready")
        response = client.post(
            "/api/v1/agent/runs",
            json={
                "question": "Which controls are required for an MCP server?",
                "snapshot": {
                    "workload_type": "mcp_server",
                    "decision_outcome": "approved",
                },
            },
        )

    assert health.status_code == 200
    assert health.json()["mcp"]["status"] == "ready"
    assert response.status_code == 200
    assert response.json()["tool_called"] == "explain_workload_controls"
    assert response.json()["tool_result"]["workload_type"] == "mcp_server"


@pytest.mark.parametrize(
    ("decision", "health_status", "rollout", "expected"),
    [
        ("approved", "degraded", "aborted", "abort"),
        ("warning", "unknown", "not_started", "review"),
        ("approved", "unknown", "not_started", "deploy_canary"),
        ("approved", "healthy", "progressing", "hold"),
    ],
)
def test_mcp_release_recommendation_branches(
    decision: str, health_status: str, rollout: str, expected: str
) -> None:
    result = assess_release_readiness(decision, [], health_status, rollout)
    assert result["recommendation"] == expected


def test_mcp_control_catalog_and_health_contract() -> None:
    controls = explain_workload_controls("ai_agent")
    response = asyncio.run(health(None))

    assert controls["workload_type"] == "ai_agent"
    assert len(controls["controls"]) == 3
    assert response.status_code == 200
    assert b'"protocol":"2026-07-28"' in response.body


def test_ollama_composer_uses_model_response(monkeypatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"message": {"content": "Keep the verified release decision."}}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return FakeResponse()

    monkeypatch.setattr(
        "verideploy.demo_workloads.agent.httpx.AsyncClient", lambda **_kwargs: FakeClient()
    )
    composer = LocalFirstComposer("http://ollama.test", "local-model")
    answer, engine = asyncio.run(
        composer.compose(
            "Can it proceed?", "assess_release_readiness", {"recommendation": "accept"}
        )
    )

    assert answer == "Keep the verified release decision."
    assert engine == "ollama:local-model"


def test_ollama_composer_falls_back_safely(monkeypatch) -> None:
    class FailingClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(
        "verideploy.demo_workloads.agent.httpx.AsyncClient", lambda **_kwargs: FailingClient()
    )
    composer = LocalFirstComposer("http://ollama.test", "local-model")
    answer, engine = asyncio.run(
        composer.compose(
            "Can it proceed?",
            "assess_release_readiness",
            {"recommendation": "hold", "reasons": ["More samples are required."]},
        )
    )

    assert answer.startswith("Recommendation: HOLD")
    assert engine == "deterministic-fallback"
