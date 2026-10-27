# Project Status

**Last updated:** 2026-09-30
**Current phase:** Phase 6 engineering and content pack complete; student-owned finalization pending
**Coding status:** Feature freeze lifted by Harish on 2026-09-27 for the post-freeze enterprise roadmap; phase A (ADR 0025), monitoring (ADR 0026), phase B (ADR 0027), phase C (ADR 0028), phase E (ADR 0029) and phase F (ADR 0030) complete; the roadmap is finished
**Development mode:** Learner-led pairing; Codex acts as senior engineer, teacher and reviewer
**Repository:** `main`, connected to `origin`

## Completed

- Final title selected.
- Repository initialized and connected to GitHub.
- Codex-oriented instructions and documentation structure added.
- Purpose, abstract, objectives, MVP, and demonstration defined.
- Roadmap and university timeline established.
- Requirements, scope, data model, lifecycle, threat model, API and portal contracts completed.
- Twenty architecture decisions accepted.
- Resource, testing, evidence, risk and report plans completed.
- Six version-controlled diagrams completed.

## Phase 1 Completed So Far

- Python 3.12/FastAPI project and modular domain structure
- SQLAlchemy models for tenants, projects, workloads, releases, evidence, decisions, rules and audit events
- Development tenant/actor identity boundary
- Tenant-scoped project, workload, release, evidence, decision and audit APIs
- Deterministic Phase 1 policy with approved, warning and blocked outcomes
- Fail-closed missing evidence behavior and rule-level remediation
- Dockerfile, PostgreSQL Compose configuration and GitHub Actions CI
- Sixty-three passing tests with 96% statement coverage across APIs, identity, RBAC, policies, lifecycle, jobs, concurrency, isolation, recovery and migrations
- Duplicate tenant/project/release conflicts return explainable `409` responses instead of unhandled `500` errors
- Kind-specific evidence payload validation rejects missing, wrong-type and negative values
- Alembic initial schema with upgrade, parity, downgrade and re-upgrade validation
- Existing local database backed up, schema-checked and stamped at `0001_initial_schema`
- Evidence revisions invalidate stale decisions, and repeat evaluation reuses the decision for an unchanged evidence snapshot
- Release creation requires a tenant-scoped idempotency key; identical and concurrent retries reuse one release while mismatched reuse returns `409`
- OIDC-compatible bearer adapter validates signature, issuer, audience, expiry, subject, tenant and role; endpoint RBAC denies unauthorized mutations
- Durable evaluation jobs expose queued, running, succeeded and failed states; the local dispatcher redacts failure details and retains tenant-scoped status
- PostgreSQL 17 migration, schema parity, approved-decision flow and cross-tenant denial passed in the disposable integration profile
- Responsive React/TypeScript portal demonstrates safe and blocked releases, explanations, remediation, evidence and audit history
- Presentation-quality Bento Box portal uses the VeriDeploy logo palette, accessible light and dark themes, medium 52-pixel form controls, contextual navigation and a GitLab-inspired release-safety pipeline
- Live Chrome test drove the portal through the real FastAPI, SQLite, job and policy stack; OpenAPI and screenshots are retained as evidence
- Persistent local SQLite data profile with tested backup and restore commands
- Initial transparent VeriDeploy brand logo added for the portal, README, report and presentation

## Phase 2 Completed

- Syft CycloneDX 1.5/1.6 SBOM ingestion with producer validation, component counts, raw report retention and artifact binding
- Trivy JSON vulnerability ingestion with severity/fixability counts and critical-vulnerability blocking
- Gitleaks JSON ingestion with redacted findings so secret values and match text are never stored
- Cosign verification result ingestion with digest matching and explicit unsigned/identity/verification failure reasons
- SLSA v1 in-toto provenance ingestion with builder and subject validation
- Evidence metadata migration `0005_supply_chain_evidence` and integrity-aware API schemas
- Versioned `phase2-v1` policy with stable rule ordering, artifact-bound evidence checks, provenance/signature checks and remediation text
- Deterministic evidence bundle endpoint with current-revision guard and tenant isolation
- Phase 2 scanner tests, unsafe-condition blocking tests, bundle determinism tests and migration parity checks
- Read-only CI supply-chain contract job that builds the image and runs the complete Phase 2 proof suite

