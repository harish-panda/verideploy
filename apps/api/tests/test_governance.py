"""Audit chain, export, legal holds, retention and compliance reporting (ADR 0028)."""

import json
from datetime import timedelta

import pytest
from conftest import upload_supply_chain_evidence
from sqlalchemy import text
from verideploy.database import SessionLocal, engine
from verideploy.domain import compliance, governance
from verideploy.domain.models import now
from verideploy.security import audit_chain


@pytest.fixture
def admin(headers):
    return {**headers, "X-Actor-ID": "owner", "X-Role": "tenant_admin"}


@pytest.fixture
def evaluated(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    assert decision.json()["outcome"] == "approved"
    return release


def verify(client, headers):
    response = client.get("/api/v1/audit-events/verify", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_events_are_sealed_into_an_intact_chain(client, headers, evaluated):
    before = client.get("/api/v1/audit-events", headers=headers).json()
    assert all(event["sequence"] is None for event in before)

    result = verify(client, headers)
    assert result["valid"] is True and result["problems"] == []
    assert result["sealed_events"] == len(before)
    assert result["head_sequence"] == len(before)

    events = client.get("/api/v1/audit-events?order=oldest&limit=500", headers=headers).json()
    sealed = [event for event in events if event["sequence"] is not None]
    assert [event["sequence"] for event in sealed] == list(range(1, len(before) + 1))
    assert sealed[-1]["event_hash"] == result["head_hash"]
    # Verification is itself recorded, then sealed on the next pass and linked on.
    assert events[-1]["action"] == "audit.verified" and events[-1]["sequence"] is None
    again = verify(client, headers)
    assert again["valid"] and again["head_sequence"] == len(before) + 1


def tamper(sql, **params):
    with engine.begin() as connection:
        connection.execute(text(sql), params)


def test_editing_a_sealed_event_is_detected(client, headers, evaluated):
    verify(client, headers)
    tamper("UPDATE audit_events SET actor_id = 'someone-else' WHERE sequence = 3")
    result = verify(client, headers)
    assert result["valid"] is False
    assert result["problems"] == [
        {"sequence": 3, "event_id": result["problems"][0]["event_id"], "problem": "modified"}
    ]
    failed = client.get(
        "/api/v1/audit-events?action=audit.verified&outcome=failure", headers=headers
    )
    assert failed.json()[0]["details"]["problems"] == 1


def test_deleting_sealed_events_is_detected(client, headers, evaluated):
    verify(client, headers)
    tamper("DELETE FROM audit_events WHERE sequence = 2")
    problems = verify(client, headers)["problems"]
    assert {"sequence": 3, "problem": "missing_before"} == {
        key: problems[0][key] for key in ("sequence", "problem")
    }


def test_truncating_the_end_of_the_chain_is_detected(client, headers, evaluated):
    head = verify(client, headers)["head_sequence"]
    tamper("DELETE FROM audit_events WHERE sequence = :last", last=head)
    # The next sealed event still links to the deleted one, so the gap shows right after it.
    problems = verify(client, headers)["problems"]
    assert problems and problems[0]["sequence"] == head + 1
    assert problems[0]["problem"] == "missing_before"


def test_a_head_ahead_of_the_events_is_reported():
    events = [
        {
            "tenant_id": "t",
            "sequence": 1,
            "id": "e1",
            "actor_id": "a",
            "action": "x.y",
            "target_type": "t",
            "target_id": "1",
            "outcome": "success",
            "details": {},
            "occurred_at": "2026-09-30T10:00:00+00:00",
            "previous_hash": audit_chain.GENESIS_HASH,
        }
    ]
    events[0]["event_hash"] = audit_chain.event_hash(events[0], audit_chain.GENESIS_HASH)
    assert audit_chain.verify_events(events, continuous=True) == []
    events[0]["previous_hash"] = "f" * 64
    assert audit_chain.verify_events(events, continuous=True)[0]["problem"] == "modified"


def test_background_sealing_covers_every_organization(client, headers, evaluated):
    with SessionLocal() as session:
        sealed = governance.seal_all(session)
        assert sealed > 0
        assert governance.seal_all(session) == 0
    assert verify(client, headers)["valid"]


def test_json_export_verifies_offline_and_detects_edits(
    client, headers, evaluated, tmp_path, capsys
):
    response = client.get("/api/v1/audit-events/export?format=json", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="verideploy-audit-alpha-'
    )
    document = response.json()
    assert document["format"] == "verideploy-audit-export"
    assert document["filters"] == {}
    assert document["chain"]["head_sequence"] == len(document["events"])
    exported = tmp_path / "export.json"
    exported.write_text(json.dumps(document))
    assert audit_chain.main(["verify", str(exported)]) == 0
    assert "INTACT" in capsys.readouterr().out

    document["events"][1]["outcome"] = "failure"
    exported.write_text(json.dumps(document))
    assert audit_chain.main(["verify", str(exported)]) == 1
    assert "sequence 2: modified" in capsys.readouterr().out
    assert audit_chain.main(["nonsense"]) == 2

    actions = [
        event["action"] for event in client.get("/api/v1/audit-events", headers=headers).json()
    ]
    assert "audit.exported" in actions


def test_filtered_and_csv_exports(client, headers, evaluated, tmp_path, capsys):
    filtered = client.get(
        "/api/v1/audit-events/export?format=json&action=evidence", headers=headers
    )
    document = filtered.json()
    assert document["filters"] == {"action": "evidence"}
    assert {event["action"] for event in document["events"]} == {"evidence.added"}
    exported = tmp_path / "filtered.json"
    exported.write_text(json.dumps(document))
    assert audit_chain.main(["verify", str(exported)]) == 0
    assert "filtered export" in capsys.readouterr().out

    csv_export = client.get(
        "/api/v1/audit-events/export?format=csv&outcome=success", headers=headers
    )
    assert csv_export.headers["content-type"].startswith("text/csv")
    lines = csv_export.text.strip().splitlines()
    assert lines[0].startswith("sequence,occurred_at,actor_id,action")
    assert len(lines) > 5
    assert client.get("/api/v1/audit-events/export?format=xml", headers=headers).status_code == 422


def test_legal_hold_is_admin_only_audited_and_leaves_the_bundle_unchanged(
    client, headers, admin, evaluated
):
    url = f"/api/v1/releases/{evaluated['id']}/legal-hold"
    bundle = client.get(
        f"/api/v1/releases/{evaluated['id']}/evidence-bundle", headers=headers
    ).json()
    assert (
        client.put(url, headers=headers, json={"hold": True, "reason": "Incident 42"}).status_code
        == 403
    )
    missing_reason = client.put(url, headers=admin, json={"hold": True})
    assert missing_reason.status_code == 422
    assert missing_reason.json()["detail"]["code"] == "legal_hold_reason_required"

    held = client.put(
        url, headers=admin, json={"hold": True, "reason": "Incident 42 investigation"}
    )
    assert held.status_code == 200
    body = held.json()
    assert body["legal_hold"] is True and body["legal_hold_by"] == "owner"
    assert body["legal_hold_reason"] == "Incident 42 investigation"
    after = client.get(
        f"/api/v1/releases/{evaluated['id']}/evidence-bundle", headers=headers
    ).json()
    assert after["bundle_hash"] == bundle["bundle_hash"]

    released = client.put(url, headers=admin, json={"hold": False})
    assert released.json()["legal_hold"] is False and released.json()["legal_hold_reason"] is None
    actions = [
        event["action"] for event in client.get("/api/v1/audit-events", headers=headers).json()
    ]
    assert {"release.legal_hold_set", "release.legal_hold_released"} <= set(actions)


def age_evidence(release_id, days):
    tamper(
        "UPDATE evidence SET observed_at = :when WHERE release_id = :release",
        when=now() - timedelta(days=days),
        release=release_id,
    )


def test_retention_prunes_raw_reports_but_respects_legal_holds(client, headers, admin, evaluated):
    release_id = evaluated["id"]
    age_evidence(release_id, 120)
    preview = client.get("/api/v1/retention-preview", headers=headers).json()
    assert preview["evidence_candidates"] == 5 and preview["evidence_held"] == 0

    client.put(
        f"/api/v1/releases/{release_id}/legal-hold",
        headers=admin,
        json={"hold": True, "reason": "Audit request"},
    )
    held = client.get("/api/v1/retention-preview", headers=headers).json()
    assert (held["evidence_candidates"], held["evidence_held"]) == (0, 5)
    assert client.post("/api/v1/retention/apply", headers=admin).json()["evidence_pruned"] == 0

    client.put(f"/api/v1/releases/{release_id}/legal-hold", headers=admin, json={"hold": False})
    before = {
        item["kind"]: item
        for item in client.get(f"/api/v1/releases/{release_id}", headers=headers).json()["evidence"]
    }
    assert client.post("/api/v1/retention/apply", headers=headers).status_code == 403
    applied = client.post("/api/v1/retention/apply", headers=admin).json()
    assert applied["evidence_pruned"] == 5

    after = {
        item["kind"]: item
        for item in client.get(f"/api/v1/releases/{release_id}", headers=headers).json()["evidence"]
    }
    for kind, item in after.items():
        assert item["content_hash"] == before[kind]["content_hash"]
        assert item["payload"]["pruned"] is True
        assert "raw_report" not in item["payload"]
    # The policy's inputs survive, so the decision is still explainable.
    assert after["sbom"]["payload"]["components"] == before["sbom"]["payload"]["components"]
    assert after["vulnerability_scan"]["payload"]["critical"] == 0
    assert after["signature"]["payload"]["verified"] is True
    final = client.get("/api/v1/retention-preview", headers=headers).json()
    assert (final["evidence_candidates"], final["evidence_pruned"]) == (0, 5)
    assert client.post("/api/v1/retention/apply", headers=admin).json()["evidence_pruned"] == 0


@pytest.mark.parametrize(
    ("pattern", "rule_id", "expected"),
    [
        ("vulnerabilities.*", "vulnerabilities.no_critical", True),
        ("vulnerabilities.*", "vulnerabilitiesx.no_critical", False),
        ("evidence.*.artifact_bound", "evidence.sbom.artifact_bound", True),
        ("evidence.*.artifact_bound", "evidence.sbom.available", False),
        ("sbom.non_empty", "sbom.non_empty", True),
        ("sbom.non_empty", "sbom.non_empty.extra", False),
    ],
)
def test_rule_patterns(pattern, rule_id, expected):
    assert compliance.rule_matches(pattern, rule_id) is expected


def blocked_release(client, headers):
    project = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"slug": "risky", "name": "Risky", "repository_url": "https://example.com/risky"},
    ).json()
    workload = client.post(
        "/api/v1/workloads",
        headers=headers,
        json={"project_id": project["id"], "name": "Risky API", "workload_type": "application"},
    ).json()
    release = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "risky-release-0001"},
        json={
            "workload_id": workload["id"],
            "commit_sha": "d" * 40,
            "artifact_digest": f"sha256:{'d' * 64}",
        },
    ).json()
    upload_supply_chain_evidence(client, headers, release, critical=2)
    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    return release


