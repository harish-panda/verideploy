from copy import deepcopy

import pytest
from conftest import (
    PLATFORM_HEADERS,
    cosign_report,
    slsa_report,
    trivy_report,
    upload_supply_chain_evidence,
)
from verideploy.supply_chain.normalizers import canonical_report_hash


def submit(client, headers, release, endpoint, body):
    return client.post(
        f"/api/v1/releases/{release['id']}/evidence/{endpoint}",
        headers=headers,
        json={"subject_digest": release["artifact_digest"], **body},
    )


def test_trivy_report_is_counted_hashed_and_bound(client, headers, release):
    report = trivy_report(critical=1, high=2)
    response = submit(
        client,
        headers,
        release,
        "vulnerabilities",
        {"tool_version": "0.69.1", "report": report},
    )

    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["kind"] == "vulnerability_scan"
    assert evidence["status"] == "fail"
    assert evidence["integrity_verified"] is True
    assert evidence["payload"]["critical"] == 1
    assert evidence["payload"]["high"] == 2
    assert evidence["payload"]["fixable"] == 3
    assert evidence["content_hash"] == canonical_report_hash(
        release["artifact_digest"], "trivy-json", report
    )


@pytest.mark.parametrize(
    ("report", "message"),
    [
        ({"SchemaVersion": 1, "Results": []}, "SchemaVersion 2"),
        ({"SchemaVersion": 2}, "Results must be a list"),
        (
            {"SchemaVersion": 2, "Results": [{"Vulnerabilities": [{}]}]},
            "VulnerabilityID",
        ),
    ],
)
def test_invalid_trivy_report_is_rejected(client, headers, release, report, message):
    response = submit(
        client,
        headers,
        release,
        "vulnerabilities",
        {"tool_version": "0.69.1", "report": report},
    )
    assert response.status_code == 422
    assert message in response.json()["detail"]["message"]


def test_gitleaks_report_never_persists_secret_material(client, headers, release):
    report = [
        {
            "RuleID": "github-pat",
            "Description": "GitHub personal access token",
            "File": "config.py",
            "StartLine": 8,
            "EndLine": 8,
            "Fingerprint": "config.py:github-pat:8",
            "Secret": "ghp_do-not-store-this-value",
            "Match": "TOKEN=ghp_do-not-store-this-value",
        }
    ]
    response = submit(
        client,
        headers,
        release,
        "secrets",
        {"tool_version": "8.30.0", "report": report},
    )

    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["status"] == "fail"
    assert evidence["payload"]["findings"] == 1
    serialized = str(evidence["payload"])
    assert "do-not-store" not in serialized
    assert "Secret" not in serialized
    assert evidence["content_hash"] == canonical_report_hash(
        release["artifact_digest"], "gitleaks-json", report
    )