## Phase 3 Completed

- Deployment and runtime verification models with migration `0006_deployments`
- Delivery API that accepts only current approved releases and emits a deterministic GitOps revision
- Digest-pinned desired Deployment manifest with bounded RollingUpdate, readiness/liveness probes and resource limits
- GitOps sync callback and runtime verification endpoints for rollout, readiness, image digest and telemetry checks
- Degraded deployment evidence retained when readiness or observed digest checks fail
- Label-free Prometheus metrics endpoint for releases, decisions and deployment health
- Resource-limited kind cluster configuration for one control-plane node
- Kustomize base and local overlay with namespace, quota, PVC, API Deployment, NodePort Service and Prometheus scrape annotations
- Argo CD Application manifest pointing to the Git-managed local overlay with safe non-pruning sync
- Pinned Argo CD v3.5.2 non-HA profile installed with seven ready components and a verified local HTTPS UI endpoint
- Live private-repository reconciliation proved `Synced`, `Healthy` and `Succeeded` at Git revision `f9b7de0`
- Build, kind-load, apply, verify and rollback scripts
- Real local proof: kind cluster ready, image loaded, PVC bound, API rollout `1/1`, readiness and metrics successful
- Final-report transcript retains rollout, PVC, readiness and label-free metrics output
- Portal GitOps/runtime panel and safe-scenario delivery flow
- Docker image corrected to include Alembic configuration and migrations for first-boot schema creation

## Remaining Phase 3 Sign-Off

- Harish completes the Phase 3 explanation review in `docs/learning/LEARNING-LOG.md`
- Phase 4 engineering is already complete; this review remains a learner-owned documentation gate

## Phase 4 Completed

- Rolling, canary and blue-green desired manifests with digest pinning and rollback windows
- Progressive rollout, immutable metric analysis and operator event models with migration `0007_progressive_rollouts`
- Fail-closed SLO evaluation for error rate, p95 latency, availability and minimum sample count
- Automatic safe promotion, automatic unsafe abort and explicit stable-digest rollback
- Pause, resume, abort and rollback transition guards with reasons and audit events
- Manual promotion RBAC and separation of duties between release creator and approver
- Release detail and portal visualization for strategy, traffic, step, thresholds and decision reason
- Prometheus AnalysisTemplate plus Kustomize canary and blue-green examples
- Pinned Argo Rollouts v1.10.0 installer using server-side apply for large CRDs
- Live kind proof: controller `1/1`, both Rollouts `2/2` Available, server-side validation passed
- Phase 4 resource profile increased only the namespace ceiling to support stable/candidate surge
- Live API upgraded to migration `0007`; readiness and rollout metrics pass on port `30080`
- Full API gate: 115 passed, 1 optional PostgreSQL test skipped, 96% statement coverage
- Portal gate: 4 component tests and production build passed
- Full live Chrome flow: promoted canary, aborted canary and pre-deployment blocked release; 5 browser tests passed

## Remaining Phase 4 Sign-Off

- Harish completes L-17 through L-19 in `docs/learning/LEARNING-LOG.md`
- Record the strategy comparison and rollback narration for the final report
- Phase 5 engineering is complete; this review remains a learner-owned documentation gate

## Phase 5 Completed

