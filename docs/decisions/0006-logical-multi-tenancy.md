# ADR 0006: Shared-Database Logical Multi-Tenancy

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use shared application and PostgreSQL deployments with tenant IDs on owned records, service-layer authorization and selected PostgreSQL RLS. Use separate Kubernetes namespaces, service accounts, quotas, policies, GitOps paths and evidence prefixes for two demo tenants.

## Consequences

This is feasible and shows real isolation controls, but it is soft multi-tenancy rather than hostile-customer cluster isolation. Cross-tenant negative tests are release gates.

