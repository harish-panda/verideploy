"""Map release-safety rules to compliance controls and report their status (ADR 0028).

The mapping is indicative: it shows which of VeriDeploy's rule results support a control, so
teams know where their evidence stands. It is not a certification, and a control can need
more than these rules provide. Rules are matched by exact identifier or by a prefix ending
in ``*``.

A control's status comes from the current decision of each service's latest release:
failing when any mapped rule failed, at risk when any warned, met when all passed and no
evidence when no mapped rule was evaluated.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.domain import service
from verideploy.domain.models import Decision, Project, Release, RuleResult, Team, Workload

FRAMEWORKS: dict[str, dict] = {
    "nist-ssdf": {
        "name": "NIST SSDF (SP 800-218)",
        "controls": [
            (
                "PO.5.1",
                "Separate and protect each environment involved in software development",
                ["application.least_privilege_identity", "application.public_authentication"],
            ),
            (
                "PS.1.1",
                "Protect all forms of code from unauthorized access and tampering",
                ["secrets.none_detected", "artifact.signature_verified"],
            ),
            (
                "PS.2.1",
                "Make software integrity verification information available",
                ["artifact.signature_verified", "evidence.signature.*"],
            ),
            (
                "PS.3.2",
                "Collect, safeguard and share provenance data for each release",
                [
                    "sbom.non_empty",
                    "artifact.provenance_verified",
                    "evidence.sbom.*",
                    "evidence.provenance.*",
                ],
            ),
            (
                "PW.7.2",
                "Review code and act on findings such as exposed secrets",
                ["secrets.none_detected", "evidence.secret_scan.*"],
            ),
            (
                "RV.1.1",
                "Gather information on vulnerabilities in the software and its components",
                ["vulnerabilities.*", "evidence.vulnerability_scan.*"],
            ),
        ],
    },
    "soc2": {
        "name": "SOC 2 Trust Services Criteria",
        "controls": [
            (
                "CC6.1",
                "Logical access security over protected information assets",
                [
                    "application.public_authentication",
                    "application.least_privilege_identity",
                    "mcp.remote_authorization",
                    "mcp.no_token_passthrough",
                ],
            ),
            (
                "CC6.8",
                "Prevent or detect unauthorized or malicious software",
                [
                    "vulnerabilities.no_critical",
                    "secrets.none_detected",
                    "artifact.signature_verified",
                ],
            ),
            (
                "CC7.1",
                "Detect configuration changes and newly discovered vulnerabilities",
                ["vulnerabilities.*", "sbom.non_empty"],
            ),
            (
                "CC8.1",
                "Authorize, test and approve changes before implementation",
                [
                    "artifact.provenance_verified",
                    "evidence.*.artifact_bound",
                    "agentic.high_impact_approval",
                ],
            ),
        ],
    },
    "eu-cra": {
        "name": "EU Cyber Resilience Act, Annex I",
        "controls": [
            (
                "I.1.2(a)",
                "Made available without known exploitable vulnerabilities",
                ["vulnerabilities.*"],
            ),
            (
                "I.1.2(d)",
                "Protection from unauthorized access through access control",
                [
                    "application.public_authentication",
                    "mcp.remote_authorization",
                    "mcp.user_consent",
                ],
            ),
            (
                "I.1.2(f)",
                "Protect the integrity of programs and configuration",
                ["artifact.signature_verified", "artifact.provenance_verified"],
            ),
            (
                "I.1.2(j)",
                "Limit attack surfaces, including external interfaces",
                [
                    "agentic.tools_declared",
                    "mcp.task_context_binding",
                    "agent.memory_bounded",
                    "mcp.no_token_passthrough",
                ],
            ),
            (
                "I.1.2(l)",
                "Record and monitor relevant internal activity",
                ["agentic.telemetry_enabled"],
            ),
            (
                "I.2(1)",
                "Identify and document components, including an SBOM",
                ["sbom.non_empty", "evidence.sbom.*"],
            ),
        ],
    },
}


def rule_matches(pattern: str, rule_id: str) -> bool:
    if "*" not in pattern:
        return pattern == rule_id
    # "evidence.*.artifact_bound" and "vulnerabilities.*" style wildcards match one segment
    # or a suffix.
    parts, rule_parts = pattern.split("."), rule_id.split(".")
    if parts[-1] == "*":
        return rule_id.startswith(".".join(parts[:-1]) + ".")
    return len(parts) == len(rule_parts) and all(
        part in ("*", rule_part) for part, rule_part in zip(parts, rule_parts, strict=True)
    )


def _latest_decisions(session: Session, identity: RequestIdentity, team_id: str | None):
    """The current decision of each workload's newest evaluated release."""
    statement = (
        select(Release, Workload, Project, Team)
        .join(Workload, Workload.id == Release.workload_id)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(Release.tenant_id == identity.tenant_id)
        .order_by(Release.created_at.desc())
    )
    if team_id == "shared":
        statement = statement.where(Project.team_id.is_(None))
    elif team_id:
        statement = statement.where(Project.team_id == team_id)
    seen: set[str] = set()
    results = []
    for release, workload, _, team in session.execute(statement):
        if workload.id in seen:
            continue
        decision = session.scalar(
            select(Decision)
            .where(
                Decision.tenant_id == identity.tenant_id,
                Decision.release_id == release.id,
                Decision.evidence_revision == release.evidence_revision,
            )
            .order_by(Decision.decided_at.desc())
        )
        if decision is None:
            continue
        seen.add(workload.id)
        rules = list(
            session.scalars(
                select(RuleResult).where(
                    RuleResult.tenant_id == identity.tenant_id,
                    RuleResult.decision_id == decision.id,
                )
            )
        )
        results.append((release, workload, team, rules))
    return results


def compliance_report(
    session: Session, identity: RequestIdentity, framework: str, team_id: str | None = None
) -> dict:
    service.assert_tenant(session, identity)
    spec = FRAMEWORKS[framework]
    latest = _latest_decisions(session, identity, team_id)
    controls = []
    for control_id, title, patterns in spec["controls"]:
        findings = []
        outcomes: set[str] = set()
        for release, workload, team, rules in latest:
            for rule in rules:
                if any(rule_matches(pattern, rule.rule_id) for pattern in patterns):
                    outcomes.add(rule.outcome)
                    if rule.outcome != "pass":
                        findings.append(
                            {
                                "workload_id": workload.id,
                                "workload_name": workload.name,
                                "team_name": team.name if team else None,
                                "release_id": release.id,
                                "rule_id": rule.rule_id,
                                "outcome": rule.outcome,
                                "message": rule.message,
                                "remediation": rule.remediation,
                            }
                        )
        if not outcomes:
            state = "no_evidence"
        elif "fail" in outcomes:
            state = "failing"
        elif "warn" in outcomes:
            state = "at_risk"
        else:
            state = "met"
        controls.append(
            {
                "id": control_id,
                "title": title,
                "rules": patterns,
                "status": state,
                "findings": findings,
            }
        )
    counts = {key: 0 for key in ("met", "at_risk", "failing", "no_evidence")}
    for control in controls:
        counts[control["status"]] += 1
    return {
        "framework": framework,
        "framework_name": spec["name"],
        "services_evaluated": len(latest),
        "counts": counts,
        "controls": controls,
        "disclaimer": (
            "An indicative mapping of VeriDeploy rule results to controls. It supports an "
            "assessment but is not a certification."
        ),
    }
