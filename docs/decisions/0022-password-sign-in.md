# ADR 0022: Tenant Users with Password Sign-In

- **Status:** Accepted
- **Date:** 2026-09-26
- **Owner:** Harish
- **Supersedes:** ADR 0021
- **Amended by:** ADR 0024 (public sign-up removed; organizations are admin-created)

## Context

ADR 0021 added a portal sign-in screen that minted a token for any tenant, actor and role
without asking for a credential, and rejected password authentication to protect the feature
freeze. Harish then asked explicitly for the portal to behave like a SaaS product with at
least an email and password. That request overrides the freeze for this one capability.

A credential-less login also weakened the demonstration: anyone could pick `tenant_admin`
from a drop-down, so role separation was only shown when the presenter chose to show it.

## Decision Drivers

- A user's role must come from a stored account, not from the sign-in form.
- Keep logical multi-tenancy: accounts are tenant-owned rows under the same RLS policy.
- Add no new runtime dependency and no new service.
- Keep the existing signed-token path and RBAC unchanged.

## Considered Options

1. Keep ADR 0021's credential-less, development-only sign-in.
2. Tenant-scoped users with scrypt password hashes, signing in with tenant slug, email and
   password.
3. Global users (email only at sign-in) with tenant memberships.
4. An external OIDC identity provider such as Keycloak.

## Decision

Option 2.

- A new tenant-owned `users` table (migration `0009_tenant_users`) stores email, display
  name, role and a password hash, with PostgreSQL RLS like every other tenant table.
- Passwords are hashed with the Python standard library's `hashlib.scrypt`
  (n=2^14, r=8, p=1, 16-byte random salt). The hash string records its parameters.
- `POST /api/v1/auth/signup` creates a tenant, its controls and a first `tenant_admin` user
  in one transaction and returns a session.
- `POST /api/v1/auth/login` takes a tenant slug, email and password and returns the existing
  HS256 bearer token, with the role read from the stored account. The token's `sub` is the
  email, so the audit trail names a real person.
- `GET` and `POST /api/v1/users` let a tenant admin list members and add them as
  `tenant_admin`, `developer`, `approver` or `viewer`. `platform_admin` and `ci_identity`
  cannot be granted, because they are not tenant-level password roles.
- Unknown tenant, unknown email and wrong password all return the same `401`
  `invalid_credentials` response, and an unknown email still pays the scrypt cost, so neither
  the message nor the timing reveals which accounts exist.
- Sign-up, successful sign-in, failed sign-in against a real account and member creation are
  written to the audit trail.
- Login no longer depends on `VERIDEPLOY_ENVIRONMENT`, because it now requires a credential.
  The API refuses to start outside `development` while the HS256 signing secret still has its
  public default, since anyone with that secret could mint a token and skip the password.

Option 3 was rejected because a global email lookup happens before the tenant is known, which
would need a query that bypasses tenant RLS. Option 4 remains the production direction but
adds a service and operational cost the freeze does not allow.

## Consequences

### Positive

- Roles are enforced from stored accounts; a viewer cannot promote themselves at sign-in.
- The portal has a normal SaaS flow: create a tenant as its admin, sign in, add teammates.
- No new dependency or service; one additive migration.

### Negative or Risk

- There is no rate limiting or account lockout, so online password guessing is only slowed by
  the scrypt cost. Failed attempts are audited.
- There is no password reset, password change, email verification or member removal yet.
- The session token is still held in browser `localStorage` and lasts one hour with no
  refresh or server-side revocation.
- `POST /api/v1/tenants` remains unauthenticated, as before this decision.
- This is still not an external identity provider; OIDC remains deferred.

## Validation

- `apps/api/tests/test_auth.py`: sign-up, slug conflict, password policy, email
  normalization, identical failure responses, login outside development, hashes never stored
  or returned in plain text, role enforcement for added members, duplicate and
  platform-role rejection, cross-tenant user isolation, audit capture and the startup secret
  guard.
- `apps/api/tests/test_postgres_integration.py`: a non-owner PostgreSQL role sees only its
  tenant's `users` rows.
- `apps/portal/src/App.test.tsx` and `apps/portal/src/components/TeamPanel.test.tsx`: sign-in,
  invalid credentials, session storage without the password, discarding tokenless or expired
  sessions, admin-only member management, role warnings and error states.
