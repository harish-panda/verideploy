from dataclasses import dataclass

from verideploy.domain.enums import (
    DecisionOutcome,
    EvidenceKind,
    EvidenceStatus,
    RuleOutcome,
    WorkloadType,
)
from verideploy.domain.models import Evidence, Workload
from verideploy.domain.workload_profiles import validate_workload_profile


@dataclass(frozen=True)
class EvaluatedRule:
    rule_id: str
    outcome: RuleOutcome
    severity: str
    message: str
    remediation: str | None = None


REQUIRED = (
    EvidenceKind.SBOM,
    EvidenceKind.VULNERABILITY_SCAN,
    EvidenceKind.SECRET_SCAN,
    EvidenceKind.SIGNATURE,
    EvidenceKind.PROVENANCE,
)
POLICY_VERSION = "phase5-workload-v1"


def policy_version(workload: Workload) -> str:
    return POLICY_VERSION


def _rule(
    rule_id: str,
    passed: bool,
    severity: str,
    success: str,
    failure: str,
    remediation: str,
) -> EvaluatedRule:
    return EvaluatedRule(
        rule_id=rule_id,
        outcome=RuleOutcome.PASS if passed else RuleOutcome.FAIL,
        severity=severity,
        message=success if passed else failure,
        remediation=None if passed else remediation,
    )


def evaluate_workload_profile(workload: Workload) -> list[EvaluatedRule]:
    profile = validate_workload_profile(WorkloadType(workload.workload_type), workload.profile)
    if workload.workload_type == "application":
        return [
            _rule(
                "application.public_authentication",
                not profile["public_access"] or profile["authentication_required"],
                "critical",
                "Public application access requires authentication",
                "A public application endpoint does not require authentication",
                "Require authentication or remove public access.",
            ),
            _rule(
                "application.least_privilege_identity",
                profile["service_account"] not in {"default", "root"},
                "high",
                "Application uses a named service identity",
                "Application uses a default or root service identity",
                "Use a dedicated least-privilege service account.",
            ),
        ]

    tools = profile["tools"]
    guarded_tools = all(
        item["access"] == "read" or item["requires_human_approval"] for item in tools
    )
    rules = [
        _rule(
            "agentic.tools_declared",
            bool(tools),
            "critical",
            f"Declared tools: {len(tools)}",
            "No tools were declared for this agentic workload",
            "Declare every callable tool and its purpose, access and scopes.",
        ),
        _rule(
            "agentic.high_impact_approval",
            guarded_tools,
            "critical",
            "Write and execute tools require human approval",
            "A write or execute tool can run without human approval",
            "Require human approval for every write or execute tool.",
        ),
        _rule(
            "agentic.telemetry_enabled",
            profile["telemetry_enabled"],
            "high",
            "Agentic telemetry is enabled",
            "Agentic telemetry is disabled",
            "Enable traceable tool-call telemetry before release.",
        ),
    ]
    if workload.workload_type == "ai_agent":
        memory_safe = profile["memory"] != "persistent" or (
            profile["memory_encrypted"]
            and profile["memory_retention_days"] <= 30
            and profile["data_classification"] != "restricted"
        )
        rules.append(
            _rule(
                "agent.memory_bounded",
                memory_safe,
                "critical",
                "Agent memory is absent, session-only, or encrypted and time-bounded",
                "Persistent agent memory is unsafe for its data classification or retention",
                "Use session memory or encrypt persistent memory with at most 30-day retention.",
            )
        )
        return rules

    remote = profile["transport"] == "streamable_http"
    oauth_safe = not remote or (
        profile["auth_method"] == "oauth2"
        and profile["audience_validation"]
        and profile["issuer_validation"]
    )
    rules.extend(
        [
            _rule(
                "mcp.remote_authorization",
                oauth_safe,
                "critical",
                "Remote MCP authorization validates token audience and issuer",
                "Remote MCP authorization is missing audience or issuer validation",
                "Use OAuth and validate both the resource audience and authorization issuer.",
            ),
            _rule(
                "mcp.no_token_passthrough",
                not profile["token_passthrough"],
                "critical",
                "MCP token passthrough is disabled",
                "MCP token passthrough is enabled",
                "Exchange downstream credentials; never forward the inbound MCP token.",
            ),
            _rule(
                "mcp.user_consent",
                profile["user_consent_required"],
                "high",
                "MCP tool calls require visible user consent",
                "MCP tool calls can run without visible user consent",
                "Require explicit user consent before tool invocation.",
            ),
            _rule(
                "mcp.task_context_binding",
                profile["task_context_binding"],
                "high",
                "MCP tasks are bound to authorization context",
                "MCP tasks are not bound to authorization context",
                "Bind task identifiers and results to the calling authorization context.",
            ),
        ]
    )
    rules.append(
        EvaluatedRule(
            rule_id="mcp.protocol_current",
            outcome=(
                RuleOutcome.PASS
                if profile["protocol_version"] == "2026-07-28"
                else RuleOutcome.WARN
            ),
            severity="medium",
            message=f"MCP protocol {profile['protocol_version']} is declared",
            remediation=(
                None
                if profile["protocol_version"] == "2026-07-28"
                else "Plan migration to MCP protocol 2026-07-28."
            ),
        )
    )
    return rules


