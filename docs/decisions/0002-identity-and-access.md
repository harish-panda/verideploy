# ADR 0002: OIDC Identity and Tenant RBAC

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use OIDC-compatible authentication with application-managed tenant memberships and roles. Use a lightweight local development issuer or signed test identities initially; keep the provider behind an adapter. Enforce platform-admin, tenant-admin, developer, approver and viewer roles, including separation of duties.

## Consequences

The design matches modern federated identity without coupling to a provider. Production identity hardening is outside the demo; authorization and issuer/audience validation remain mandatory.

## Phase 1 Implementation

The provider-neutral adapter validates locally signed HS256 JWTs with OIDC-compatible claims: `iss`, `aud`, `exp`, `sub`, `tenant_id` and `role`. Development headers are accepted only when `VERIDEPLOY_ENVIRONMENT=development`. Platform admin, tenant admin, developer, approver, viewer and CI roles are recognized, with least-privilege endpoint checks. Production JWKS discovery and application-managed membership reconciliation remain post-Phase-1 hardening.
