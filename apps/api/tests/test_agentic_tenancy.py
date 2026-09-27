from conftest import PLATFORM_HEADERS, upload_supply_chain_evidence


def create_project(client, headers, slug="agentic"):
    response = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "slug": slug,
            "name": f"{slug.title()} Project",
            "repository_url": f"https://github.com/verideploy/{slug}",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_workload(client, headers, project, workload_type, profile, name):
    response = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": name,
            "workload_type": workload_type,
            "profile": profile,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_release(client, headers, workload, marker):
    response = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": f"agentic-{marker}-release"},
        json={
            "workload_id": workload["id"],
            "commit_sha": marker * 40,
            "artifact_digest": f"sha256:{marker * 64}",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def agent_profile(*, high_impact_approval=True, memory="session"):
    return {
        "model_provider": "OpenAI-compatible",
        "model_id": "reasoning-model",
        "capabilities": ["incident-summary", "runbook-search"],
        "tools": [
            {
                "name": "restart_workload",
                "purpose": "Restart a failed Kubernetes workload",
                "access": "execute",
                "requires_human_approval": high_impact_approval,
                "scopes": ["deployments:restart"],
            }
        ],
        "network_egress": ["api.openai.example"],
        "secret_refs": ["secret://agent/model-api-key"],
        "data_classification": "restricted" if memory == "persistent" else "internal",
        "memory": memory,
        "memory_encrypted": memory == "persistent",
        "memory_retention_days": 30,
        "telemetry_enabled": True,
    }


def mcp_profile(*, safe=True, protocol="2026-07-28"):
    return {
        "protocol_version": protocol,
        "transport": "streamable_http",
        "endpoint": "https://mcp.verideploy.test/mcp",
        "tools": [
            {
                "name": "search_runbooks",
                "purpose": "Search approved operational runbooks",
                "access": "read",
                "scopes": ["runbooks:read"],
            }
        ],
        "resource_scopes": ["runbooks:read"],
        "secret_refs": ["secret://mcp/oauth-client"],
        "auth_method": "oauth2" if safe else "none",
        "audience_validation": safe,
        "issuer_validation": safe,
        "token_passthrough": not safe,
        "user_consent_required": safe,
        "task_context_binding": safe,
        "telemetry_enabled": True,
    }


def evaluate_agentic(client, headers, workload, marker):
    release = create_release(client, headers, workload, marker)
    upload_supply_chain_evidence(client, headers, release)
    response = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    assert response.status_code == 200, response.text
    return release, response.json()


def test_three_workload_profiles_share_one_registry_and_are_tenant_scoped(client, headers):
    project = create_project(client, headers)
    application = create_workload(client, headers, project, "application", {}, "Checkout API")
    agent = create_workload(client, headers, project, "ai_agent", agent_profile(), "Incident Agent")
    mcp = create_workload(client, headers, project, "mcp_server", mcp_profile(), "Runbook MCP")

    listed = client.get("/api/v1/workloads", headers=headers)
    assert listed.status_code == 200
    assert {item["workload_type"] for item in listed.json()} == {
        "application",
        "ai_agent",
        "mcp_server",
    }
    assert application["profile"]["health_check_path"] == "/health/ready"
    assert agent["profile"]["tools"][0]["requires_human_approval"] is True
    assert mcp["profile"]["protocol_version"] == "2026-07-28"

    beta = client.post(
        "/api/v1/tenants",
        headers=PLATFORM_HEADERS,
        json={"slug": "agentic-beta", "name": "Agentic Beta"},
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta", "X-Role": "viewer"}
    assert client.get(f"/api/v1/workloads/{agent['id']}", headers=beta_headers).status_code == 404
    assert client.get("/api/v1/workloads", headers=beta_headers).json() == []


def test_safe_agent_passes_workload_specific_release_policy(client, headers):
    project = create_project(client, headers, "safe-agent")
    workload = create_workload(
        client, headers, project, "ai_agent", agent_profile(), "Safe Incident Agent"
    )
    release, decision = evaluate_agentic(client, headers, workload, "d")

    assert decision["outcome"] == "approved"
    assert decision["policy_version"] == "phase5-workload-v1"
    agent_rules = {
        item["rule_id"]: item["outcome"]
        for item in decision["rule_results"]
        if item["rule_id"].startswith(("agent.", "agentic."))
    }
    assert agent_rules == {
        "agentic.tools_declared": "pass",
        "agentic.high_impact_approval": "pass",
        "agentic.telemetry_enabled": "pass",
        "agent.memory_bounded": "pass",
    }
    detail = client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()
    assert detail["workload"]["id"] == workload["id"]
    assert detail["workload"]["profile"]["model_provider"] == "OpenAI-compatible"


def test_unsafe_agent_is_blocked_with_exact_remediation(client, headers):
    project = create_project(client, headers, "unsafe-agent")
    workload = create_workload(
        client,
        headers,
        project,
        "ai_agent",
        agent_profile(high_impact_approval=False, memory="persistent"),
        "Unsafe Incident Agent",
    )
    _, decision = evaluate_agentic(client, headers, workload, "e")

    failed = {
        item["rule_id"]: item for item in decision["rule_results"] if item["outcome"] == "fail"
    }
    assert decision["outcome"] == "blocked"
    assert "agentic.high_impact_approval" in failed
    assert "agent.memory_bounded" in failed
    assert "human approval" in failed["agentic.high_impact_approval"]["remediation"]


def test_mcp_authorization_and_task_boundaries_are_fail_closed(client, headers):
    project = create_project(client, headers, "mcp-policy")
    safe = create_workload(
        client, headers, project, "mcp_server", mcp_profile(), "Safe Runbook MCP"
    )
    unsafe = create_workload(
        client,
        headers,
        project,
        "mcp_server",
        mcp_profile(safe=False),
        "Unsafe Runbook MCP",
    )
    _, safe_decision = evaluate_agentic(client, headers, safe, "f")
    _, unsafe_decision = evaluate_agentic(client, headers, unsafe, "1")

    assert safe_decision["outcome"] == "approved"
    failed = {
        item["rule_id"] for item in unsafe_decision["rule_results"] if item["outcome"] == "fail"
    }
    assert {
        "mcp.remote_authorization",
        "mcp.no_token_passthrough",
        "mcp.user_consent",
        "mcp.task_context_binding",
    } <= failed


def test_legacy_mcp_protocol_is_warning_not_silent_approval(client, headers):
    project = create_project(client, headers, "mcp-legacy")
    workload = create_workload(
        client,
        headers,
        project,
        "mcp_server",
        mcp_profile(protocol="2025-11-25"),
        "Compatible MCP",
    )
    _, decision = evaluate_agentic(client, headers, workload, "2")
    protocol_rule = next(
        item for item in decision["rule_results"] if item["rule_id"] == "mcp.protocol_current"
    )
    assert decision["outcome"] == "warning"
    assert protocol_rule["outcome"] == "warn"
    assert "2026-07-28" in protocol_rule["remediation"]


def test_profile_shape_rejects_unknown_fields_and_insecure_endpoint(client, headers):
    project = create_project(client, headers, "profile-validation")
    invalid_agent = agent_profile()
    invalid_agent["undeclared_power"] = True
    response = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Unknown Power Agent",
            "workload_type": "ai_agent",
            "profile": invalid_agent,
        },
    )
    assert response.status_code == 422

    leaked_secret = agent_profile()
    leaked_secret["secret_refs"] = ["sk-live-secret-value"]
    response = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Leaky Agent",
            "workload_type": "ai_agent",
            "profile": leaked_secret,
        },
    )
    assert response.status_code == 422

    invalid_mcp = mcp_profile()
    invalid_mcp["endpoint"] = "http://mcp.verideploy.test/mcp"
    response = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Cleartext MCP",
            "workload_type": "mcp_server",
            "profile": invalid_mcp,
        },
    )
    assert response.status_code == 422

    embedded_credential = mcp_profile()
    embedded_credential["endpoint"] = "https://user:password@mcp.verideploy.test/mcp"
    response = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Credential MCP",
            "workload_type": "mcp_server",
            "profile": embedded_credential,
        },
    )
    assert response.status_code == 422