def test_cosign_success_and_unsigned_result_are_normalized(client, headers, release):
    verified = submit(
        client,
        headers,
        release,
        "signature",
        {
            "tool_version": "2.6.1",
            "verified": True,
            "report": cosign_report(release["artifact_digest"]),
        },
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["payload"]["signature_count"] == 1
    assert verified.json()["payload"]["verified"] is True

    unsigned = submit(
        client,
        headers,
        release,
        "signature",
        {
            "tool_version": "2.6.1",
            "verified": False,
            "failure_reason": "no_matching_signature",
            "report": [],
        },
    )
    assert unsigned.status_code == 200, unsigned.text
    assert unsigned.json()["status"] == "fail"
    assert unsigned.json()["payload"]["failure_reason"] == "no_matching_signature"


def test_cosign_report_for_different_digest_is_rejected(client, headers, release):
    report = cosign_report(f"sha256:{'f' * 64}")
    response = submit(
        client,
        headers,
        release,
        "signature",
        {"tool_version": "2.6.1", "verified": True, "report": report},
    )
    assert response.status_code == 422
    assert "digest does not match" in response.json()["detail"]["message"]


def test_slsa_v1_provenance_extracts_builder_and_subject(client, headers, release):
    response = submit(
        client,
        headers,
        release,
        "provenance",
        {
            "tool_version": "2.6.1",
            "verified": True,
            "report": slsa_report(release["artifact_digest"]),
        },
    )
    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["kind"] == "provenance"
    assert evidence["payload"]["verified"] is True
    assert evidence["payload"]["builder_id"] == "https://github.com/actions/runner"


def test_slsa_provenance_for_different_subject_is_rejected(client, headers, release):
    report = deepcopy(slsa_report(release["artifact_digest"]))
    report["subject"][0]["digest"]["sha256"] = "f" * 64
    response = submit(
        client,
        headers,
        release,
        "provenance",
        {"tool_version": "2.6.1", "verified": True, "report": report},
    )
    assert response.status_code == 422
    assert "subject does not match" in response.json()["detail"]["message"]


@pytest.mark.parametrize(
    ("scenario", "expected_rule"),
    [
        ({"critical": 1}, "vulnerabilities.no_critical"),
        (
            {"secret_findings": [{"RuleID": "generic-api-key", "File": "settings.py"}]},
            "secrets.none_detected",
        ),
        ({"signature_verified": False}, "artifact.signature_verified"),
        ({"provenance_verified": False}, "artifact.provenance_verified"),
    ],
)
def test_phase2_policy_blocks_each_unsafe_supply_chain_condition(
    client, headers, release, scenario, expected_rule
):
    upload_supply_chain_evidence(client, headers, release, **scenario)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()
    failed = {rule["rule_id"] for rule in decision["rule_results"] if rule["outcome"] == "fail"}
    assert decision["outcome"] == "blocked"
    assert expected_rule in failed


def test_phase2_policy_approves_complete_artifact_bound_evidence(client, headers, release):
    evidence = upload_supply_chain_evidence(client, headers, release)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()

    assert len(evidence) == 5
    assert all(item["integrity_verified"] for item in evidence)
    assert decision["outcome"] == "approved"
    assert decision["policy_version"] == "phase5-workload-v1"
    assert all(rule["outcome"] == "pass" for rule in decision["rule_results"])


def test_phase2_policy_rule_order_is_stable(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    decision = client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()

    rule_ids = [rule["rule_id"] for rule in decision["rule_results"]]
    assert rule_ids[:10] == [
        "evidence.sbom.available",
        "evidence.sbom.artifact_bound",
        "evidence.vulnerability_scan.available",
        "evidence.vulnerability_scan.artifact_bound",
        "evidence.secret_scan.available",
        "evidence.secret_scan.artifact_bound",
        "evidence.signature.available",
        "evidence.signature.artifact_bound",
        "evidence.provenance.available",
        "evidence.provenance.artifact_bound",
    ]


def test_evidence_bundle_requires_current_decision_and_is_deterministic(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    path = f"/api/v1/releases/{release['id']}/evidence-bundle"

    pending = client.get(path, headers=headers)
    assert pending.status_code == 409
    assert pending.json()["detail"]["code"] == "evidence_bundle_not_ready"

    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    first = client.get(path, headers=headers)
    second = client.get(path, headers=headers)

    assert first.status_code == 200, first.text
    assert first.json() == second.json()
    bundle = first.json()
    assert bundle["bundle_version"] == "1"
    assert bundle["release"]["artifact_digest"] == release["artifact_digest"]
    assert len(bundle["evidence"]) == 5
    assert bundle["decision"]["policy_version"] == "phase5-workload-v1"
    assert len(bundle["bundle_hash"]) == 64


def test_evidence_bundle_is_tenant_isolated(client, headers, release):
    upload_supply_chain_evidence(client, headers, release)
    client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers)
    beta = client.post(
        "/api/v1/tenants",
        headers=PLATFORM_HEADERS,
        json={"slug": "bundle-beta", "name": "Bundle Beta"},
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-viewer", "X-Role": "viewer"}

    response = client.get(f"/api/v1/releases/{release['id']}/evidence-bundle", headers=beta_headers)
    assert response.status_code == 404
