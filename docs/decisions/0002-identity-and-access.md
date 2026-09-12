# ADR 0002: OIDC Identity and Tenant RBAC

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Use OIDC-compatible authentication with application-managed tenant memberships and roles. Use a lightweight local development issuer or signed test identities initially; keep the provider behind an adapter. Enforce platform-admin, tenant-admin, developer, approver and viewer roles, including separation of duties.

## Consequences

The design matches modern federated identity without coupling to a provider. Production identity hardening is outside the demo; authorization and issuer/audience validation remain mandatory.

