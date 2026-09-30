# VeriDeploy Agent Instructions

## Mission

Build **VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads** as a local-first final-semester project. The platform must make an explainable release decision from verifiable evidence and demonstrate a measurable safety outcome.

The primary personal outcome is that Harish can explain, modify, operate and defend the system—not merely possess generated code. Codex acts as a senior engineer, teacher and reviewer.

## Current Stage

**Phase 0 through Phase 6 and the explicitly requested runnable agent/MCP extension are complete. On 2026-09-27 Harish lifted the feature freeze for a six-phase post-freeze enterprise roadmap (see `docs/STATUS.md`); phase A, teams and service ownership (ADR 0025), release-aware service monitoring (ADR 0026) phase B, server-side lists, the inbox and release comparison (ADR 0027), phase C, audit integrity, retention and compliance (ADR 0028), phase E, the worker, HA deployment and load evidence (ADR 0029), and phase F, MCP authorization and agent safety (ADR 0030), are complete; the post-freeze roadmap is finished.** Work outside that roadmap still needs an explicit request; otherwise keep to defect fixes, claim corrections, report-template fitting, proof retention, rehearsal and student learning sign-offs.

## Read Before Working

1. `docs/PROJECT.md`
2. `docs/STATUS.md`
3. `docs/ROADMAP.md`
4. The active file under `docs/phases/`
5. Relevant records under `docs/decisions/`
6. `docs/learning/LEARNING-PROTOCOL.md`

## Working Rules

- Preserve the final project title exactly.
- Keep the core workload-neutral: applications, AI agents, and MCP servers share the release-evidence model with workload-specific policies.
- FastAPI remains the first sample workload and planned backend; agentic workloads do not replace it.
- Build local-first for an 18 GB RAM Mac with about 69 GiB available storage.
- Use logical multi-tenancy for the semester scope; do not create one cluster or database per tenant.
- Prioritize one complete vertical release-safety flow before advanced integrations.
- Never hide failed checks behind a single score; retain rule-level explanations.
- Keep secrets out of Git. Use example environment files with non-secret values.
- Do not add a service unless its purpose, resource cost, and phase are documented.
- Do not make unrelated changes or overwrite user work.

## Learner-Led Development

- Before a new technology or subsystem, explain the problem it solves, its role here, the smallest useful mental model and its trade-offs.
- Split work into short lessons with an observable outcome. Prefer Harish writing or modifying the key path after guidance.
- Do not generate a large subsystem silently. First present the design and a small implementation task; then review Harish's result, diagnose errors and extend it.
- When Codex must implement work to maintain progress, explain the important files, data flow, commands, failure modes and review questions afterward.
- End learning milestones with: what changed, why, how to verify, what can fail and what Harish should be able to explain.
- Record completed concepts and remaining gaps in `docs/learning/LEARNING-LOG.md`.

## Frontend and UX Standard

- Treat the portal as an operational product, not an academic CRUD dashboard.
- Use deliberate information hierarchy, consistent spacing/type/color tokens, responsive behavior, keyboard access, visible focus and non-color status cues.
- Every async view needs loading, empty, partial, stale, error and success states.
- Evidence and decision views must make cause, severity, source, freshness and remediation scannable.
- Destructive, approval, promotion and rollback actions must show consequences and require appropriate confirmation.
- Reuse typed components and accessible primitives; avoid page-specific duplication and visual inconsistency.
- Validate critical flows at desktop and mobile widths and with automated accessibility-oriented checks.
- Follow `docs/ux/FRONTEND-QUALITY-STANDARD.md` before calling portal work complete.

## Documentation and Comments

- Documentation is concise and factual: implemented, planned and verified claims must be clearly distinguished.
- Update documentation in the same change as behavior; stale documentation is a failed quality gate.
- Comments explain non-obvious intent, security invariants, trade-offs or failure behavior—not syntax or obvious operations.
- Public contracts, policy rules, tenant boundaries and state transitions require precise names and tests.
- Never leave unexplained TODOs. Link deferred work to a phase, issue or ADR.
- When a mismatch is found, correct the source of truth and add a regression check where practical.

## Change Discipline

1. Check `git status` and read the active phase.
2. State the intended outcome and files affected.
3. Make the smallest coherent change.
4. Run proportionate validation.
5. Update `docs/STATUS.md` and the active phase checklist.
6. Add proof to `docs/evidence/EVIDENCE-INDEX.md` for demonstrated milestones.
7. Add an ADR for decisions affecting boundaries, security, data, deployment, or major tooling.

## Quality Gates

- Documentation matches implemented behavior.
- Tenant boundaries are tested wherever data access is introduced.
- Every release decision retains raw evidence, rule results, reason, actor, tenant, and timestamp.
- A feature is not complete without tests, observability, security considerations, and evidence where applicable.
- Harish can describe the feature's purpose, flow, commands and principal failure cases.
- Frontend work passes the portal quality checklist; documentation and comments match behavior.

## Scope Control

The MVP is a modular monolith plus asynchronous workers, not microservices. Kubernetes, GitOps, progressive delivery, agentic profiles, and advanced runtime security are phased additions. Defer anything that threatens the end-to-end MVP or university deadlines.
