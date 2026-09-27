# ADR 0021: Portal Sign-In over the Local Bearer Adapter

- **Status:** Superseded by ADR 0022 (password sign-in)
- **Date:** 2026-09-26
- **Owner:** Harish

## Context

ADR 0019 froze feature scope, and `docs/TECH-STACK.md` lists an external OIDC/OAuth identity
provider as a deferred extension. The portal nevertheless had no sign-in step: it asked for a
tenant name or ID and then sent `X-Tenant-ID`, `X-Actor-ID` and a hard-coded
`X-Role: developer` on every request.

That was a demonstration gap rather than a missing security control. The API already verified
signed HS256 bearer tokens with OIDC-compatible claims (`iss`, `aud`, `sub`, `tenant_id`,
`role`, `exp`) and already enforced role-based authorization on every route. Only the portal
never exercised that path, so a reviewer could not see role separation working, and the
development header fallback looked like the system's only identity mechanism.

## Decision Drivers

- Demonstrate the bearer path and RBAC that are already implemented and tested.
- Do not introduce a new security surface before the final presentation.
- Do not contradict the deferred status of a real identity provider.
- Keep the change reversible and provable with existing gates.

## Considered Options

1. Leave the development headers as the only portal identity mechanism.
2. Add a sign-in screen that mints a token through the existing local adapter.
3. Add full username and password authentication with a `users` table and password hashing.

## Decision

Option 2. A development-only `POST /api/v1/auth/login` issues a signed token for an existing
tenant, a chosen actor and a chosen role, and the portal stores that token and sends
`Authorization: Bearer` instead of development headers. `GET /api/v1/auth/me` lets the portal
confirm a restored session.

Option 3 was rejected: it would add password storage, a new dependency, a new migration and a
new tenant-owned table needing row-level-security coverage, and it would make the deferred
OIDC claim in `docs/TECH-STACK.md` false. No credential store is introduced by this decision.

## Consequences

### Positive

- The portal now proves the signed-token path and role separation that the tests already
  covered; signing in as `viewer` visibly loses the ability to mutate.
- Sign-out and token expiry are real: an expired or rejected token returns the user to the
  sign-in screen instead of failing every request.
- Each sign-in is written to the audit trail as `auth.login`, so tenant access is traceable.
- No new dependency, table, migration or password material is added.

### Negative or Risk

- `POST /auth/login` mints a token for any role without presenting a credential. It is
  therefore refused with `404` whenever `VERIDEPLOY_ENVIRONMENT` is not `development`, so it
  must never be the authentication mechanism for a deployed environment.
- The token is held in browser `localStorage` and is readable by script on that origin. This
  is acceptable for a local single-operator demonstration only.
- A real identity provider remains deferred. This decision does not implement OIDC, it only
  makes the existing OIDC-compatible adapter reachable from the portal.

## Validation

- `apps/api/tests/test_auth.py` covers token issue and reuse against a protected route, role
  propagation, unknown tenant, unknown role, audit capture, `/auth/me`, and the `404` returned
  outside development.
- `apps/portal/src/App.test.tsx` covers the default sign-in tab, tenant creation, bearer header
  propagation, a failed sign-in, and discarding an expired session.
- Existing API, portal, lint, build and browser gates continue to pass unchanged.
