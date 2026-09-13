# Phase 5 - Agentic Workloads and Multi-Tenant Hardening

## Goal

Support AI agents and MCP servers without weakening tenant boundaries.

## Implemented Deliverables

- [x] Versioned application, AI-agent and MCP-server profile schemas
- [x] Capability, tool, scope, endpoint, secret-reference and permission declarations
- [x] Workload-specific deterministic rules with exact remediation
- [x] MCP 2026-07-28 protocol and authorization controls
- [x] AI-agent memory, high-impact approval and telemetry controls
- [x] Three API-compatible sample profiles
- [x] Tenant-scoped workload reads and release-detail profile context
- [x] Per-tenant project, workload and release quotas
- [x] Configurable, non-destructive retention preview
- [x] PostgreSQL RLS migration and non-owner role integration proof
- [x] Portal profile panel and agent/MCP presentation scenarios
- [x] Isolation, validation, RBAC, quota, policy and migration tests

## Exit Criteria

Applications, agents, and MCP servers use the same release lifecycle with workload-specific requirements and no cross-tenant access.

**Engineering result:** Passed on 2026-09-13. The local suite has 123 passing tests,
two optional PostgreSQL test skips and 96% coverage. Both PostgreSQL integration
cases pass when the disposable profile is enabled, including a non-owner RLS query.
Portal lint, five component tests, production build and five live Chrome tests pass. Harish's explanation review
remains a learner-owned sign-off item.

## Proof

Three profiles, decision explanations, isolation report, resource comparison, and threat-model update.

```bash
.venv/bin/pytest apps/api/tests/test_agentic_tenancy.py -q
cd apps/portal && npm run lint && npm run test && npm run build
```
