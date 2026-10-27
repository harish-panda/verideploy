# VeriDeploy Report Sections: Conclusion and Appendices

**Project title:** VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads

These sections continue `docs/report/REQUESTED-SECTIONS.md`, which ends with chapter 7. The
conclusion fits one page. The appendices keep only what a reader needs in order to check or
rebuild the work, and are followed by the screenshot appendix. Every number, table and listing
was taken from the working system on 22 October 2026, and the commands that produce them are in
Appendix A. Commands and code are written as plain indented lines with no markup, so they can be
pasted straight into the report template and set to a monospace font.

## 8. Conclusion

### 8.1 The problem and the objectives

The project set out to answer one question about a release: what evidence supports the decision
to ship this exact artifact? In most pipelines that answer is spread across a scanner, a
registry, a chat approval and a deployment log, and nobody checks whether those pieces describe
the same image. A tag can move to a newer build while the reports still describe the older one,
so a green pipeline can be misleading.

Section 2 turned that question into seven objectives: keep one traceable record for each release
(SR-01); decide from current evidence bound to the exact artifact and explain every required
check (SR-02); stop blocked releases before deployment and unhealthy candidates during rollout
(SR-03); keep each tenant's data and actions separate (SR-04); cover applications, AI agents and
MCP servers in one release process (SR-05); record who did what, when and why (SR-06); and run
the whole demonstration on local, low-cost infrastructure (SR-07).

### 8.2 What was built and the technologies used

VeriDeploy keeps the scattered pieces in one record. A service is registered with a profile, a
release is submitted with its commit and image digest, and the scan reports are uploaded in the
formats the tools already produce. The system checks that each report belongs to that digest,
runs a versioned set of rules and returns approved, warning or blocked, with every rule result,
its reason and a fix. Only a current approved decision can start a deployment, and new evidence
cancels the previous decision. Approved releases go out through GitOps to a local Kubernetes
cluster with rolling, canary or blue-green delivery, and the runtime is watched after the
rollout. Teams, roles, an audit log, compliance reporting and monitoring were added around that
core, and the same release process was applied to an AI agent and an MCP server rather than only
described for them.

The control plane is a modular monolith written in Python 3.12 with FastAPI, SQLAlchemy and
Alembic migrations, storing data in SQLite locally and in PostgreSQL 17 for the integration
profile, where row-level security [2] enforces tenant separation in the database as well as the
application. The portal is React 19 [15] with TypeScript and Vite, using design tokens rather
than a CSS framework. Delivery uses Docker, a local Kubernetes [17] cluster created with kind,
manifests assembled by Kustomize, Argo CD [4] for GitOps reconciliation and Argo Rollouts [5]
for canary and blue-green traffic shifts with automated analysis. Evidence arrives in the
formats the standard tools emit: CycloneDX software bills of materials [16], Trivy [7]
vulnerability reports, Gitleaks [9] secret findings, Cosign [8] signature verification and SLSA
provenance [13]. Sign-in uses scrypt password hashing with time-based one-time codes following
RFC 6238 [11], and the MCP server [18] is built on the official SDK over Streamable HTTP, with
delegated access issued by RFC 8693 token exchange [6]. Everything runs from the standard
library where a dependency was avoidable.

### 8.3 Results against the objectives

The behaviour was checked rather than assumed. The API suite runs 278 tests, of which 272 pass
locally and 6 need the PostgreSQL profile, at 96 percent statement coverage; the portal adds 71
unit tests and 17 browser tests pass against the Kubernetes deployment. Table 8.1 states the
outcome for each objective.

