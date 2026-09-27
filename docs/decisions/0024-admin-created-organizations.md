# ADR 0024: Admin-Created Organizations and a Seeded Platform Admin

- **Status:** Accepted
- **Date:** 2026-09-26
- **Owner:** Harish
- **Amends:** ADR 0022 (removes public sign-up)

## Context

ADR 0022 let anyone create a tenant from the sign-in page and become its admin. Harish asked
for the enterprise model instead: organizations are created by an administrator, never by
self-service sign-up, and a default admin account exists so the platform can be used right
after installation. He also asked for plainer product language.

## Decision

- **Platform admin creates organizations.** `POST /api/v1/organizations` creates an
  organization (tenant), its controls and its first `tenant_admin` in one transaction.
  `GET /api/v1/organizations` lists them. Both require the `platform_admin` role. Organization
  admins keep adding their own members through `POST /api/v1/users`.
- **Public sign-up is removed.** `POST /api/v1/auth/signup` no longer exists, and
  `POST /api/v1/tenants` now also requires `platform_admin`.
- **Seeded platform admin.** On startup, if the organization with slug
  `VERIDEPLOY_BOOTSTRAP_ORG_SLUG` (default `verideploy`) does not exist, the API creates it with
  one `platform_admin` user (`VERIDEPLOY_BOOTSTRAP_ADMIN_EMAIL`, default
  `admin@verideploy.local`). In `development` the password defaults to `VeriDeploy@Admin2026`.
  In any other environment, seeding happens only when `VERIDEPLOY_BOOTSTRAP_ADMIN_PASSWORD` is
  set to something other than that public default. Seeding is keyed on the organization slug,
  so it runs once and never recreates an account an operator deleted.
- **Change password.** `POST /api/v1/auth/password` checks the current password and stores a
  new scrypt hash. A wrong current password returns `400`, not `401`, so the portal does not
  mistake it for an expired session.
- **Plain language in the UI.** Tenant becomes Organization, tenant slug becomes short name,
  tenant admin becomes Admin, platform admin becomes Super admin, evidence becomes security
  scans and the runtime lab becomes Services. API field names are unchanged, so the contract
  stays stable.

The platform admin lives in its own organization and is scoped by the same tenant context and
RLS as everyone else. It can create and list organizations but cannot read another
organization's releases, evidence or audit history.

## Consequences

### Positive

- There is no self-service path that creates tenants.
- A fresh development checkout can be used immediately with documented credentials.
- Default credentials can be rotated from Settings, and the public default is refused outside
  development.

### Negative or Risk

- Development installs share a known password until someone changes it. Anyone who can reach a
  development API can sign in as platform admin. This is acceptable only for local
  demonstration.
- Development header authentication (`X-Role`) can still claim `platform_admin`; it remains
  development-only, as before.
- Changing a password does not revoke tokens that were already issued; they expire within an
  hour.
- There is no password reset for a forgotten password; an admin must recreate the member.

## Validation

- `apps/api/tests/test_auth.py`: default seeding, idempotency, seed rules outside development,
  platform-admin organization creation and listing, refusal for admins, anonymous callers and
  the removed sign-up route, slug conflict and weak password, password change (wrong current,
  unchanged, success, and old password rejected), and identities without a password account.
- `apps/portal/src/App.test.tsx`: no sign-up on the sign-in page, super-admin organization
  creation, and password change with confirmation mismatch.
- The live browser flow signs in as the seeded admin, creates an organization, signs in as its
  admin and runs every release scenario.
