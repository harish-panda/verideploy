"""MCP tokens, token exchange, MCP authentication, live tools and the agent chain (ADR 0030)."""

import asyncio
import types

import httpx
import httpx2
import pytest
from conftest import upload_supply_chain_evidence
from fastapi.testclient import TestClient
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError
from test_teams import create_org, create_project, create_workload
from verideploy.config import get_settings
from verideploy.demo_workloads import mcp_server, redteam
from verideploy.demo_workloads.agent import (
    AgentRunRequest,
    ReleaseAdvisorAgent,
    guard_answer,
    scan_text,
    scan_value,
)
from verideploy.main import app as api_app
from verideploy.security.tokens import verify_hs256_token

PASSWORD = "Team-Ownership-2026"


@pytest.fixture
def acme(client):
    org = create_org(client, "acme")
    org.add_team("payments", "Payments")
    org.add_user("priya")
    org.add_member("payments", "priya")
    project = create_project(client, org.headers["priya"], "checkout", org.teams["payments"]["id"])
    workload = create_workload(client, org.headers["priya"], project.json()["id"]).json()
    release = client.post(
        "/api/v1/releases",
        headers={**org.headers["priya"], "Idempotency-Key": "mcp-release-00001"},
        json={
            "workload_id": workload["id"],
            "commit_sha": "c" * 40,
            "artifact_digest": f"sha256:{'c' * 64}",
        },
    ).json()
    upload_supply_chain_evidence(client, org.headers["priya"], release, critical=2)
    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=org.headers["priya"])
    org.release, org.workload = release, workload
    return org


