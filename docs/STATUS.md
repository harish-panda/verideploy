# Project Status

**Last updated:** 2026-09-26
**Current phase:** Phase 6 engineering and content pack complete; student-owned finalization pending
**Coding status:** Final feature freeze restored after the explicitly requested three-workload extension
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

Do not add product features. Only defect fixes, claim corrections, report-template fitting,
student learning sign-offs, presentation rehearsal and evidence retention are authorized
inside the final freeze.

## Phase 0 Result

Complete on 2026-09-12. The blueprint is ready for implementation and First Review preparation.