| Objective | Result | Evidence |
| --- | --- | --- |
| SR-01 Release control | Met. Every release holds one record and one state machine from submission to outcome. | State-machine and lifecycle tests; Appendix G |
| SR-02 Evidence-based decision | Met. Reports are rejected unless they name the release digest; each rule returns a result, a reason and a fix. | Policy and normalizer tests; Appendix D |
| SR-03 Safe promotion | Met. A critical vulnerability, a leaked key and an unsigned image produced a blocked release with four named failures and no deployment; poor runtime health after a deploy aborted a canary and opened alerts naming the release to roll back. | Browser tests; Appendix E |
| SR-04 Tenant separation | Met. A request from another organization received the same "not found" as a request for something that does not exist, in the API and again under PostgreSQL row-level security. | Isolation tests under both databases |
| SR-05 Workload coverage | Met. One release process covers applications, AI agents and MCP servers, with extra profile rules for each; a 22-case red-team suite passes against the agent. | Workload-profile tests; red-team suite |
| SR-06 Auditability | Met. Events are sealed into a per-organization hash chain that detects edits, gaps, reordering and truncation, and can be verified offline from an export. | Audit-chain and tamper-detection tests |
| SR-07 Local operation | Met. The full seven-gate proof, including the cluster, GitOps and the PostgreSQL profile, runs on one laptop. | `final-proof.sh`; Appendix A |

*Table 8.1 — Outcome for each objective.*

The three scenarios the project aimed at all held: clean evidence produced an approved release
that a canary promoted; unsafe evidence blocked the release before any deployment; and an
unhealthy rollout stopped itself and recommended the rollback.

### 8.4 Limitations

These results come from controlled fixtures on one laptop, so they show that the method works
for the cases tested, not that it would catch everything in a real company. Logical tenancy is
not per-customer isolation. The rules are Python rather than a policy language, so changing them
is a code change. The identity provider, the scanners and the metrics stack are local stand-ins,
and the scanner reports are realistic samples rather than live tool output. The performance
figures come from a single machine, stuck-job recovery was proven by a unit test rather than
under sustained load, and the agent's pattern-based screening for injected instructions could
miss new wording, although its main protections do not depend on that screening. The project
does not demonstrate public-cloud availability, behaviour when a server fails, compliance
certification, or the coverage of a professional penetration test.

### 8.5 Future scope

Those limits are also the obvious next steps. Moving the rule pack to a policy engine such as
Open Policy Agent or Kyverno would let a security team change rules without a code change. An
external identity provider would replace the local sign-in. Pulling scan results directly from
the registry would close the gap between building an image and proving something about it, and
running the real scanners in the pipeline would replace the sample reports. An append-only
external store would make the audit chain harder to tamper with than a row in the same database,
and a managed Kubernetes cluster with a real metrics stack would test the rollout analysis under
traffic the laptop profile cannot produce.

None of that changes the idea the project set out to test, which held up well enough to build
on: one release, one set of evidence tied to one digest, and one decision that explains itself.

## References

Sources are numbered in the order of their first citation in the report.

[1] OWASP Foundation, "CI/CD Security Cheat Sheet," OWASP Cheat Sheet Series. [Online].
Available: https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html.
[Accessed: 27 October 2026].

[2] The PostgreSQL Global Development Group, "Row Security Policies," PostgreSQL 17
Documentation. [Online]. Available:
https://www.postgresql.org/docs/current/ddl-rowsecurity.html. [Accessed: 27 October 2026].

[3] Cybersecurity and Infrastructure Security Agency, "Minimum Elements for a Software Bill of
Materials," 2025. [Online]. Available:
https://www.cisa.gov/sites/default/files/2025-08/2025_CISA_SBOM_Minimum_Elements.pdf.
[Accessed: 27 October 2026].

[4] Argo Project, "Argo CD Documentation." [Online]. Available: https://argo-cd.readthedocs.io/.
[Accessed: 27 October 2026].

[5] Argo Project, "Argo Rollouts Documentation." [Online]. Available:
https://argoproj.github.io/argo-rollouts/. [Accessed: 27 October 2026].

[6] M. Jones, A. Nadalin, B. Campbell, J. Bradley and C. Mortimore, "OAuth 2.0 Token Exchange,"
RFC 8693, Internet Engineering Task Force, Jan. 2020. [Online]. Available:
https://www.rfc-editor.org/rfc/rfc8693. [Accessed: 27 October 2026].