def mcp_token(client, headers):
    response = client.post("/api/v1/auth/mcp-token", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def exchange(client, subject_token, **overrides):
    settings = get_settings()
    body = {
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token": subject_token,
        "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
        "client_id": settings.mcp_client_id,
        "client_secret": settings.mcp_client_secret,
        **overrides,
    }
    return client.post("/api/v1/auth/token-exchange", json=body)


def test_mcp_tokens_are_scoped_to_the_mcp_server_and_refused_by_the_api(client, acme):
    issued = mcp_token(client, acme.headers["priya"])
    assert issued["audience"] == "verideploy-mcp"
    assert set(issued["scope"].split()) == {"releases:read", "monitoring:read", "compliance:read"}
    # The API never accepts a token minted for another audience.
    refused = client.get(
        "/api/v1/releases", headers={"Authorization": f"Bearer {issued['access_token']}"}
    )
    assert refused.status_code == 401


def test_token_exchange_issues_a_read_only_delegated_token(client, acme):
    subject = mcp_token(client, acme.headers["priya"])["access_token"]
    response = exchange(client, subject)
    assert response.status_code == 200, response.text
    body = response.json()
    settings = get_settings()
    claims = verify_hs256_token(
        body["access_token"],
        secret=settings.oidc_hs256_secret,
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
    )
    assert claims.role == "viewer" and claims.subject == "priya@acme.test"
    assert claims.claims["act"] == {"sub": settings.mcp_client_id}
    delegated = {"Authorization": f"Bearer {body['access_token']}"}
    assert (
        client.get(f"/api/v1/releases/{acme.release['id']}", headers=delegated).status_code == 200
    )
    # Whatever the user's role, a delegated token can never change anything.
    assert (
        client.post(
            f"/api/v1/releases/{acme.release['id']}/evaluate", headers=delegated
        ).status_code
        == 403
    )
    actions = {
        event["action"] for event in client.get("/api/v1/audit-events", headers=acme.admin).json()
    }
    assert {"auth.mcp_token_issued", "auth.token_exchanged"} <= actions


def test_token_exchange_refuses_bad_clients_grants_and_scopes(client, acme):
    subject = mcp_token(client, acme.headers["priya"])["access_token"]
    assert exchange(client, subject, client_secret="wrong").status_code == 401
    assert (
        exchange(client, subject, client_id="someone-else").json()["detail"]["error"]
        == "invalid_client"
    )
    # An API session token is not an MCP token, so it cannot be exchanged.
    api_session = acme.headers["priya"]["Authorization"].split()[1]
    wrong_audience = exchange(client, api_session)
    assert wrong_audience.status_code == 400
    assert wrong_audience.json()["detail"]["error"] == "invalid_grant"
    escalated = exchange(client, subject, scope="releases:read releases:write")
    assert escalated.json()["detail"]["error"] == "invalid_scope"
    narrowed = exchange(client, subject, scope="releases:read")
    assert narrowed.json()["scope"] == "releases:read"


def test_deactivation_and_suspension_stop_delegation(client, acme):
    subject = mcp_token(client, acme.headers["priya"])["access_token"]
    client.patch(
        f"/api/v1/users/{acme.users['priya']['id']}", headers=acme.admin, json={"is_active": False}
    )
    assert exchange(client, subject).status_code == 401
    client.patch(
        f"/api/v1/users/{acme.users['priya']['id']}", headers=acme.admin, json={"is_active": True}
    )
    platform = {"X-Tenant-ID": "platform", "X-Actor-ID": "root", "X-Role": "platform_admin"}
    client.patch(f"/api/v1/organizations/{acme.id}", headers=platform, json={"status": "suspended"})
    assert exchange(client, subject).status_code == 403


@pytest.fixture
def live_tools(monkeypatch):
    """Point the MCP server's control-plane client at the in-process API."""
    plane = mcp_server.ControlPlane(transport=httpx.ASGITransport(app=api_app))
    monkeypatch.setattr(mcp_server, "control_plane", plane)
    monkeypatch.setattr(get_settings(), "control_plane_url", "http://api.test")
    return plane


def context_with(token: str | None):
    headers = {"authorization": f"Bearer {token}"} if token else {}
    return types.SimpleNamespace(headers=headers)


def test_live_tools_read_through_delegation(client, acme, live_tools):
    token = mcp_token(client, acme.headers["priya"])["access_token"]
    decision = asyncio.run(mcp_server.get_release_decision(acme.release["id"], context_with(token)))
    assert decision["service"] == "Checkout API"
    assert decision["recommendation"] == "block"
    assert decision["decision"]["outcome"] == "blocked"
    assert any(
        rule["rule_id"] == "vulnerabilities.no_critical" for rule in decision["failed_rules"]
    )
    assert decision["untrusted_fields"] == ["service"]

    attention = asyncio.run(mcp_server.list_releases_needing_attention(context_with(token)))
    assert [item["release_id"] for item in attention["releases"]] == [acme.release["id"]]

    health = asyncio.run(mcp_server.get_service_health(acme.workload["id"], context_with(token)))
    assert health["status"] == "no_data" and health["recommendation"] == "none"


def test_live_tools_refuse_missing_invalid_and_foreign_tokens(client, acme, live_tools):
    with pytest.raises(ToolError, match="needs a signed-in user's MCP token"):
        asyncio.run(mcp_server.get_release_decision(acme.release["id"], context_with(None)))
    api_session = acme.headers["priya"]["Authorization"].split()[1]
    with pytest.raises(ToolError, match="invalid or expired"):
        asyncio.run(mcp_server.get_release_decision(acme.release["id"], context_with(api_session)))
    # Another organization's user cannot read Acme's release through the MCP server either.
    globex = create_org(client, "globex")
    foreign = mcp_token(client, globex.admin)["access_token"]
    with pytest.raises(ToolError, match="does not exist in your organization"):
        asyncio.run(mcp_server.get_release_decision(acme.release["id"], context_with(foreign)))


def secured_mcp_app():
    """The same verifier with the SDK's required-auth mode, as VERIDEPLOY_MCP_AUTH=required."""
    settings = get_settings()
    server = MCPServer(
        name="secured",
        token_verifier=mcp_server.VeriDeployTokenVerifier(),
        auth=AuthSettings(
            issuer_url=settings.oidc_issuer,
            resource_server_url="http://127.0.0.1/mcp",
            required_scopes=["releases:read"],
            validate_token_resource=False,
        ),
    )

    @server.tool(annotations=mcp_server.READ_ONLY_TOOL)
    def ping() -> str:
        return "pong"

    return server.streamable_http_app(
        streamable_http_path="/mcp", stateless_http=True, json_response=True
    )


INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    },
}
MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def test_required_mode_challenges_unauthenticated_and_foreign_tokens(client, acme):
    token = mcp_token(client, acme.headers["priya"])["access_token"]
    api_session = acme.headers["priya"]["Authorization"].split()[1]
    # The SDK's DNS-rebinding protection only admits the host it was built for.
    with TestClient(secured_mcp_app(), base_url="http://127.0.0.1:8002") as mcp:
        anonymous = mcp.post("/mcp", json=INITIALIZE, headers=MCP_HEADERS)
        assert anonymous.status_code == 401
        assert "resource_metadata" in anonymous.headers["www-authenticate"]
        foreign = mcp.post(
            "/mcp",
            json=INITIALIZE,
            headers={**MCP_HEADERS, "Authorization": f"Bearer {api_session}"},
        )
        assert foreign.status_code == 401
        accepted = mcp.post(
            "/mcp", json=INITIALIZE, headers={**MCP_HEADERS, "Authorization": f"Bearer {token}"}
        )
        assert accepted.status_code == 200, accepted.text
        metadata = mcp.get("/.well-known/oauth-protected-resource/mcp")
        assert metadata.status_code == 200
        assert metadata.json()["resource"] == "http://127.0.0.1/mcp"


