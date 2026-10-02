"""Map release-safety rules and platform checks to compliance controls (ADR 0028, ADR 0032).

The mapping is indicative: it shows which of VeriDeploy's rule results and platform checks
support a control, so teams know where their evidence stands. It is not a certification, and a
control can need more than VeriDeploy provides. Rules are matched by exact identifier or by a
pattern with ``*``.

A control's status combines the current decision of each service's latest release with its
platform checks (domain/platform_checks.py): failing when any mapped rule or check failed, at
risk when any warned, met when everything evaluated passed and no evidence when nothing did.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.domain import platform_checks, service
from verideploy.domain.models import Decision, Project, Release, RuleResult, Team, Workload

# Each control: (id, title, supporting rule patterns, supporting platform checks).
FRAMEWORKS: dict[str, dict] = {
    "nist-ssdf": {
        "name": "NIST SSDF (SP 800-218)",
        "controls": [
            (
                "PO.5.1",
                "Separate and protect each environment involved in software development",
                ["application.least_privilege_identity", "application.public_authentication"],
                [],
            ),
            (
                "PS.1.1",
                "Protect all forms of code from unauthorized access and tampering",
                ["secrets.none_detected", "artifact.signature_verified"],
                [],
            ),
            (
                "PS.2.1",
                "Make software integrity verification information available",
                ["artifact.signature_verified", "evidence.signature.*"],
                [],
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
                [],
            ),
            (
                "PW.7.2",
                "Review code and act on findings such as exposed secrets",
                ["secrets.none_detected", "evidence.secret_scan.*"],
                [],
            ),
            (
                "RV.1.1",
                "Gather information on vulnerabilities in the software and its components",
                ["vulnerabilities.*", "evidence.vulnerability_scan.*"],
                [],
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
                ["privileged_access", "mfa"],
            ),
            (
                "CC6.2",
                "Register, authorize and remove user access",
                [],
                ["access_revocation"],
            ),
            (
                "CC6.8",
                "Prevent or detect unauthorized or malicious software",
                [
                    "vulnerabilities.no_critical",
                    "secrets.none_detected",
                    "artifact.signature_verified",
                ],
                [],
            ),
            (
                "CC7.1",
                "Detect configuration changes and newly discovered vulnerabilities",
                ["vulnerabilities.*", "sbom.non_empty"],
                [],
            ),
            (
                "CC7.2",
                "Monitor system components for anomalies",
                [],
                ["monitoring_coverage", "alert_response", "audit_chain_intact"],
            ),
            (
                "CC8.1",
                "Authorize, test and approve changes before implementation",
                [
                    "artifact.provenance_verified",
                    "evidence.*.artifact_bound",
                    "agentic.high_impact_approval",
                ],
                ["separation_of_duties"],
            ),
        ],
    },
    "iso-27001": {
        "name": "ISO/IEC 27001:2022 Annex A",
        "controls": [
            (
                "5.9",
                "Inventory of information and other associated assets, with owners",
                ["sbom.non_empty", "evidence.sbom.*"],
                ["team_ownership"],
            ),
            (
                "5.15",
                "Access control",
                [
                    "application.public_authentication",
                    "mcp.remote_authorization",
                    "mcp.no_token_passthrough",
                ],
                ["access_revocation"],
            ),
            ("5.18", "Access rights", [], ["access_revocation", "privileged_access"]),
            ("5.33", "Protection of records", [], ["audit_chain_intact"]),
            ("8.2", "Privileged access rights", [], ["privileged_access"]),
            ("8.5", "Secure authentication", [], ["mfa"]),
            (
                "8.8",
                "Management of technical vulnerabilities",
                ["vulnerabilities.*", "evidence.vulnerability_scan.*"],
                [],
            ),
            (
                "8.9",
                "Configuration management",
                [
                    "application.least_privilege_identity",
                    "agentic.tools_declared",
                    "agent.memory_bounded",
                    "mcp.task_context_binding",
                ],
                [],
            ),
            ("8.15", "Logging", ["agentic.telemetry_enabled"], ["audit_chain_intact"]),
            ("8.16", "Monitoring activities", [], ["monitoring_coverage", "alert_response"]),
            (
                "8.25",
                "Secure development life cycle",
                [
                    "secrets.none_detected",
                    "artifact.provenance_verified",
                    "evidence.*.artifact_bound",
                ],
                [],
            ),
            (
                "8.29",
                "Security testing in development and acceptance",
                ["vulnerabilities.*", "secrets.none_detected", "evidence.secret_scan.*"],
                [],
            ),
            (
                "8.32",
                "Change management",
                ["artifact.provenance_verified", "agentic.high_impact_approval"],
                ["separation_of_duties"],
            ),
        ],
    },
    "pci-dss": {
        "name": "PCI DSS v4.0",
        "controls": [
            (
                "6.3.1",
                "Security vulnerabilities are identified and managed",
                ["vulnerabilities.*", "evidence.vulnerability_scan.*"],
                [],
            ),
            (
                "6.3.2",
                "An inventory of bespoke and third-party software components is maintained",
                ["sbom.non_empty", "evidence.sbom.*"],
                [],
            ),
            (
                "6.3.3",
                "Critical vulnerabilities are fixed before release",
                ["vulnerabilities.no_critical"],
                [],
            ),
            (
                "6.5.1",
                "Changes to system components are managed through change control",
                ["artifact.provenance_verified", "evidence.*.artifact_bound"],
                ["separation_of_duties"],
            ),
            (
                "7.2.1",
                "Access is assigned by least privilege",
                ["application.least_privilege_identity"],
                ["privileged_access"],
            ),
            (
                "8.2.5",
                "Access for terminated users is immediately revoked",
                [],
                ["access_revocation"],
            ),
            ("8.4.2", "Multi-factor authentication secures access", [], ["mfa"]),
            ("10.2.1", "Audit logs are enabled and active", [], ["audit_chain_intact"]),
            (
                "10.3.4",
                "Audit logs are protected by change detection",
                [],
                ["audit_chain_intact"],
            ),
            (
                "10.4.1",
                "Security events are reviewed",
                [],
                ["alert_response", "monitoring_coverage"],
            ),
            (
                "10.5.1",
                "Audit log history is kept for at least 12 months",
                [],
                ["audit_retention:365"],
            ),
        ],
    },
    "hipaa": {
        "name": "HIPAA Security Rule (45 CFR 164)",
        "controls": [
            (
                "164.308(a)(1)(ii)(D)",
                "Information system activity review",
                [],
                ["alert_response", "monitoring_coverage"],
            ),
            ("164.308(a)(3)(ii)(C)", "Termination procedures", [], ["access_revocation"]),
            (
                "164.308(a)(4)",
                "Information access management",
                ["application.least_privilege_identity"],
                ["privileged_access"],
            ),
            (
                "164.308(a)(5)(ii)(B)",
                "Protection from malicious software",
                [
                    "vulnerabilities.no_critical",
                    "secrets.none_detected",
                    "artifact.signature_verified",
                ],
                [],
            ),
            (
                "164.312(a)(1)",
                "Access control",
                [
                    "application.public_authentication",
                    "mcp.remote_authorization",
                    "mcp.no_token_passthrough",
                ],
                [],
            ),
            ("164.312(b)", "Audit controls", [], ["audit_chain_intact"]),
            (
                "164.312(c)(1)",
                "Integrity",
                ["artifact.signature_verified", "artifact.provenance_verified"],
                ["audit_chain_intact"],
            ),
            ("164.312(d)", "Person or entity authentication", [], ["mfa"]),
            (
                "164.316(b)(2)(i)",
                "Documentation is kept for six years",
                [],
                ["audit_retention:2190"],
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
                [],
            ),
            (
                "I.1.2(d)",
                "Protection from unauthorized access through access control",
                [
                    "application.public_authentication",
                    "mcp.remote_authorization",
                    "mcp.user_consent",
                ],
                [],
            ),
            (
                "I.1.2(f)",
                "Protect the integrity of programs and configuration",
                ["artifact.signature_verified", "artifact.provenance_verified"],
                [],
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
                [],
            ),
            (
                "I.1.2(l)",
                "Record and monitor relevant internal activity",
                ["agentic.telemetry_enabled"],
                ["audit_chain_intact"],
            ),
            (
                "I.2(1)",
                "Identify and document components, including an SBOM",
                ["sbom.non_empty", "evidence.sbom.*"],
                [],
            ),
        ],
    },
    "ai-governance": {
        "name": "EU AI Act and ISO/IEC 42001 (AI workloads)",
        # Only AI agents and MCP servers are assessed in this view.
        "workload_types": ("ai_agent", "mcp_server"),
        "note": (
            "Articles 9 to 15 of the EU AI Act are mandatory for high-risk AI systems; for "
            "others they describe good practice. Whether a system is high-risk depends on its "
            "use, which VeriDeploy does not assess."
        ),
        "controls": [
            (
                "AI Act Art. 9",
                "Risk management: identify and reduce risks before release",
                ["agentic.*", "agent.*", "mcp.*", "vulnerabilities.no_critical"],
                [],
            ),
            (
                "AI Act Art. 12",
                "Record-keeping: events are logged automatically",
                ["agentic.telemetry_enabled"],
                ["audit_chain_intact"],
            ),
            (
                "AI Act Art. 13",
                "Transparency: capabilities and tools are documented",
                ["agentic.tools_declared", "mcp.protocol_current"],
                [],
            ),
            (
                "AI Act Art. 14",
                "Human oversight of high-impact actions",
                ["agentic.high_impact_approval", "mcp.user_consent"],
                ["separation_of_duties"],
            ),
            (
                "AI Act Art. 15",
                "Accuracy, robustness and cybersecurity",
                [
                    "vulnerabilities.no_critical",
                    "artifact.signature_verified",
                    "mcp.remote_authorization",
                    "mcp.no_token_passthrough",
                    "mcp.task_context_binding",
                ],
                [],
            ),
            (
                "AI Act Art. 72",
                "Post-market monitoring of deployed AI systems",
                [],
                ["monitoring_coverage:agentic", "alert_response"],
            ),
            (
                "ISO 42001 A.6",
                "AI system life cycle: verify before deployment",
                ["artifact.provenance_verified", "evidence.*.artifact_bound"],
                ["separation_of_duties"],
            ),
            (
                "ISO 42001 A.7",
                "Data for AI systems: memory and data handling are bounded",
                ["agent.memory_bounded"],
                [],
            ),
        ],
    },
}


# A platform check's status counts like a rule outcome; no evidence adds nothing.
CHECK_OUTCOMES = {"met": {"pass"}, "at_risk": {"warn"}, "failing": {"fail"}, "no_evidence": set()}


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


def _latest_decisions(
    session: Session,
    identity: RequestIdentity,
    team_id: str | None,
    workload_types: tuple[str, ...] | None = None,
):
    """The current decision of each workload's newest evaluated release."""
    statement = (
        select(Release, Workload, Project, Team)
        .join(Workload, Workload.id == Release.workload_id)
        .join(Project, Project.id == Workload.project_id)
        .outerjoin(Team, Team.id == Project.team_id)
        .where(Release.tenant_id == identity.tenant_id)
        .order_by(Release.created_at.desc())
    )
    if workload_types:
        statement = statement.where(Workload.workload_type.in_(workload_types))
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
    latest = _latest_decisions(session, identity, team_id, spec.get("workload_types"))
    check_results = platform_checks.run_checks(
        session, identity, [check for *_, checks in spec["controls"] for check in checks]
    )
    controls = []
    for control_id, title, patterns, checks in spec["controls"]:
        findings = []
        outcomes: set[str] = set()
        for check in checks:
            outcomes |= CHECK_OUTCOMES[check_results[check]["status"]]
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
                "checks": [check_results[check] for check in checks],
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
        "scope": "AI agents and MCP servers" if spec.get("workload_types") else "All services",
        "note": spec.get("note"),
        "services_evaluated": len(latest),
        "counts": counts,
        "controls": controls,
        "platform_checks": list(check_results.values()),
        "disclaimer": (
            "An indicative mapping of VeriDeploy rule results and platform checks to controls. "
            "It supports an assessment but is not a certification."
        ),
    }