[7] Aqua Security, "Trivy Documentation." [Online]. Available: https://trivy.dev/.
[Accessed: 27 October 2026].

[8] Sigstore, "Cosign Documentation." [Online]. Available: https://docs.sigstore.dev/cosign/.
[Accessed: 27 October 2026].

[9] Gitleaks, "Gitleaks: a tool for detecting secrets in source code." [Online]. Available:
https://github.com/gitleaks/gitleaks. [Accessed: 27 October 2026].

[10] National Institute of Standards and Technology, "Secure Software Development Framework
Version 1.1," NIST SP 800-218, Feb. 2022. [Online]. Available:
https://csrc.nist.gov/pubs/sp/800/218/final. [Accessed: 27 October 2026].

[11] D. M'Raihi, S. Machani, M. Pei and J. Rydell, "TOTP: Time-Based One-Time Password
Algorithm," RFC 6238, Internet Engineering Task Force, May 2011. [Online]. Available:
https://www.rfc-editor.org/rfc/rfc6238. [Accessed: 27 October 2026].

[12] Anchore, "Syft: a tool for generating software bills of materials." [Online]. Available:
https://github.com/anchore/syft. [Accessed: 27 October 2026].

[13] Open Source Security Foundation, "SLSA Specification." [Online]. Available:
https://slsa.dev/spec/. [Accessed: 27 October 2026].

[14] S. Ramírez, "FastAPI Documentation." [Online]. Available: https://fastapi.tiangolo.com/.
[Accessed: 27 October 2026].

[15] Meta Open Source, "React Documentation." [Online]. Available: https://react.dev/.
[Accessed: 27 October 2026].

[16] OWASP Foundation, "CycloneDX Bill of Materials Specification." [Online]. Available:
https://cyclonedx.org/specification/overview/. [Accessed: 27 October 2026].

[17] The Kubernetes Authors, "Multi-tenancy," Kubernetes Documentation. [Online]. Available:
https://kubernetes.io/docs/concepts/security/multi-tenancy/. [Accessed: 27 October 2026].

[18] Model Context Protocol, "Specification." [Online]. Available:
https://modelcontextprotocol.io/specification/. [Accessed: 27 October 2026].

[19] M. Jones, P. Hunt and A. Parecki, "OAuth 2.0 Protected Resource Metadata," RFC 9728,
Internet Engineering Task Force, 2025. [Online]. Available:
https://www.rfc-editor.org/rfc/rfc9728. [Accessed: 27 October 2026].

## Appendix A: Setting up and running the system

    # API and portal
    python3 -m venv .venv && .venv/bin/python -m pip install -e '.[dev]'
    .venv/bin/uvicorn verideploy.main:app --app-dir apps/api/src --reload   # localhost:8000, /docs
    cd apps/portal && npm install && npm run dev                            # localhost:5173

    # checks
    .venv/bin/ruff check . && .venv/bin/pytest --cov=verideploy
    cd apps/portal && npm run lint && npm run test && npm run build

    # full stack and Kubernetes
    docker compose up --build                   # Postgres + API + portal on 127.0.0.1:3000
    ./deploy/scripts/kind-up.sh                 # local cluster
    ./deploy/scripts/final-proof.sh             # the fail-closed seven-gate proof

The database is a file at `.local/data/verideploy.db`, upgraded on startup. There is no public
sign-up: a seeded super admin (`verideploy` / `admin@verideploy.local` / `VeriDeploy@Admin2026`)
creates organizations and their first admin. The figures in Appendix H come from a fictional
company on a throwaway database, so no demonstration data is touched:

    ./deploy/scripts/e2e-stack.sh                                   # API 8100, portal 5199
    .venv/bin/python deploy/scripts/seed_demo_company.py --base-url http://127.0.0.1:8100
    cd apps/portal && VERIDEPLOY_REPORT_SCREENSHOTS=1 \
      VERIDEPLOY_E2E_BASE_URL=http://127.0.0.1:5199 npx playwright test e2e/report-screenshots.spec.ts

