# VeriDeploy Agent Instructions

## Mission

Build **VeriDeploy: Evidence-Driven DevSecOps Release Safety for Cloud-Native and Agentic Workloads** as a local-first final-semester project. The platform must make an explainable release decision from verifiable evidence and demonstrate a measurable safety outcome.

## Current Stage

The repository is in **Phase 0 — Foundation and documentation**. Do not begin application implementation until the Phase 0 exit criteria in `docs/phases/00-foundation.md` are satisfied and the user approves coding.

## Read Before Working

1. `docs/PROJECT.md`
2. `docs/STATUS.md`
3. `docs/ROADMAP.md`
4. The active file under `docs/phases/`
5. Relevant records under `docs/decisions/`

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

## Scope Control

The MVP is a modular monolith plus asynchronous workers, not microservices. Kubernetes, GitOps, progressive delivery, agentic profiles, and advanced runtime security are phased additions. Defer anything that threatens the end-to-end MVP or university deadlines.

