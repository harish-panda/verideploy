"""Platform checks and the ISO 27001, PCI DSS, HIPAA and AI governance views (ADR 0032)."""

from datetime import timedelta

import pytest
from conftest import PLATFORM_HEADERS, upload_supply_chain_evidence
from verideploy.database import SessionLocal
from verideploy.domain.models import MonitorAlert, now

AGENT_PROFILE = {
    "model_provider": "OpenAI-compatible",
    "model_id": "support-model",
    "capabilities": ["refund-triage"],
    "tools": [
        {
            "name": "issue_refund",
            "purpose": "Refund a customer order",
            "access": "write",
            "requires_human_approval": True,
            "scopes": ["refunds:write"],
        }
    ],
    "data_classification": "internal",
}


@pytest.fixture
def admin(headers):
    return {**headers, "X-Actor-ID": "owner", "X-Role": "tenant_admin"}


@pytest.fixture
def evaluated(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    assert decision.json()["outcome"] == "approved"
    return release


def report(client, headers, framework, **params):
    response = client.get(
        "/api/v1/compliance/report", headers=headers, params={"framework": framework, **params}
    )
    assert response.status_code == 200, response.text
    return response.json()


def controls(result):
    return {control["id"]: control for control in result["controls"]}


def checks(result):
    return {check["id"]: check for check in result["platform_checks"]}


def deploy(client, headers, release, *, manual=False):
    """Deploy a release as a canary; with manual=True it then waits for an approver."""
    deployment = client.post(
        f"/api/v1/releases/{release['id']}/deployments",
        headers=headers,
        json={"environment": "production", "strategy": "canary", "replicas": 2},
    ).json()
    if not manual:
        return deployment
    client.post(f"/api/v1/deployments/{deployment['id']}/sync", headers=headers)
    digest = deployment["desired_digest"]
    names = ["rollout_complete", "readiness", "image_digest", "telemetry"]
    client.post(
        f"/api/v1/deployments/{deployment['id']}/verify",
        headers=headers,
        json={
            "observed_digest": digest,
            "checks": [
                {
                    "check_name": name,
                    "status": "pass",
                    "observed_value": digest,
                    "expected_value": digest,
                }
                for name in names
            ],
        },
    )
    rollout = client.post(
        f"/api/v1/deployments/{deployment['id']}/rollouts",
        headers=headers,
        json={"stable_digest": f"sha256:{'0' * 64}", "auto_promote": False},
    ).json()
    client.post(
        f"/api/v1/rollouts/{rollout['id']}/analyses",
        headers=headers,
        json={
            "source": "test",
            "error_rate_percent": 0.1,
            "p95_latency_ms": 100,
            "availability_percent": 99.99,
            "sample_count": 500,
        },
    )
    return rollout


def test_new_frameworks_combine_rules_and_platform_checks(client, headers, evaluated):
    for framework in ("iso-27001", "pci-dss", "hipaa", "ai-governance"):
        result = report(client, headers, framework)
        assert sum(result["counts"].values()) == len(result["controls"])
        assert "not a certification" in result["disclaimer"]

    iso = report(client, headers, "iso-27001")
    assert iso["scope"] == "All services" and iso["note"] is None
    by_id = controls(iso)
    # These development-header organizations have no password members, so there is no MFA
    # evidence either way; test_mfa.py covers the check with real members.
    assert by_id["8.5"]["status"] == "no_evidence"
    assert by_id["8.5"]["checks"][0]["id"] == "mfa"
    assert by_id["5.33"]["status"] == "met"
    assert "verified" in checks(iso)["audit_chain_intact"]["detail"]
    assert by_id["8.8"]["status"] == "met"
    # Without a manual approval yet, the check has no evidence and the rules alone decide.
    assert checks(iso)["separation_of_duties"]["status"] == "no_evidence"
    assert by_id["8.32"]["status"] == "met"
    for framework, control in (("pci-dss", "8.4.2"), ("hipaa", "164.312(d)")):
        assert controls(report(client, headers, framework))[control]["status"] == "no_evidence"

    ai = report(client, headers, "ai-governance")
    assert ai["scope"] == "AI agents and MCP servers" and "high-risk" in ai["note"]
    # An application is not an AI workload, so it is not assessed here.
    assert ai["services_evaluated"] == 0


def test_compliance_views_record_nothing(client, headers, evaluated):
    def total():
        response = client.get("/api/v1/audit-events?limit=1", headers=headers)
        return int(response.headers["X-Total-Count"])

    before = total()
    for framework in ("iso-27001", "pci-dss", "hipaa"):
        report(client, headers, framework)
    assert total() == before


def test_audit_retention_is_compared_with_each_frameworks_period(client, headers, admin, evaluated):
    pci = controls(report(client, headers, "pci-dss"))["10.5.1"]
    hipaa = controls(report(client, headers, "hipaa"))["164.316(b)(2)(i)"]
    assert pci["status"] == "met"
    assert hipaa["status"] == "at_risk" and "expects 2190" in hipaa["checks"][0]["detail"]
    updated = client.patch(
        "/api/v1/tenant-controls", headers=admin, json={"audit_retention_days": 2190}
    )
    assert updated.status_code == 200, updated.text
    assert controls(report(client, headers, "hipaa"))["164.316(b)(2)(i)"]["status"] == "met"


def test_separation_of_duties_shows_approvals_by_someone_else(client, headers, evaluated):
    rollout = deploy(client, headers, evaluated, manual=True)
    approver = {**headers, "X-Actor-ID": "arlo", "X-Role": "approver"}
    approved = client.post(
        f"/api/v1/rollouts/{rollout['id']}/approve",
        headers=approver,
        json={"reason": "Canary met every objective."},
    )
    assert approved.status_code == 200, approved.text
    result = report(client, headers, "pci-dss")
    check = checks(result)["separation_of_duties"]
    assert check["status"] == "met" and check["detail"].startswith("1 promotion approved")
    assert controls(result)["6.5.1"]["status"] == "met"

    # Another organization has its own records, so it has no evidence either way.
    other = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "beta", "name": "Beta"}
    ).json()
    beta = {"X-Tenant-ID": other["id"], "X-Actor-ID": "b", "X-Role": "tenant_admin"}
    assert (
        checks(report(client, beta, "pci-dss"))["separation_of_duties"]["status"] == "no_evidence"
    )