def test_tenant_controls_enforce_quota_rbac_and_isolation(client, tenant):
    developer = {"X-Tenant-ID": tenant["id"], "X-Actor-ID": "dev", "X-Role": "developer"}
    admin = {
        "X-Tenant-ID": tenant["id"],
        "X-Actor-ID": "tenant-admin",
        "X-Role": "tenant_admin",
    }
    assert (
        client.patch(
            "/api/v1/tenant-controls", headers=developer, json={"max_projects": 1}
        ).status_code
        == 403
    )
    updated = client.patch("/api/v1/tenant-controls", headers=admin, json={"max_projects": 1})
    assert updated.status_code == 200
    assert updated.json()["max_projects"] == 1

    create_project(client, developer, "quota-one")
    blocked = client.post(
        "/api/v1/projects",
        headers=developer,
        json={
            "slug": "quota-two",
            "name": "Quota Two",
            "repository_url": "https://github.com/verideploy/quota-two",
        },
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "project_quota_exceeded"

    beta = client.post(
        "/api/v1/tenants",
        headers=PLATFORM_HEADERS,
        json={"slug": "controls-beta", "name": "Controls Beta"},
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta", "X-Role": "viewer"}
    assert client.get("/api/v1/tenant-controls", headers=beta_headers).json()["max_projects"] == 25


def test_retention_preview_is_read_only_and_tenant_scoped(client, headers):
    before_audit = client.get("/api/v1/audit-events", headers=headers).json()
    preview = client.get("/api/v1/retention-preview", headers=headers)
    after_audit = client.get("/api/v1/audit-events", headers=headers).json()

    assert preview.status_code == 200
    assert preview.json()["evidence_candidates"] == 0
    assert preview.json()["audit_candidates"] == 0
    assert before_audit == after_audit
