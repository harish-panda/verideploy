from copy import deepcopy

import pytest
from conftest import PLATFORM_HEADERS
from verideploy.supply_chain.normalizers import canonical_report_hash


def cyclonedx_sbom(*, components=None, syft_version="1.20.0-test"):
    return {
        "$schema": "https://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": "urn:uuid:98a58ed1-70d8-43a1-b2e7-511a09ce858f",
        "version": 1,
        "metadata": {
            "tools": {
                "components": [
                    {
                        "type": "application",
                        "author": "anchore",
                        "name": "syft",
                        "version": syft_version,
                    }
                ]
            }
        },
        "components": components
        if components is not None
        else [
            {"type": "library", "name": "fastapi", "version": "0.115.0"},
            {"type": "library", "name": "sqlalchemy", "version": "2.0.0"},
        ],
    }


def submit_sbom(client, headers, release, report=None, subject_digest=None):
    return client.post(
        f"/api/v1/releases/{release['id']}/evidence/sbom",
        headers=headers,
        json={
            "subject_digest": subject_digest or release["artifact_digest"],
            "report_format": "cyclonedx-json",
            "report": report or cyclonedx_sbom(),
        },
    )


def test_syft_cyclonedx_is_normalized_hashed_and_bound_to_release(client, headers, release):
    report = cyclonedx_sbom()

    response = submit_sbom(client, headers, release, report)

    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["kind"] == "sbom"
    assert evidence["status"] == "pass"
    assert evidence["source"] == "syft"
    assert evidence["subject_digest"] == release["artifact_digest"]
    assert evidence["report_format"] == "cyclonedx-json"
    assert evidence["schema_version"] == "1.6"
    assert evidence["tool_version"] == "1.20.0-test"
    assert evidence["integrity_verified"] is True
    assert evidence["content_hash"] == canonical_report_hash(
        release["artifact_digest"], "cyclonedx-json", report
    )
    assert evidence["payload"]["components"] == 2
    assert evidence["payload"]["component_types"] == {"library": 2}
    assert evidence["payload"]["raw_report"] == report


def test_canonical_report_hash_is_stable_across_object_key_order(release):
    report = cyclonedx_sbom()
    reordered = {key: report[key] for key in reversed(report)}

    assert canonical_report_hash(
        release["artifact_digest"], "cyclonedx-json", report
    ) == canonical_report_hash(release["artifact_digest"], "cyclonedx-json", reordered)


def test_sbom_for_another_artifact_is_rejected(client, headers, release):
    response = submit_sbom(
        client,
        headers,
        release,
        subject_digest=f"sha256:{'f' * 64}",
    )

    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": "evidence_subject_mismatch",
        "message": "The SBOM subject digest does not match this release artifact.",
    }
    assert client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()["evidence"] == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("bomFormat", "SPDX"), "bomFormat"),
        (("specVersion", "1.4"), "Unsupported CycloneDX version"),
        (("components", "not-a-list"), "components must be a list"),
        (("components", [{"type": "library"}]), "component must be an object with a name"),
    ],
)
def test_invalid_cyclonedx_shape_is_explainable(client, headers, release, change, message):
    report = cyclonedx_sbom()
    report[change[0]] = change[1]

    response = submit_sbom(client, headers, release, report)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_scanner_report"
    assert message in response.json()["detail"]["message"]


def test_unversioned_or_non_syft_producer_is_rejected(client, headers, release):
    report = cyclonedx_sbom()
    report["metadata"]["tools"]["components"] = [
        {"type": "application", "name": "another-tool", "version": "1.0"}
    ]

    response = submit_sbom(client, headers, release, report)

    assert response.status_code == 422
    assert "versioned Syft producer" in response.json()["detail"]["message"]


def test_empty_sbom_is_retained_as_failed_evidence(client, headers, release):
    response = submit_sbom(client, headers, release, cyclonedx_sbom(components=[]))

    assert response.status_code == 200
    assert response.json()["status"] == "fail"
    assert response.json()["payload"]["components"] == 0


def test_ci_identity_can_submit_but_viewer_cannot(client, headers, release):
    ci_headers = {**headers, "X-Actor-ID": "github-actions", "X-Role": "ci_identity"}
    viewer_headers = {**headers, "X-Actor-ID": "reader", "X-Role": "viewer"}

    assert submit_sbom(client, ci_headers, release).status_code == 200
    assert submit_sbom(client, viewer_headers, release).status_code == 403


def test_other_tenant_cannot_attach_sbom_to_release(client, release):
    beta = client.post(
        "/api/v1/tenants", headers=PLATFORM_HEADERS, json={"slug": "sbom-beta", "name": "SBOM Beta"}
    ).json()
    beta_headers = {"X-Tenant-ID": beta["id"], "X-Actor-ID": "beta-ci", "X-Role": "ci_identity"}

    response = submit_sbom(client, beta_headers, release)

    assert response.status_code == 404
    assert response.json()["detail"] == "Release not found"


def test_replacing_approved_sbom_invalidates_prior_decision(client, headers, release):
    from conftest import upload_supply_chain_evidence

    upload_supply_chain_evidence(client, headers, release)
    assert (
        client.post(f"/api/v1/releases/{release['id']}/evaluate", headers=headers).json()["outcome"]
        == "approved"
    )
    report = deepcopy(cyclonedx_sbom())
    report["components"].append({"type": "library", "name": "pydantic", "version": "2.0"})

    replacement = submit_sbom(client, headers, release, report)
    detail = client.get(f"/api/v1/releases/{release['id']}", headers=headers).json()

    assert replacement.status_code == 200
    assert detail["state"] == "evidence_pending"
    assert detail["evidence_revision"] == 6
    sbom = next(item for item in detail["evidence"] if item["kind"] == "sbom")
    assert sbom["integrity_verified"] is True
    audit = client.get("/api/v1/audit-events", headers=headers).json()
    replacement_event = next(event for event in audit if event["action"] == "evidence.replaced")
    assert replacement_event["details"]["integrity_verified"] is True
    assert replacement_event["details"]["subject_digest"] == release["artifact_digest"]