def evaluate(
    evidence: list[Evidence], artifact_digest: str, workload: Workload
) -> tuple[DecisionOutcome, list[EvaluatedRule]]:
    by_kind = {EvidenceKind(item.kind): item for item in evidence}
    rules: list[EvaluatedRule] = []

    for kind in REQUIRED:
        item = by_kind.get(kind)
        passed = item is not None and item.status != EvidenceStatus.UNAVAILABLE
        rules.append(
            EvaluatedRule(
                rule_id=f"evidence.{kind.value}.available",
                outcome=RuleOutcome.PASS if passed else RuleOutcome.FAIL,
                severity="high",
                message=f"{kind.value} evidence is available"
                if passed
                else f"{kind.value} evidence is missing or unavailable",
                remediation=None
                if passed
                else f"Generate valid {kind.value} evidence for this artifact digest.",
            )
        )
        bound = bool(
            item
            and item.integrity_verified
            and item.subject_digest == artifact_digest
            and item.content_hash
        )
        rules.append(
            EvaluatedRule(
                rule_id=f"evidence.{kind.value}.artifact_bound",
                outcome=RuleOutcome.PASS if bound else RuleOutcome.FAIL,
                severity="critical",
                message=(
                    f"{kind.value} evidence is integrity-checked and bound to the artifact"
                    if bound
                    else f"{kind.value} evidence is not integrity-checked for this artifact"
                ),
                remediation=None
                if bound
                else f"Ingest {kind.value} through its verified Phase 2 report endpoint.",
            )
        )

    sbom = by_kind.get(EvidenceKind.SBOM)
    components = int(sbom.payload.get("components", 0)) if sbom else 0
    rules.append(
        EvaluatedRule(
            "sbom.non_empty",
            RuleOutcome.PASS if components > 0 else RuleOutcome.FAIL,
            "high",
            f"SBOM components: {components}",
            None if components > 0 else "Generate a non-empty SBOM from the built artifact.",
        )
    )

    vulnerability = by_kind.get(EvidenceKind.VULNERABILITY_SCAN)
    critical = int(vulnerability.payload.get("critical", 0)) if vulnerability else 0
    high = int(vulnerability.payload.get("high", 0)) if vulnerability else 0
    rules.append(
        EvaluatedRule(
            "vulnerabilities.no_critical",
            RuleOutcome.PASS if critical == 0 else RuleOutcome.FAIL,
            "critical",
            f"Critical vulnerabilities: {critical}",
            None
            if critical == 0
            else "Patch or replace affected dependencies and rebuild the artifact.",
        )
    )

    provenance = by_kind.get(EvidenceKind.PROVENANCE)
    provenance_verified = bool(provenance and provenance.payload.get("verified"))
    builder_id = str(provenance.payload.get("builder_id", "")) if provenance else ""
    rules.append(
        EvaluatedRule(
            "artifact.provenance_verified",
            RuleOutcome.PASS if provenance_verified and builder_id else RuleOutcome.FAIL,
            "critical",
            f"Build provenance verified for builder: {builder_id}"
            if provenance_verified and builder_id
            else "Build provenance is not verified",
            None
            if provenance_verified and builder_id
            else "Generate and verify SLSA v1 provenance for the immutable artifact digest.",
        )
    )
    rules.append(
        EvaluatedRule(
            "vulnerabilities.high_review",
            RuleOutcome.PASS if high == 0 else RuleOutcome.WARN,
            "high",
            f"High vulnerabilities: {high}",
            None if high == 0 else "Review and document high-severity findings before promotion.",
        )
    )

    secrets = by_kind.get(EvidenceKind.SECRET_SCAN)
    secret_count = int(secrets.payload.get("findings", 0)) if secrets else 0
    rules.append(
        EvaluatedRule(
            "secrets.none_detected",
            RuleOutcome.PASS if secret_count == 0 else RuleOutcome.FAIL,
            "critical",
            f"Secret findings: {secret_count}",
            None
            if secret_count == 0
            else "Revoke exposed credentials, remove them and rotate history as required.",
        )
    )

    signature = by_kind.get(EvidenceKind.SIGNATURE)
    verified = bool(signature and signature.payload.get("verified"))
    rules.append(
        EvaluatedRule(
            "artifact.signature_verified",
            RuleOutcome.PASS if verified else RuleOutcome.FAIL,
            "critical",
            "Artifact signature verified" if verified else "Artifact signature is not verified",
            None if verified else "Sign the immutable digest with an allowed identity.",
        )
    )

    rules.extend(evaluate_workload_profile(workload))

    if any(rule.outcome == RuleOutcome.FAIL for rule in rules):
        return DecisionOutcome.BLOCKED, rules
    if any(rule.outcome == RuleOutcome.WARN for rule in rules):
        return DecisionOutcome.WARNING, rules
    return DecisionOutcome.APPROVED, rules
