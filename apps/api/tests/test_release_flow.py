from conftest import upload_evidence


def all_safe_evidence(client, headers, release_id, high=0):
    upload_evidence(client, headers, release_id, "sbom", {"components": 12})
    upload_evidence(
        client,
        headers,
        release_id,
        "vulnerability_scan",
        {"critical": 0, "high": high},
    )
    upload_evidence(client, headers, release_id, "secret_scan", {"findings": 0})
    upload_evidence(client, headers, release_id, "signature", {"verified": True})


def test_safe_release_is_approved_with_explainable_rules(client, headers, release):
    all_safe_evidence(client, headers, release["id"])

    response = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)

    assert response.status_code == 200
    decision = response.json()
    assert decision["outcome"] == "approved"
    assert all(rule["outcome"] == "pass" for rule in decision["rule_results"])
    detail = client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()
    assert detail["state"] == "approved"
    assert len(detail["evidence"]) == 4
    assert detail["decisions"][0]["policy_version"] == "phase1-v1"


def test_critical_vulnerability_blocks_release(client, headers, release):
    all_safe_evidence(client, headers, release["id"])
    upload_evidence(
        client,
        headers,
        release["id"],
        "vulnerability_scan",
        {"critical": 2, "high": 0},
    )

    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()

    assert decision["outcome"] == "blocked"
    failed = [rule for rule in decision["rule_results"] if rule["outcome"] == "fail"]
    assert any(rule["rule_id"] == "vulnerabilities.no_critical" for rule in failed)
    assert all(rule["remediation"] for rule in failed)


def test_high_vulnerability_produces_warning(client, headers, release):
    all_safe_evidence(client, headers, release["id"], high=1)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()
    assert decision["outcome"] == "warning"


def test_missing_evidence_fails_closed(client, headers, release):
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()
    assert decision["outcome"] == "blocked"
    assert any("missing or unavailable" in rule["message"] for rule in decision["rule_results"])


def test_audit_trail_records_release_workflow(client, headers, release):
    all_safe_evidence(client, headers, release["id"])
    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    events = client.get("/api/v1/audit-events", headers=headers).json()
    actions = {event["action"] for event in events}
    assert {
        "project.created",
        "workload.created",
        "release.created",
        "evidence.added",
        "release.evaluated",
    } <= actions