## Appendix B: Database tables

Fourteen Alembic migrations build the schema, `0001_initial_schema` to `0014_two_step_sign_in`.
Table B.1 lists the 24 tables with the rows behind the figures. All except `tenants` and
`process_heartbeats` carry a `tenant_id` and are covered by PostgreSQL row-level security. The
database also holds the platform organization, so `tenants` is 2 and `users` is 13 for 12
members.

| Table | What it holds | Rows |
| --- | --- | --- |
| `tenants` / `tenant_controls` | Organizations, and their quotas, retention and policy switches | 2 / 2 |
| `users` | Members, password hashes, roles, two-step secrets | 13 |
| `teams` / `team_members` | Teams and their maintainers and members | 4 / 7 |
| `projects` | Projects and the team that owns them | 11 |
| `workloads` | Services with their application, agent or MCP profile | 13 |
| `releases` | One build: commit, digest, state, evidence revision | 15 |
| `evidence` | Normalized scan results and the original report | 72 |
| `decisions` / `rule_results` | One outcome per evidence revision, and each rule's result and fix | 14 / 266 |
| `audit_events` / `audit_chain_heads` | Sealed history and each chain's latest hash | 244 / 2 |
| `idempotency_records` | Request keys and their payload hash | 15 |
| `background_jobs` | Queued, running, succeeded and failed evaluations | 0 |
| `deployments` / `deployment_verifications` | Desired state sent to GitOps and the checks after it | 11 / 44 |
| `progressive_rollouts` | Canary and blue-green state and traffic share | 5 |
| `rollout_analyses` / `rollout_events` | Metric samples judged against objectives, and the actions taken | 5 / 11 |
| `monitor_targets` / `monitor_alerts` | Health URLs and objectives, and the alerts they raise | 11 / 3 |
| `metric_points` | Per-minute rollups of traffic, latency, errors and probes | 11,553 |
| `process_heartbeats` | API and worker processes reporting in | 1 |

*Table B.1: Database tables and the rows behind the figures*

## Appendix C: API endpoints

The API exposes 74 operations under `/api/v1`, plus `/health/live`, `/health/ready`, `/metrics`
and the generated `/docs`. Table C.1 groups them; `/docs` is the authority.

| Group | Count | Examples |
| --- | --- | --- |
| Sign-in and account | 10 | `POST /auth/login`, `POST /auth/password`, four `/auth/mfa/*` steps, `POST /auth/token-exchange` |
| Organizations and members | 11 | `GET/POST /organizations`, `GET/POST /users`, `GET/PATCH /tenant-controls` |
| Teams | 6 | `GET/POST /teams`, `POST/PATCH/DELETE /teams/{id}/members` |
| Projects and services | 6 | `GET/POST /projects`, `GET/POST /workloads`, `GET /workloads/{id}` |
| Releases and evidence | 16 | `GET/POST /releases`, `POST /releases/{id}/evaluate`, five typed evidence endpoints, `GET /releases/{id}/evidence-bundle` |
| Deployment and rollout | 10 | `POST /releases/{id}/deployments`, `POST /deployments/{id}/sync` and `/verify`, `POST /rollouts/{id}/actions` and `/approve` |
| Monitoring | 7 | `GET /monitoring/services` and `/alerts`, `PUT /workloads/{id}/monitor` |
| Audit, compliance and retention | 7 | `GET /audit-events` and `/verify`, `GET /compliance/report`, `POST /retention/apply` |
| Platform | 1 | `GET /system/status` |

*Table C.1: API operations by group*

Everywhere: a protected call carries a bearer session scoped to one organization, release
creation needs an `Idempotency-Key`, another organization's resource returns `404` rather than
`403`, and lists are paged with an `X-Total-Count` header.

