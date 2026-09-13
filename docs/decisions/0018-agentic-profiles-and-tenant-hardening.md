# ADR 0018 - Agentic Profiles and Tenant Hardening

**Status:** Accepted  
**Date:** 2026-09-13

## Context

Applications, AI agents and MCP servers share artifact and deployment risks, but agents add tools, memory and model access while MCP adds protocol, consent and authorization boundaries. Storing arbitrary JSON would make those security claims unverifiable. Logical multi-tenancy also needs limits and a database defense beyond repeated application filters.

## Decision

Keep one `Workload` entity and one release lifecycle. Validate its `profile` against a versioned type-specific schema. Add deterministic Phase 5 rules for high-impact approval, agent memory, telemetry, MCP authorization, issuer/audience binding, token passthrough, consent, task context and protocol freshness.

Add per-tenant project/workload/release quotas and retention windows. Retention is preview-only so academic evidence is never silently destroyed. On PostgreSQL, enable row-level-security policies for every tenant-owned table. A production app must use a non-owner database role and set `verideploy.tenant_id` per transaction; table owners continue to bypass RLS by PostgreSQL design.

## Consequences

- Agentic capabilities are reviewable policy inputs, not prose.
- The existing FastAPI application remains a first-class workload.
- Unsafe profiles receive named rules and remediation before delivery.
- SQLite stays lightweight for the local demo; PostgreSQL proves RLS separately.
- Changing a workload profile after releases exist is intentionally unsupported in the MVP.
- Automatic retention deletion is deferred because it could weaken audit proof.