- Strict, versioned profiles for applications, AI agents and MCP servers
- Declared capabilities, tools, access modes, scopes, endpoints, secret references and memory
- Workload-specific `phase5-workload-v1` rules with named remediation
- High-impact human approval, bounded agent memory and required agentic telemetry
- MCP 2026-07-28, HTTPS, OAuth audience/issuer validation, no token passthrough, consent and task binding
- Tenant-scoped workload list/detail APIs and workload context in release detail
- Tenant-admin quotas for projects, workloads and releases with explainable `409` failures
- Read-only retention preview so evidence is never silently destroyed
- PostgreSQL RLS policies on every tenant-owned table and a passing non-owner role isolation test
- Three API-compatible workload profile samples
- Portal profile panel plus application, agent and MCP demonstration paths
- Full local gate: 123 passed, 2 optional PostgreSQL tests skipped, 96% coverage
- Disposable PostgreSQL gate: 2 passed, including migration parity and RLS isolation
- Portal gate: lint, 5 component tests and production build passed
- Live Chrome gate: 5 tests passed with retained AI-agent and MCP screenshots

## Phase 6 Completed

- Fail-closed seven-gate proof script covering API, portal, manifests, live kind, Argo CD,
  PostgreSQL RLS and tracked credential hygiene
- Final proof: 133 API tests passed, 2 skipped, 96 percent coverage; 6 portal tests,
  lint and production build passed
- Live cluster proof: API `1/1`, PVC `Bound`, readiness and metrics passed
- Argo CD application proved `Synced` and `Healthy`
- Final deployment diagram and completed evidence index
- Complete report content source, limitations, viva guide and eight-minute demo runbook
- Plain-language abstract, introduction, requirements analysis with UML diagrams, and module descriptions in `docs/report/REQUESTED-SECTIONS.md`
- Safe setup, backup, stop and explicitly destructive cleanup instructions
- Final presentation content plus editable Figma Slides options
- ADR 0019 freezes features and separates verified implementation from proposed extensions
- Separate FastAPI control-plane, bounded-agent and MCP-server processes in Compose and kind
- Official MCP SDK v2 Streamable HTTP tool discovery and structured read-only calls
- Portal live-workload cards, agent trace and retained three-workload browser proof
- ADR 0020 documents the post-freeze extension and its safety boundary
- Argo CD reconciliation of the new workload manifests awaits an authorized Git push; direct
  local Kustomize and Kubernetes verification already pass

## Post-Freeze Portal Sign-In (2026-09-26)

- Development-only `POST /api/v1/auth/login` mints a signed HS256 token for an existing
  tenant, actor and role, and returns `404` outside `development`
- `GET /api/v1/auth/me` reports the resolved identity so a restored session can be checked
- Portal sign-in screen with a role selector, a separate tenant-creation tab, real sign-out,
  token expiry handling and `401` recovery
- The portal now sends `Authorization: Bearer` and falls back to development headers only for
  a stored session that predates this change
- Each sign-in is recorded in the audit trail as `auth.login`
- No credential store, dependency, migration or new table was added; external OIDC stays
  deferred
- ADR 0021 records the decision and its development-only boundary
- Gates after the change: 141 API tests passed, 2 skipped, 96 percent coverage; 10 portal
  tests, lint and production build passed; 4 mocked browser tests passed
- Superseded the same day by password sign-in (below)

## Post-Freeze Password Sign-In (2026-09-26)

- Explicitly requested by Harish as a freeze override; ADR 0022 supersedes ADR 0021
- New tenant-owned `users` table (migration `0009_tenant_users`) with PostgreSQL RLS and
  standard-library scrypt password hashes; no new dependency or service
- `POST /api/v1/auth/signup` creates a tenant and its first tenant admin;
  `POST /api/v1/auth/login` takes tenant slug, email and password in every environment;
  the credential-less development login is removed
- `GET`/`POST /api/v1/users` let tenant admins list and add members as tenant admin,
  developer, approver or viewer
- Identical `401` for unknown tenant, unknown email or wrong password; sign-up, sign-in,
  failed sign-in and member creation are audited
