from dataclasses import dataclass

from verideploy.domain.enums import (
    DecisionOutcome,
    EvidenceKind,
    EvidenceStatus,
    RuleOutcome,
)
from verideploy.domain.models import Evidence


@dataclass(frozen=True)
class EvaluatedRule:
    rule_id: str
    outcome: RuleOutcome
    severity: str
    message: str
    remediation: str | None = None


REQUIRED = set(EvidenceKind)


def evaluate(evidence: list[Evidence]) -> tuple[DecisionOutcome, list[EvaluatedRule]]:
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

    if any(rule.outcome == RuleOutcome.FAIL for rule in rules):
        return DecisionOutcome.BLOCKED, rules
    if any(rule.outcome == RuleOutcome.WARN for rule in rules):
        return DecisionOutcome.WARNING, rules
    return DecisionOutcome.APPROVED, rules