def report(client, headers, **params):
    response = client.get("/api/v1/compliance/report", headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_compliance_report_reflects_the_latest_decisions(client, headers, evaluated):
    clean = report(client, headers)
    assert clean["framework_name"] == "NIST SSDF (SP 800-218)"
    assert clean["services_evaluated"] == 1
    by_id = {control["id"]: control for control in clean["controls"]}
    assert by_id["RV.1.1"]["status"] == "met"
    assert by_id["PS.3.2"]["status"] == "met"
    assert "not a certification" in clean["disclaimer"]

    risky = blocked_release(client, headers)
    failing = {control["id"]: control for control in report(client, headers)["controls"]}
    assert failing["RV.1.1"]["status"] == "failing"
    finding = failing["RV.1.1"]["findings"][0]
    assert (finding["workload_name"], finding["release_id"]) == ("Risky API", risky["id"])
    assert finding["rule_id"] == "vulnerabilities.no_critical" and finding["remediation"]
    assert failing["PS.3.2"]["status"] == "met"

    cra = report(client, headers, framework="eu-cra")
    statuses = {control["id"]: control["status"] for control in cra["controls"]}
    assert statuses["I.1.2(a)"] == "failing"
    # Application workloads have no agent rules, but the verified audit chain still records
    # internal activity (ADR 0032).
    assert statuses["I.1.2(l)"] == "met"
    soc2 = report(client, headers, framework="soc2")
    assert sum(soc2["counts"].values()) == len(soc2["controls"]) == 6
    assert client.get("/api/v1/compliance/report?framework=iso", headers=headers).status_code == 422


def test_compliance_uses_only_each_services_latest_release(client, headers, evaluated):
    # A newer release with critical findings on the same service replaces the clean one.
    newer = client.post(
        "/api/v1/releases",
        headers={**headers, "Idempotency-Key": "newer-release-0001"},
        json={
            "workload_id": evaluated["workload_id"],
            "commit_sha": "e" * 40,
            "artifact_digest": f"sha256:{'e' * 64}",
        },
    ).json()
    upload_supply_chain_evidence(client, headers, newer, critical=1)
    client.post(f"/api/v1/releases/{newer['id']}/evaluate", headers=headers)
    result = report(client, headers)
    assert result["services_evaluated"] == 1
    rv = next(control for control in result["controls"] if control["id"] == "RV.1.1")
    assert rv["status"] == "failing" and rv["findings"][0]["release_id"] == newer["id"]
    # Filtering to shared projects keeps it; a team filter with no projects finds nothing.
    assert report(client, headers, team_id="shared")["services_evaluated"] == 1
    assert report(client, headers, team_id="no-such-team")["services_evaluated"] == 0


def test_other_organizations_see_none_of_it(client, headers, evaluated):
    platform = {"X-Tenant-ID": "platform", "X-Actor-ID": "root", "X-Role": "platform_admin"}
    other = client.post(
        "/api/v1/tenants", headers=platform, json={"slug": "beta", "name": "Beta"}
    ).json()
    beta = {"X-Tenant-ID": other["id"], "X-Actor-ID": "b", "X-Role": "tenant_admin"}
    assert report(client, beta)["services_evaluated"] == 0
    assert verify(client, beta)["sealed_events"] == 0
    export = client.get("/api/v1/audit-events/export", headers=beta).json()
    # Only Beta's own verification is there, none of Alpha's history.
    assert {event["action"] for event in export["events"]} == {"audit.verified"}
    assert (
        client.put(
            f"/api/v1/releases/{evaluated['id']}/legal-hold",
            headers=beta,
            json={"hold": True, "reason": "x"},
        ).status_code
        == 404
    )