def test_access_checks_follow_members(client, headers, admin, evaluated):
    assert (
        checks(report(client, headers, "iso-27001"))["privileged_access"]["status"] == "no_evidence"
    )
    people = {}
    for name, role in (
        ("a1", "tenant_admin"),
        ("a2", "tenant_admin"),
        ("a3", "tenant_admin"),
        ("d1", "developer"),
    ):
        created = client.post(
            "/api/v1/users",
            headers=admin,
            json={
                "email": f"{name}@alpha.test",
                "display_name": name,
                "password": "a-long-password-1",
                "role": role,
            },
        )
        assert created.status_code == 201, created.text
        people[name] = created.json()
    iso = checks(report(client, headers, "iso-27001"))
    assert iso["privileged_access"]["status"] == "at_risk"
    assert iso["privileged_access"]["detail"].startswith("3 of 4 active members are admins")

    client.patch(f"/api/v1/users/{people['a3']['id']}", headers=admin, json={"is_active": False})
    iso = checks(report(client, headers, "iso-27001"))
    assert iso["privileged_access"]["status"] == "met"
    assert iso["access_revocation"]["detail"].startswith("1 member deactivated")


def test_ownership_monitoring_and_alert_checks(client, headers, admin, evaluated):
    iso = checks(report(client, headers, "iso-27001"))
    assert (
        iso["team_ownership"]["status"] == "at_risk" and "Demo" in iso["team_ownership"]["detail"]
    )
    assert iso["monitoring_coverage"]["status"] == "no_evidence"

    deploy(client, headers, evaluated)
    iso = checks(report(client, headers, "iso-27001"))
    assert iso["monitoring_coverage"]["status"] == "at_risk"
    assert "Demo API" in iso["monitoring_coverage"]["detail"]
    target = client.put(
        f"/api/v1/workloads/{evaluated['workload_id']}/monitor",
        headers=headers,
        json={"health_url": None, "metrics_url": None},
    )
    assert target.status_code == 200, target.text
    assert checks(report(client, headers, "iso-27001"))["monitoring_coverage"]["status"] == "met"

    # An alert left open for two days is a review that did not happen.
    with SessionLocal() as session:
        alert = MonitorAlert(
            tenant_id=evaluated["tenant_id"],
            workload_id=evaluated["workload_id"],
            kind="latency",
            severity="warning",
            state="open",
            summary="p95 latency above objective",
            observed_value=900,
            threshold=500,
            opened_at=now() - timedelta(days=2),
        )
        session.add(alert)
        session.commit()
        alert_id = alert.id
    hipaa = report(client, headers, "hipaa")
    assert checks(hipaa)["alert_response"]["status"] == "at_risk"
    assert controls(hipaa)["164.308(a)(1)(ii)(D)"]["status"] == "at_risk"
    client.post(f"/api/v1/monitoring/alerts/{alert_id}/acknowledge", headers=headers)
    assert checks(report(client, headers, "hipaa"))["alert_response"]["status"] == "met"


def test_ai_governance_assesses_only_ai_workloads(client, headers, evaluated):
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "slug": "support",
            "name": "Support",
            "repository_url": "https://git.example/support",
        },
    ).json()
    workload = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={
            "project_id": project["id"],
            "name": "Refund Agent",
            "workload_type": "ai_agent",
            "profile": AGENT_PROFILE,
        },
    ).json()
    release = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "agent-release-0001"},
        json={
            "workload_id": workload["id"],
            "commit_sha": "d" * 40,
            "artifact_digest": f"sha256:{'d' * 64}",
        },
    ).json()
    upload_supply_chain_evidence(client, headers, release)
    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)

    ai = report(client, headers, "ai-governance")
    assert ai["services_evaluated"] == 1
    by_id = controls(ai)
    assert by_id["AI Act Art. 14"]["status"] == "met"
    assert by_id["AI Act Art. 12"]["status"] == "met"
    assert by_id["ISO 42001 A.7"]["status"] == "met"
    # The agent is not deployed, so post-market monitoring has nothing to show yet.
    assert checks(ai)["monitoring_coverage:agentic"]["status"] == "no_evidence"
    # Every finding in this view belongs to the AI workload, never to the application.
    findings = [finding for control in ai["controls"] for finding in control["findings"]]
    assert all(finding["workload_name"] == "Refund Agent" for finding in findings)