- The API refuses to start outside `development` with the default HS256 signing secret
- Portal: tenant/email/password sign-in, tenant creation with an admin account, an admin-only
  Team panel, and tokenless legacy sessions are discarded
- Not implemented: password reset or change, member removal, lockout, rate limiting, token
  revocation, email verification
- Gates after the change: 147 API tests passed, 2 PostgreSQL tests skipped in the default run
  and passing against the integration database, 96 percent coverage; 13 portal tests, lint
  and production build passed; 4 mocked browser tests passed; the flow was also driven live in
  Chrome against a scratch database

## Post-Freeze SaaS Portal Redesign (2026-09-26)

- Explicitly requested by Harish; ADR 0023 records the decision and
  `docs/ux/DESIGN-SYSTEM.md` the new system
- Split-screen sign-in with password reveal; persistent sidebar with tenant card and account
  menu; sticky top bar with breadcrumbs, environment, data freshness and theme toggle
- Routed pages: Overview, Releases (status tabs, search, table), Release detail (identity
  header, pipeline, filterable policy rules, evidence table, workload and delivery sidebar),
  Audit log (search and outcome filter), Runtime lab and Settings (tenant, session, members)
- Demonstration scenarios moved to a top-bar menu shown only to roles that can create
  releases; results open the release page with a toast
- Members are managed in a table with an accessible add-member dialog
- Fixed API UTC timestamps being displayed as local time
- No API, dependency or service change; hash routing is implemented in the portal
- Gates after the change: 16 portal unit tests, lint and production build passed; 4 mocked
  browser tests passed; the live browser flow passed every release scenario against a scratch
  API and stopped only at the runtime-lab check because the agent and MCP services were not
  running
- Retained `docs/evidence/screenshots/phase1-*` and live-flow screenshots show the previous
  layout and must be regenerated in the next proof run

## Post-Freeze Admin-Created Organizations (2026-09-26)

- Explicitly requested by Harish; ADR 0024
- Public sign-up removed; only a super admin (`platform_admin`) creates organizations with
  their first admin (`/api/v1/organizations`); `POST /api/v1/tenants` now also requires it
- Default super admin seeded on first startup: organization `verideploy`,
  `admin@verideploy.local`, password `VeriDeploy@Admin2026` in development only; other
  environments seed only with an operator-supplied password
- Users can change their password (`POST /api/v1/auth/password`, Settings page)
- Portal wording simplified: Organization, short name, Admin, Super admin, security scans,
  Services, Run demo; new Members and Organizations pages; API field names unchanged
- Fixed Alembic logging configuration disabling uvicorn and application logs at startup
- Gates after the change: 153 API tests passed, 2 PostgreSQL tests passed against the
  integration database, 96 percent coverage; 17 portal tests, lint and build passed; 4 mocked
  browser tests passed; the live browser flow passed super-admin sign-in, organization
  creation, organization-admin sign-in and every release scenario, stopping only at the
  Services check because the agent and MCP processes were not running

## Portal Controls Refinement (2026-09-26)

- Underline filter tabs with status-tinted counts on Releases, Audit log and policy checks
- Sortable columns and pagination on Releases and Audit log; audit events use plain names
- Styled selects; the member role picker is a radio-card list with an Admin warning
- Security scan table no longer wraps or scrolls in the release page
- Services page checks health on open, shows when it last checked, and lists the exact start
  commands for whichever services are offline; the live browser flow now passes end to end,
  including the agent-to-MCP step
- Table pages fit the window with in-card scrolling and pinned headers; denser rows and compact
  audit timestamps; Overview gains role-aware Quick actions and a scrolling activity feed;
  Organizations gains search and a count; opaque top bar
- Gates: 19 portal unit tests, lint and build passed; 4 mocked browser tests passed

## Post-Freeze Enterprise Roadmap, Phase A: Teams and Service Ownership (2026-09-27)