## Appendix D: The policy rules

One rule pack, `phase5-workload-v1`, runs in a fixed order. Each rule returns pass, warn or fail
with a message built from the observed value, and a fix when it fails. One failure blocks the
release, a warning alone gives a warning decision, and missing evidence fails rather than being
skipped.

| Rule | What it checks | Severity |
| --- | --- | --- |
| `evidence.<kind>.available` | All five reports are present: SBOM, vulnerability, secret, signature, provenance | high |
| `evidence.<kind>.artifact_bound` | Each report is verified and names this release's digest | critical |
| `sbom.non_empty` | The SBOM lists components | high |
| `vulnerabilities.no_critical` | No critical vulnerabilities | critical |
| `vulnerabilities.high_review` | High findings warn rather than block | high |
| `secrets.none_detected` | No secrets found; the values are never stored | critical |
| `artifact.signature_verified` | The signature verifies against the digest | critical |
| `artifact.provenance_verified` | SLSA provenance verifies and names a builder | critical |
| `application.public_authentication` | A public application requires authentication | critical |
| `application.least_privilege_identity` | It runs as a named service account | high |
| `agentic.tools_declared` | Tools are declared up front | critical |
| `agentic.high_impact_approval` | Write or execute tools need human approval | critical |
| `agentic.telemetry_enabled` | Agent activity is observable | high |
| `agent.memory_bounded` | Persistent memory is bounded for restricted data | critical |
| `mcp.remote_authorization` | OAuth audience and issuer are validated | critical |
| `mcp.no_token_passthrough` | The caller's token is never forwarded | critical |
| `mcp.user_consent` | Tool calls ask for visible consent | high |
| `mcp.task_context_binding` | Tasks stay bound to their authorization | high |
| `mcp.protocol_current` | A current protocol version is declared | medium |

*Table D.1: Rules in `phase5-workload-v1`*

The first sixteen apply to every workload and the rest depend on its type: an application
release is judged by 18 rules, an MCP server release by 24.

## Appendix E: Sample input and output

Real exchanges from a running API; long values are shortened with `…`.

**E.1 Submit a release.** It needs a commit, an immutable digest and a key that makes the
request safe to retry.

    POST /api/v1/releases    Idempotency-Key: fc6657ab-2a03-4263-946a-f2629f2f6740
    { "workload_id": "f20ebf03-…", "commit_sha": "a1a1a1…a1", "artifact_digest": "sha256:9f9f…9f" }

    201 Created
    { "id": "3c386f7d-…", "state": "evidence_pending", "evidence_revision": 0,
      "created_by": "maya.chen@brightpath.test", "created_at": "2026-10-21T19:44:42.732578" }

**E.2 Upload a scan report.** The raw Trivy JSON goes in; the counts the rules need come out,
with the original report kept beside them.

    POST /api/v1/releases/3c386f7d-…/evidence/vulnerabilities
    { "subject_digest": "sha256:9f9f…9f", "tool_version": "0.69.1",
      "report": { "SchemaVersion": 2, "ArtifactName": "ghcr.io/example/appendix",
        "Results": [ { "Vulnerabilities": [ { "VulnerabilityID": "CVE-2026-0001",
          "Severity": "CRITICAL", "PkgName": "libdemo", "FixedVersion": "1.0.1" } ] } ] } }

    200 OK
    { "kind": "vulnerability_scan", "status": "fail", "source": "trivy", "integrity_verified": true,
      "content_hash": "73569632…", "subject_digest": "sha256:9f9f…9f",
      "payload": { "critical": 1, "high": 0, "total": 1, "fixable": 1, "raw_report": { … } } }

