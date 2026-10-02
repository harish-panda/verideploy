# ADR 0032: Platform Checks, ISO 27001, PCI DSS, HIPAA and an AI Governance View

- **Status:** Accepted
- **Date:** 2026-10-02
- **Owner:** Harish
- **Extends:** ADR 0028 (audit chain, retention and compliance)

## Context

The Compliance page mapped release-rule results to NIST SSDF, SOC 2 and the EU CRA. Customers
also ask about ISO/IEC 27001, PCI DSS and HIPAA. Those frameworks care as much about how the
platform behaves as about what each image passed:

- whether the audit trail is intact and kept long enough
- whether access is revoked when someone leaves
- whether privileged access is limited
- whether changes are approved by someone else
- whether deployed services are watched

VeriDeploy already enforces most of this, but the page could not show it. The agent and MCP
rules also had no AI-specific framework to report against.

## Decision

- **Platform checks** (`domain/platform_checks.py`) read the organization's own records. Each
  returns met, at risk, failing or no evidence with a plain explanation:
  - `audit_chain_intact`: re-verifies the hash chain without recording a new event
    (`governance.check_chain`)
  - `audit_retention:<days>`: the configured audit retention against a framework's period:
    365 days for PCI DSS 10.5.1, 2190 days (six years) for HIPAA 164.316
  - `separation_of_duties`: every manual promotion was approved by someone other than the
    release author
  - `access_revocation`: deactivations and refused sign-ins, enforced on every request
  - `privileged_access`: at risk when more than two admins and more than a fifth of active
    members are admins
  - `team_ownership`: projects without an owning team
  - `monitoring_coverage[:agentic]`: deployed services without an enabled monitor target
  - `alert_response`: open alerts left unacknowledged for more than a day
  - `mfa`: always failing at first, because VeriDeploy had no multi-factor authentication.
    Since ADR 0033 it reads real enrollment and the organization's requirement.
- **Controls combine both kinds of evidence.** A control is failing when any rule or check
  failed, at risk when any warned, met when everything evaluated passed, and no evidence when
  nothing did. A check with no evidence adds nothing.
- **New frameworks:**
  - ISO/IEC 27001:2022 Annex A: 13 controls
  - PCI DSS v4.0: 11 controls
  - HIPAA Security Rule: 9 safeguards
  - SOC 2 gains CC6.2 (user access) and CC7.2 (anomaly monitoring), and CC6.1 now includes MFA
  - EU CRA I.1.2(l) also rests on the verified audit chain
- **AI governance view** (`ai-governance`): EU AI Act Articles 9, 12, 13, 14, 15 and 72, and
  ISO/IEC 42001 Annex A.6 and A.7.
  - It assesses only AI agents and MCP servers.
  - It states that Articles 9 to 15 are mandatory only for high-risk systems, which depends on
    use and is not something VeriDeploy assesses.
- **MFA is reported as failing, not hidden.** Showing these controls as met or "not
  applicable" would mislead an assessor.
- **GDPR is documentation, not a mapping.** GDPR is about processing personal data, not
  releasing software. VeriDeploy's own position (what it holds, retention, and the
  erasure-versus-audit-chain conflict with its pseudonymisation design) is in
  `docs/LIMITATIONS.md` and threat T17.
- **Compliance views record nothing.** Viewing a report seals pending events but writes no
  audit event. Only an explicit **Verify integrity** is audited.

## Alternatives Considered

- **Map GDPR articles to rules.** Rejected: almost no rule bears on personal data, so the page
  would show mostly "no evidence" and suggest a coverage that is not there.
- **Treat MFA as not applicable.** Rejected: every one of these frameworks expects it.
- **Compute checks in a background job.** Rejected: the checks are a few indexed queries
  plus the chain verification, which the page already ran on demand. Reports stay current
  without a new job.

## Consequences

- An assessor sees, per control, both the failing releases and the platform behaviour behind
  each result, each with a reason.
- Every organization shows MFA failing until MFA exists, which is the honest state.
- The mapping is still indicative, not a certification. Control wording is summarised, and a
  control can need more than VeriDeploy provides.

## Validation

- `apps/api/tests/test_platform_checks.py`:
  - every new framework, and MFA failing everywhere it applies
  - reports recording no audit events
  - HIPAA's six-year retention going from at risk to met when the setting is raised
  - an approval by someone else meeting separation of duties, with other organizations seeing
    none of it
  - privileged access and deactivation following member changes
  - ownership, monitoring coverage and a stale alert moving between states
  - the AI view assessing only AI workloads
- `apps/api/tests/test_governance.py` was updated for SOC 2's six controls and EU CRA (l).
- Portal tests cover the new tabs, the platform-checks card, a failing MFA control's finding
  and the AI view's scope note.
- Checked live on the Brightpath demo company:
  - 356 sealed events verified
  - 2 promotions approved by someone else
  - 3 shared projects flagged
  - Legacy Inventory MCP failing AI Act Articles 9, 14 and 15