- Explicitly requested by Harish, who approved a six-phase roadmap: A teams and service
  ownership, B portal and UX, C audit, retention and compliance, D observability (Prometheus
  and Grafana as an optional compose profile), E scale, reliability and deployment, F agent
  and MCP extension. ADR 0025 records phase A
- Migration `0010_teams_and_ownership`: `teams` and `team_members` with PostgreSQL RLS,
  nullable `projects.team_id`, `users.is_active`, `tenants.status` and
  `tenant_controls.require_team_ownership`; existing projects become shared, so behavior is
  unchanged until an admin assigns owners
- Developers can only change their own team's services on every write path; refusals are
  `403` and audited as `project.change_denied`; admins, approvers, viewers and CI are not
  team-scoped; reads stay organization-wide
- Admins change roles and deactivate members; super admins suspend and reactivate other
  organizations; both take effect on the next request and are refused at sign-in with a reason
- Team-owned deployments default to namespace `vd-<organization>-<team>`
- Portal: Services catalog, Teams and team pages, member role and status actions, organization
  suspension, team ownership policy in Settings, consequence-listing confirmations; the
  runtime lab moved to `#/runtime`; shared data refetches when Overview, Releases or Audit
  log opens; sign-out clears toasts
- Gates: 169 API tests passed, 2 PostgreSQL tests passed against the integration database,
  97 percent coverage, lint and format clean; 32 portal tests, lint, type check and build
  passed; the migration upgraded a copy of the local database without foreign-key errors;
  a live browser walkthrough passed the super-admin, org-admin, maintainer and developer
  flows at desktop and mobile widths in both themes
- Not yet done: the live Playwright proof run and `FINAL-VERIFICATION.md` were not
  regenerated; team-scoped CI accounts and per-team cluster namespaces are open

## Post-Freeze Enterprise Roadmap: Release-Aware Service Monitoring (2026-09-27)

- Requested by Harish, who chose built-in collection with Prometheus optional and moved it
  ahead of phase B; it replaces roadmap phase D. ADR 0026 records the design
- Migration `0011_service_monitoring`: `monitor_targets`, `metric_points` and
  `monitor_alerts`, all with PostgreSQL RLS
- The API, agent and MCP server serve Prometheus-format request and process metrics; the
  Argo Rollouts analysis template's metric names now exist
- The built-in collector probes and scrapes allowlisted URLs every 30 seconds with per-target
  leases and restart detection; services and pipelines can also push intervals
- Availability, p95 latency and error-rate objectives per service; alerts open, update and
  resolve automatically, recommend rolling back a release deployed in the previous 30
  minutes, can be acknowledged and are audited as `system:monitor`
- Portal: Monitoring page (health grid, alerts), service page (objectives, error budget, seven
  charts with deploy markers, data table, settings), "Monitor the runtime lab", runtime health
  link on releases; demo releases push labelled load-generator telemetry
- Optional `observability` compose profile with Prometheus and Grafana and a provisioned
  dashboard
- Gates: 191 API tests passed, 3 PostgreSQL tests passed against the integration database
  (including a check that every tenant-owned table has RLS), 97 percent coverage; 37 portal
  tests, lint, type check and build passed; compose configuration validated; a live browser
  run scraped the real API, agent and MCP processes and showed a healthy and a failing demo
  release with a rollback recommendation at desktop and mobile widths in both themes
- Not yet done: Prometheus in kind for the analysis template, OpenTelemetry, the live
  Playwright proof run and `FINAL-VERIFICATION.md`

## Post-Freeze Enterprise Roadmap, Phase B: Lists, Inbox and Comparison (2026-09-30)

- ADR 0027. `GET /releases` and `GET /audit-events` filter, sort and page in the database and
  return the filtered total in `X-Total-Count`; `/releases/stats` and `/audit-events/stats`
  give tab counts; release items name their service, project and team
- `GET /inbox` gathers rollouts awaiting approval, releases with warnings and recommended
  rollbacks (grouped per service), each with whether the caller can act and why not