**E.3 The decision.** Payment Gateway 2.4.0 has all five reports and is blocked by what they
say. Of its 18 rule results, the three failures are shown here.

    { "policy_version": "phase5-workload-v1", "evidence_revision": 5, "outcome": "blocked",
      "summary": "One or more mandatory release-safety gates failed.",
      "rule_results": [
        { "rule_id": "vulnerabilities.no_critical", "outcome": "fail", "message": "Critical vulnerabilities: 1",
          "remediation": "Patch or replace affected dependencies and rebuild the artifact." },
        { "rule_id": "secrets.none_detected", "outcome": "fail", "message": "Secret findings: 1",
          "remediation": "Revoke exposed credentials, remove them and rotate history as required." },
        { "rule_id": "artifact.signature_verified", "outcome": "fail", "message": "Artifact signature is not verified",
          "remediation": "Sign the immutable digest with an allowed identity." } ] }

**E.4 Retrying and guessing.** The same key with the same body returns the same release, the
same key with a different body is refused, and another organization's identifier looks like one
that does not exist.

    POST /releases  (key K, body B)   → 201  id 463b80af-…
    POST /releases  (key K, body B)   → 201  id 463b80af-…   the same release, not a second one
    POST /releases  (key K, body B')  → 409  {"code": "idempotency_key_reused", …}
    GET  /releases/{another org's id} → 404  {"detail": "Release not found"}

## Appendix F: Code extracts

**F.1 The release state machine** (`domain/lifecycle.py`). A terminal state is left only by
returning to `evidence_pending`, which is how new evidence cancels an old approval.

    ALLOWED_TRANSITIONS: dict[ReleaseState, frozenset[ReleaseState]] = {
        ReleaseState.EVIDENCE_PENDING: frozenset({ReleaseState.EVALUATING}),
        ReleaseState.EVALUATING: frozenset(
            {ReleaseState.APPROVED, ReleaseState.WARNING, ReleaseState.BLOCKED}
        ),
        ReleaseState.APPROVED: frozenset({ReleaseState.EVIDENCE_PENDING}),
        ReleaseState.WARNING: frozenset({ReleaseState.EVIDENCE_PENDING}),
        ReleaseState.BLOCKED: frozenset({ReleaseState.EVIDENCE_PENDING}),
    }

**F.2 Binding evidence, then deciding** (`domain/policy.py`). A report counts only if it was
verified and names this digest. Nothing is averaged into a score: one failure blocks.

    bound = bool(
        item and item.integrity_verified
        and item.subject_digest == artifact_digest and item.content_hash
    )
    ...
    if any(rule.outcome == RuleOutcome.FAIL for rule in rules):
        return DecisionOutcome.BLOCKED, rules
    if any(rule.outcome == RuleOutcome.WARN for rule in rules):
        return DecisionOutcome.WARNING, rules
    return DecisionOutcome.APPROVED, rules

**F.3 Hashing an audit event** (`security/audit_chain.py`). Each event is hashed with the one
before it, so a changed or deleted row breaks the chain. The formula is frozen at version 1.

    canonical = {
        "v": CHAIN_VERSION, "tenant_id": …, "sequence": …, "id": …, "actor_id": …, "action": …,
        "target_type": …, "target_id": …, "outcome": …, "details": fields["details"] or {},
        "occurred_at": canonical_time(fields["occurred_at"]), "previous_hash": previous_hash,
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(encoded.encode()).hexdigest()

**F.4 Tenant isolation in the database** (`migrations/versions/0008_agentic_tenant_hardening.py`).
On PostgreSQL the database enforces the boundary a second time, below the application.

    for table_name in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {table_name}_tenant_isolation ON {table_name} "
            "USING (tenant_id = current_setting('verideploy.tenant_id', true)) "
            "WITH CHECK (tenant_id = current_setting('verideploy.tenant_id', true))"
        )

## Appendix G: Test results

`.venv/bin/pytest --cov=verideploy` on 22 October 2026: **272 passed, 6 skipped** (those need
PostgreSQL), **96 percent coverage** over 5,109 statements in 24 files. The portal adds 71
component tests and 17 Playwright scenarios.

| Area | Tests | Covers |
| --- | --- | --- |
| Releases, lifecycle, API contract | 58 | Validation, state transitions, paging, jobs, inbox |
| Sign-in, roles and two-step | 39 | Passwords, member management, TOTP, recovery codes |
| Agent and MCP safety | 33 | Token audience and exchange, consent, injection screening |
| Supply-chain evidence | 29 | CycloneDX, Trivy, Gitleaks, Cosign and SLSA normalizers |
| Monitoring and platform checks | 29 | Collection, rollups, objectives, alerts |
| Teams, tenancy and quotas | 27 | Ownership, refusals, cross-organization access |
| Delivery, rollout and rollback | 22 | Eligibility, digest pinning, canary analysis |
| Database and operations | 22 | Migrations, PostgreSQL RLS, backup, worker, seeding |
| Audit, retention, legal hold | 19 | Chain sealing and verification, pruning, export |
| **Total** | **278** | 272 pass locally; 6 need PostgreSQL |

*Table G.1: API tests by area*

## Appendix H: Screenshots of the system

The figures are in `docs/evidence/screenshots/report/`: full-page captures of the running
portal against the seeded demo company. The signed-in person is the organization admin unless
the caption says otherwise.

| Figure | File | What it shows |
| --- | --- | --- |
| H.1 | `01-sign-in.png` | Sign-in with organization, email and password; no public sign-up |
| H.2 | `02-overview.png` | The organization at a glance: 11 approved, 2 blocked, 1 needs review, 1 waiting for scans |
| H.3 | `03-inbox.png` | What is waiting on a person, oldest first, each item saying who can act |
| H.4 | `04-releases.png` | Every release with its service, team, scans and decision |
| H.5 | `05-release-blocked-supply-chain.png` | Payment Gateway 2.4.0: blocked by a critical CVE, a leaked key and an unsigned image, with a fix for each |
| H.6 | `06-release-blocked-mcp.png` | Legacy Inventory MCP: blocked by the MCP rules — token passthrough, no audience check, unguarded write tool |
| H.7 | `07-release-approved.png` | Checkout API: 18 checks passed, canary promoted to 100 percent, deployment healthy |
| H.8 | `08-release-warning.png` | Fraud Scoring: gates passed but two high findings remain, so it needs review and cannot deploy |
| H.9 | `09-compare.png` | The running Payment Gateway release beside its blocked successor; four rules changed outcome |
| H.10 | `10-services.png` | The service catalog: owning team, workload type, latest release |
| H.11 | `11-monitoring.png` | Every monitored service with availability, latency and error rate |
| H.12 | `12-service-detail.png` | Search Service after a bad deploy: 24-hour charts, the deploy marker, a rollback recommendation |
| H.13 | `13-alerts.png` | Open alerts, each attributed to the release before them |
| H.14 | `14-teams.png` | Teams, their maintainers and the services they own |
| H.15 | `15-team-detail.png` | The Payments team: members, services, recent releases |
| H.16 | `16-members.png` | Member management: roles, status, deactivation |
| H.17 | `17-compliance.png` | NIST SSDF controls mapped to rule results, failing controls named |
| H.18 | `18-audit-log.png` | 235 sealed events with their seal numbers, integrity check and export |
| H.19 | `19-runtime-lab.png` | The live agent answering through the MCP server, with its tool trace and safety checks |
| H.20 | `20-settings.png` | Organization and account settings, including two-step sign-in |
| H.21 | `21-system.png` | Platform operations as the super admin: migration, queue, sealing, processes |
| H.22 | `22-developer-overview.png` | The same organization seen by a developer, with fewer admin sections |
| H.23 | `23-developer-inbox.png` | A developer's inbox: a rollout they requested and may not promote themselves |
| H.24 | `24-organizations.png` | The super admin's list, where organizations and their first admin are created |

*Table H.1: Screenshots*

Figures H.5 to H.8 cover every decision the policy can produce, and H.12 to H.13 the case a
pre-deployment gate cannot catch.
