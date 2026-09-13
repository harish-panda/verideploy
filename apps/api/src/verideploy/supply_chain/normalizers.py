import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from verideploy.domain.enums import EvidenceKind, EvidenceStatus

SUPPORTED_CYCLONEDX_VERSIONS = {"1.5", "1.6"}
MAX_REPORT_BYTES = 8 * 1024 * 1024


class InvalidScannerReport(ValueError):
    """Raised when a scanner report cannot establish trustworthy evidence."""


@dataclass(frozen=True)
class NormalizedEvidence:
    kind: EvidenceKind
    status: EvidenceStatus
    source: str
    content_hash: str
    subject_digest: str
    report_format: str
    schema_version: str
    tool_version: str
    payload: dict[str, Any]


def canonical_report_hash(subject_digest: str, report_format: str, report: Any) -> str:
    envelope = {
        "report": report,
        "report_format": report_format,
        "subject_digest": subject_digest,
    }
    canonical = json.dumps(
        envelope,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    if len(canonical) > MAX_REPORT_BYTES:
        raise InvalidScannerReport(f"Scanner report exceeds the {MAX_REPORT_BYTES}-byte limit")
    return sha256(canonical).hexdigest()


def _syft_version(report: dict[str, Any]) -> str:
    metadata = report.get("metadata")
    if not isinstance(metadata, dict):
        raise InvalidScannerReport("CycloneDX metadata must be an object")
    tools = metadata.get("tools")
    if not isinstance(tools, dict):
        raise InvalidScannerReport("CycloneDX metadata.tools must be an object")
    tool_components = tools.get("components")
    if not isinstance(tool_components, list):
        raise InvalidScannerReport("CycloneDX metadata.tools.components must be a list")
    for tool in tool_components:
        if not isinstance(tool, dict) or str(tool.get("name", "")).casefold() != "syft":
            continue
        version = tool.get("version")
        if isinstance(version, str) and version.strip():
            return version.strip()
    raise InvalidScannerReport("CycloneDX report does not identify a versioned Syft producer")


def normalize_syft_cyclonedx(report: dict[str, Any], subject_digest: str) -> NormalizedEvidence:
    if report.get("bomFormat") != "CycloneDX":
        raise InvalidScannerReport("SBOM must declare bomFormat as CycloneDX")
    schema_version = report.get("specVersion")
    if schema_version not in SUPPORTED_CYCLONEDX_VERSIONS:
        supported = ", ".join(sorted(SUPPORTED_CYCLONEDX_VERSIONS))
        raise InvalidScannerReport(f"Unsupported CycloneDX version; expected one of: {supported}")
    components = report.get("components")
    if not isinstance(components, list):
        raise InvalidScannerReport("CycloneDX components must be a list")
    if any(
        not isinstance(component, dict) or not component.get("name") for component in components
    ):
        raise InvalidScannerReport("Every CycloneDX component must be an object with a name")

    tool_version = _syft_version(report)
    component_types = Counter(str(component.get("type", "unknown")) for component in components)
    content_hash = canonical_report_hash(subject_digest, "cyclonedx-json", report)
    return NormalizedEvidence(
        kind=EvidenceKind.SBOM,
        status=EvidenceStatus.PASS if components else EvidenceStatus.FAIL,
        source="syft",
        content_hash=content_hash,
        subject_digest=subject_digest,
        report_format="cyclonedx-json",
        schema_version=str(schema_version),
        tool_version=tool_version,
        payload={
            "components": len(components),
            "component_types": dict(sorted(component_types.items())),
            "serial_number": report.get("serialNumber"),
            "raw_report": report,
        },
    )


def normalize_trivy_json(
    report: dict[str, Any], subject_digest: str, tool_version: str
) -> NormalizedEvidence:
    schema_version = report.get("SchemaVersion")
    if not isinstance(schema_version, int) or schema_version < 2:
        raise InvalidScannerReport("Trivy report requires SchemaVersion 2 or newer")
    results = report.get("Results")
    if not isinstance(results, list):
        raise InvalidScannerReport("Trivy report Results must be a list")

    severities = Counter()
    fixable = 0
    for result in results:
        if not isinstance(result, dict):
            raise InvalidScannerReport("Every Trivy result must be an object")
        vulnerabilities = result.get("Vulnerabilities") or []
        if not isinstance(vulnerabilities, list):
            raise InvalidScannerReport("Trivy Vulnerabilities must be a list")
        for finding in vulnerabilities:
            if not isinstance(finding, dict) or not finding.get("VulnerabilityID"):
                raise InvalidScannerReport("Every Trivy vulnerability requires VulnerabilityID")
            severity = str(finding.get("Severity", "UNKNOWN")).lower()
            if severity not in {"critical", "high", "medium", "low", "unknown"}:
                severity = "unknown"
            severities[severity] += 1
            if finding.get("FixedVersion"):
                fixable += 1

    payload = {level: severities[level] for level in ("critical", "high", "medium", "low")}
    payload.update(
        {
            "unknown": severities["unknown"],
            "total": sum(severities.values()),
            "fixable": fixable,
            "artifact_name": report.get("ArtifactName"),
            "raw_report": report,
        }
    )
    return NormalizedEvidence(
        kind=EvidenceKind.VULNERABILITY_SCAN,
        status=EvidenceStatus.FAIL if severities["critical"] else EvidenceStatus.PASS,
        source="trivy",
        content_hash=canonical_report_hash(subject_digest, "trivy-json", report),
        subject_digest=subject_digest,
        report_format="trivy-json",
        schema_version=str(schema_version),
        tool_version=tool_version.strip(),
        payload=payload,
    )


def normalize_gitleaks_json(
    report: list[dict[str, Any]], subject_digest: str, tool_version: str
) -> NormalizedEvidence:
    redacted_findings = []
    safe_fields = (
        "RuleID",
        "Description",
        "File",
        "StartLine",
        "EndLine",
        "Commit",
        "Fingerprint",
    )
    for finding in report:
        if not finding.get("RuleID") or not finding.get("File"):
            raise InvalidScannerReport("Every Gitleaks finding requires RuleID and File")
        redacted_findings.append({key: finding[key] for key in safe_fields if key in finding})
    return NormalizedEvidence(
        kind=EvidenceKind.SECRET_SCAN,
        status=EvidenceStatus.FAIL if report else EvidenceStatus.PASS,
        source="gitleaks",
        content_hash=canonical_report_hash(subject_digest, "gitleaks-json", report),
        subject_digest=subject_digest,
        report_format="gitleaks-json",
        schema_version="1",
        tool_version=tool_version.strip(),
        payload={"findings": len(report), "redacted_findings": redacted_findings},
    )


def _cosign_digest(entry: dict[str, Any]) -> str | None:
    critical = entry.get("critical")
    if not isinstance(critical, dict):
        return None
    image = critical.get("image")
    if not isinstance(image, dict):
        return None
    digest = image.get("docker-manifest-digest")
    return digest if isinstance(digest, str) else None


def normalize_cosign_verification(
    report: list[dict[str, Any]],
    subject_digest: str,
    tool_version: str,
    verified: bool,
    failure_reason: str | None,
) -> NormalizedEvidence:
    if verified:
        mismatched = [entry for entry in report if _cosign_digest(entry) != subject_digest]
        if mismatched:
            raise InvalidScannerReport("Cosign report digest does not match the release artifact")
    identities = []
    for entry in report:
        critical = entry.get("critical", {})
        identity = critical.get("identity", {}) if isinstance(critical, dict) else {}
        optional = entry.get("optional", {})
        identities.append(
            {
                "repository": identity.get("docker-reference")
                if isinstance(identity, dict)
                else None,
                "issuer": optional.get("Issuer") if isinstance(optional, dict) else None,
                "subject": optional.get("Subject") if isinstance(optional, dict) else None,
            }
        )
    hash_input = {"verified": verified, "report": report, "failure_reason": failure_reason}
    return NormalizedEvidence(
        kind=EvidenceKind.SIGNATURE,
        status=EvidenceStatus.PASS if verified else EvidenceStatus.FAIL,
        source="cosign",
        content_hash=canonical_report_hash(subject_digest, "cosign-verify-json", hash_input),
        subject_digest=subject_digest,
        report_format="cosign-verify-json",
        schema_version="1",
        tool_version=tool_version.strip(),
        payload={
            "verified": verified,
            "signature_count": len(report) if verified else 0,
            "identities": identities,
            "failure_reason": failure_reason,
        },
    )


def normalize_slsa_provenance(
    report: dict[str, Any],
    subject_digest: str,
    tool_version: str,
    verified: bool,
    failure_reason: str | None,
) -> NormalizedEvidence:
    if report.get("_type") != "https://in-toto.io/Statement/v1":
        raise InvalidScannerReport("Provenance must be an in-toto Statement v1")
    if report.get("predicateType") != "https://slsa.dev/provenance/v1":
        raise InvalidScannerReport("Provenance must use the SLSA provenance v1 predicate")
    subjects = report.get("subject")
    if not isinstance(subjects, list):
        raise InvalidScannerReport("SLSA provenance subject must be a list")
    expected_hex = subject_digest.removeprefix("sha256:")
    subject_matches = any(
        isinstance(item, dict)
        and isinstance(item.get("digest"), dict)
        and item["digest"].get("sha256") == expected_hex
        for item in subjects
    )
    if not subject_matches:
        raise InvalidScannerReport("SLSA provenance subject does not match the release artifact")
    predicate = report.get("predicate")
    run_details = predicate.get("runDetails") if isinstance(predicate, dict) else None
    builder = run_details.get("builder") if isinstance(run_details, dict) else None
    builder_id = builder.get("id") if isinstance(builder, dict) else None
    if not isinstance(builder_id, str) or not builder_id.strip():
        raise InvalidScannerReport("SLSA provenance requires a builder id")
    build_definition = predicate.get("buildDefinition") if isinstance(predicate, dict) else None
    build_type = build_definition.get("buildType") if isinstance(build_definition, dict) else None
    hash_input = {"verified": verified, "report": report, "failure_reason": failure_reason}
    return NormalizedEvidence(
        kind=EvidenceKind.PROVENANCE,
        status=EvidenceStatus.PASS if verified else EvidenceStatus.FAIL,
        source="cosign-attestation",
        content_hash=canonical_report_hash(subject_digest, "slsa-provenance-v1", hash_input),
        subject_digest=subject_digest,
        report_format="slsa-provenance-v1",
        schema_version="1.0",
        tool_version=tool_version.strip(),
        payload={
            "verified": verified,
            "builder_id": builder_id,
            "build_type": build_type,
            "failure_reason": failure_reason,
            "raw_report": report,
        },
    )