- Portal: server-driven Releases (service and team columns, team and service filters in the
  URL, debounced search, sortable, paged) and Audit log (kind-of-event filter, time order);
  Inbox page with reasoned approval and grouped acknowledgement, and an Overview quick action;
  Compare page for two releases of one service; App keeps only summaries; approvers no longer
  see a "View only" label
- Gates: 201 API tests passed, 4 PostgreSQL tests passed against the integration database,
  97 percent coverage (100 percent for `domain/queries.py`); 42 portal tests, lint, type check
  and build passed; the 4 mocked Playwright tests passed (retained screenshots restored
  afterwards); a live browser run passed filtering, comparison, audit filtering and an inbox
  approval refused for the author and completed by an approver, with no mobile overflow

## Post-Freeze Enterprise Roadmap, Phase C: Audit Integrity, Retention and Compliance (2026-09-30)

- ADR 0028; migration `0012_audit_chain_and_retention` (audit sequence and hashes, the RLS-covered
  `audit_chain_heads` table, release legal holds, evidence `pruned_at`)
- Audit events are sealed into a per-organization SHA-256 chain in the background and before
  every verification or export; `GET /audit-events/verify` names edits, gaps, reordering and
  truncation; JSON and CSV export; `python -m verideploy.security.audit_chain verify` checks an
  export offline
- Legal holds on releases (admins, reason required, audited, bundle hash unchanged); retention
  prunes raw reports past the window, skipping holds and keeping hashes and policy inputs;
  audit events are never deleted
- Indicative NIST SSDF, SOC 2 and EU CRA control status per team from each service's latest
  decision, with failing services and fixes
- Portal: integrity check, export and seal column on the Audit log; evidence bundle download
  and legal hold on releases; retention card in Settings; Compliance page; invalid timestamps
  no longer crash a page
- Gates: 220 API tests passed, 5 PostgreSQL tests passed against the integration database
  (including sealing, verification and tamper detection), 97 percent coverage; 49 portal tests,
  lint, type check and build passed; a live browser run verified an export offline, detected a
  database edit at event 5, and kept 5 held reports while pruning 15

## Post-Freeze Enterprise Roadmap, Phase E: Worker, Scale and Deployment (2026-09-30)

- ADR 0029; migration `0013_worker_and_heartbeats` (process heartbeats, queue index)
- Atomic job claims, stuck-job requeue and bounded retries, a shared maintenance cycle, the
  separate `python -m verideploy.worker` (drains while work exists, graceful SIGTERM), worker
  dispatch mode, PostgreSQL connection pool settings and advisory-locked migrations
- `GET /system/status` and a super-admin System page; queue and sealing gauges in `/metrics`
- `deploy/kustomize/overlays/ha` (PostgreSQL, 2 API replicas, worker, PDB, own namespace and
  ports) and `deploy/helm/verideploy`; the local proof overlay is unchanged
- `deploy/scripts/load_test.py`; `docs/evidence/LOAD-TEST.md` records about 500 req/s at 0%
  errors on two replicas, a killed worker losing no jobs, no duplicate runs across 4,927 jobs,
  and a worker throughput defect found and fixed (drain 59 s to 3 s); `docs/operations/
  RELIABILITY.md` runbook
- Gates: 229 API tests passed, 6 PostgreSQL tests passed against the integration database,
  50 portal tests, lint, type check and build passed; `helm lint`, `helm template` and
  `kubectl kustomize` passed. Not applied to a cluster: the kind cluster was stopped

## Post-Freeze Enterprise Roadmap, Phase F: MCP Authorization and Agent Safety (2026-09-30)

- ADR 0030. `POST /auth/mcp-token` issues 5-minute MCP-audience tokens; `POST /auth/token-exchange`
  (RFC 8693) gives the MCP server a viewer-role delegated token with an `act` claim; the API
  refuses MCP tokens, so nothing is passed through