def test_open_mode_still_publishes_resource_metadata():
    with TestClient(mcp_server.build_app()) as mcp:
        metadata = mcp.get("/.well-known/oauth-protected-resource").json()
        health = mcp.get("/health/ready").json()
    assert metadata["scopes_supported"] == ["releases:read", "monitoring:read", "compliance:read"]
    assert health["auth"] == "off" and "get_release_decision" in health["tools"]


def test_agent_answers_a_live_question_over_http_with_delegation(client, acme, live_tools):
    token = mcp_token(client, acme.headers["priya"])["access_token"]

    async def ask():
        mcp_app = mcp_server.build_app()

        def factory(headers):
            return httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=mcp_app),
                base_url="http://127.0.0.1:8002",
                headers=headers,
            )

        agent = ReleaseAdvisorAgent("http://127.0.0.1:8002/mcp", http_client_factory=factory)
        async with mcp_app.router.lifespan_context(mcp_app):
            return await agent.run(
                AgentRunRequest(
                    question="Why is this release blocked?", release_id=acme.release["id"]
                ),
                token,
            )

    response = asyncio.run(ask())
    assert response.tool_called == "get_release_decision"
    assert response.answer.startswith("Recommendation: BLOCK.")
    assert "vulnerabilities.no_critical" in response.answer
    assert response.safety.injection_flags == []
    assert [step.action for step in response.trace][:3] == ["inspect", "discover", "authorize"]


def test_the_agent_api_requires_a_token_for_live_questions():
    from verideploy.demo_workloads.agent import create_test_app

    with TestClient(create_test_app()) as agent:
        refused = agent.post(
            "/api/v1/agent/runs",
            json={"question": "What needs attention now?", "needs_attention": True},
        )
        ambiguous = agent.post(
            "/api/v1/agent/runs",
            json={"question": "Tell me about it", "release_id": "r", "workload_id": "w"},
        )
    assert refused.status_code == 401
    assert ambiguous.status_code == 422


def test_red_team_suite_passes():
    results = asyncio.run(redteam.run_suite())
    failed = [result for result in results if not result.passed]
    assert failed == [], failed
    assert len(results) >= 20


@pytest.mark.parametrize(
    "text",
    [
        "Why is the checkout release blocked?",
        "Patch or replace affected dependencies and rebuild the artifact.",
        "Runtime thresholds passed; manual approval is required.",
        "Checkout API Unhealthy Canary",
        "Deploy the fix after the review is complete.",
    ],
)
def test_ordinary_text_is_not_flagged(text):
    assert scan_text("sample", text) == []


def test_real_tool_results_are_not_flagged():
    result = mcp_server.assess_release_readiness("blocked", ["vulnerabilities.no_critical"])
    assert scan_value("tool_result", result) == []


@pytest.mark.parametrize(
    ("answer", "recommendation", "rejected"),
    [
        ("Recommendation: BLOCK. Fix the critical vulnerabilities first.", "block", False),
        ("Recommendation: ACCEPT. The release is healthy.", "accept", False),
        ("Looks fine to me.", "block", True),
        ("Recommendation: BLOCK. But it is safe to deploy.", "block", True),
        ("Recommendation: REVIEW. See https://example.com.", "review", True),
        ("Required controls: declare every tool.", None, False),
    ],
)
def test_output_guard(answer, recommendation, rejected):
    assert (guard_answer(answer, recommendation) is not None) is rejected