- The MCP server verifies MCP-audience tokens, can require them for every request
  (`VERIDEPLOY_MCP_AUTH=required`, standard 401 challenge and RFC 9728 metadata), and adds live
  read-only tools: release decision, releases needing attention, service health
- The agent chooses tools from request fields only, calls only allowlisted read-only tools and
  fails closed, screens questions and tool results for prompt injection, fences model input and
  guards model output; a 22-case red-team suite passes (`docs/evidence/AGENT-RED-TEAM.md`)
- Portal Runtime lab: "Ask about your releases" with the safety report and trace; the snapshot
  demo sends an MCP token so it works in required mode
- HA overlay runs MCP auth `required`; the MCP client secret is required outside development
- Gates: 252 API tests passed, 96 percent coverage; 51 portal tests, lint, type check and build
  passed; 22/22 red-team cases; live runs in both MCP auth modes flagged an injected service
  name while keeping BLOCK, and required mode challenged anonymous calls

## Student-Owned Finalization

- Harish completes L-20 through L-25 and the earlier open learning reviews in
  `docs/learning/LEARNING-LOG.md`
- Record the backup demonstration with Harish's own narration using
  `docs/operations/FINAL-DEMO.md`
- Apply `docs/report/FINAL-REPORT-CONTENT.md` to the official college template when an
  editable copy is available
- Rehearse the safe release, blocked release, aborted rollout, agent/MCP and tenant-isolation
  explanations without changing frozen product scope

## Remaining Phase 2 Sign-Off

- Harish completes the Phase 2 explanation review in `docs/learning/LEARNING-LOG.md`
- Run the local producer tools once and retain the selected report files for the final report
- Phase 3 engineering is already complete; this learning review is a documentation gate only

## Remaining Phase 1 Sign-Off

- Harish completes the Phase 1 explanation review in `docs/learning/PHASE-1-REVIEW.md`
- PostgreSQL row-level security is implemented and proved in Phase 5; Phase 1 application scoping remains the primary API boundary

## Blockers

- Final institution-specific report formatting cannot be verified until the editable college
  template is provided.

## Next Authorized Work

The post-freeze roadmap is complete (phases A, B, C, E, F and monitoring). The proof run was
regenerated on 2026-10-02 against the new build: all seven gates and 17 live browser tests
passed on the kind cluster, and the retained screenshots were refreshed
(`docs/evidence/FINAL-VERIFICATION.md`). It was run again on 2026-10-27, after the Node
version pin and the history reauthoring, against the pushed commit
`c8a8f2e64e9d9a0b489d2ebbca65db1665876716`: all seven gates passed and Argo CD reconciled
that same commit. The live browser specs were not part of that rerun. Remaining before
submission: complete the student learning sign-offs for the new modules. A live admin end-to-end spec (`apps/portal/e2e/admin-capabilities.spec.ts`, 11 passing) runs
against a disposable stack (`deploy/scripts/e2e-stack.sh`). It found that the portal could not
register services, deploy releases or control rollouts; ADR 0031 adds those screens, and the
same spec now proves them. Two-step sign-in (TOTP and recovery codes, optional or required per organization) is in
ADR 0033. The Compliance page covers NIST SSDF, SOC 2, ISO 27001, PCI DSS, HIPAA, EU CRA and an AI
governance view, backed by platform checks (ADR 0032), including real MFA enrollment; VeriDeploy's own GDPR
position is in `docs/LIMITATIONS.md`. The portal has a role-aware guided tour
(help button or account menu; `docs/ux/DESIGN-SYSTEM.md`). A full demo company for the
presentation is seeded by `deploy/scripts/seed_demo_company.py`
(`docs/operations/DEMO-COMPANY.md`). Phase D was replaced by the monitoring phase.
Work outside the approved roadmap still needs an explicit
request.

## Phase 0 Result

Complete on 2026-09-12. The blueprint is ready for implementation and First Review preparation.
