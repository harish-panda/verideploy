# ADR 0033: Two-Step Sign-In with TOTP and Recovery Codes

- **Status:** Accepted
- **Date:** 2026-10-02
- **Owner:** Harish
- **Extends:** ADR 0022 (password sign-in), ADR 0025 (deactivation per request), ADR 0030
  (delegated tokens), ADR 0032 (MFA platform check)

## Context

People signed in with a password only, and ADR 0032 had to report ISO 27001 8.5, PCI DSS
8.4.2, HIPAA 164.312(d) and SOC 2 CC6.1 as failing for every organization. A stolen or guessed
password was enough to approve a release, deploy, or change members.

## Decision

- **TOTP (RFC 6238) with recovery codes.**
  - The parameters are SHA-1, 6 digits and 30-second steps, which every common authenticator
    app supports, scanned from a QR code or typed as a key.
  - A code is accepted one step either side of now, never for a step at or before the last one
    used, so it cannot be replayed.
  - Ten single-use recovery codes are shown once and stored only as SHA-256 digests.
  - `security/totp.py` passes the RFC 6238 test vectors.
- **Secrets encrypted at rest.**
  - TOTP secrets must be readable to check a code, so they are sealed with AES-256-GCM
    (`security/secret_box.py`).
  - The key is `VERIDEPLOY_MFA_ENCRYPTION_KEY`, and each value is bound to its owner's
    organization and user ID through the associated data, so a sealed secret copied to another
    row will not open.
  - The development key is refused outside development. `cryptography` becomes a declared
    dependency; it was already installed, but undeclared.
- **Enrollment confirms before it switches on.**
  - `POST /auth/mfa/setup` stores a pending secret and returns it with an `otpauth://` URI.
    Asking again reuses the pending secret, so a second tab or a repeated request shows the
    same QR code.
  - `POST /auth/mfa/enable` needs one correct code. It returns the recovery codes and a new
    session, because the old password-only session stops working at once.
- **Sign-in in two steps.**
  - For a member who uses it, a correct password returns a 5-minute challenge token (audience
    `verideploy-mfa`, which the API refuses as a session) instead of a session.
  - `POST /auth/mfa/verify` with the challenge and a code or recovery code returns the session.
  - Five wrong codes in a row lock the second step for 15 minutes. Every attempt is audited.
- **Sessions say how they were authenticated.**
  - Tokens carry `amr` (RFC 8176): `["pwd"]` or `["pwd", "otp"]`.
  - On every request, `assert_identity_active` refuses a member who uses two-step sign-in but
    presents a password-only session (`401 mfa_session_required`).
  - MCP tokens and the tokens they are exchanged for carry `amr` through, so delegation cannot
    bypass the second step.
  - Development headers and service identities without a user row are unaffected.
- **Organization policy.**
  - `tenant_controls.require_mfa`. When it is on, an unenrolled member may reach only
    `/auth/me` and the `/auth/mfa` endpoints (`403 mfa_enrollment_required`), and the portal
    shows a setup page instead of the workspace.
  - Nobody can turn MFA off while it is required.
  - An admin can turn the policy on only after enrolling themselves, so they cannot lock
    themselves out.
- **Recovery.**
  - Turning it off needs the password and a code.
  - An admin can reset another member (`POST /users/{id}/mfa/reset`), but never themselves.
    Otherwise an admin could skip the code that turning it off requires.
  - The portal warns that a reset is how an attacker with a stolen password would get in, so
    identity must be confirmed first.
- **Compliance evidence.** The `mfa` platform check now reads real enrollment:
  - met when it is required and everyone uses it
  - at risk when it is required but some members have not enrolled, or when everyone uses it
    but it is not required
  - failing otherwise
  - no evidence when the organization has no password members
- **Portal.**
  - A second sign-in step, with a switch to recovery codes.
  - Settings: the member's own card (set up, status, codes left, turn off) and, for admins,
    "Two-step sign-in for everyone".
  - A Two-step column and reset action on Members.
  - A forced setup page.
  - The QR encoder (`uqr`, MIT, no dependencies) loads on demand in a 10 KB chunk. Rarely
    used pages are now lazy-loaded too, which keeps the main bundle under 500 KB.

## Alternatives Considered

- **WebAuthn and passkeys.** Phishing-resistant and the better long-term answer, but it needs
  per-device credential management and an HTTPS origin the local demo does not have. It remains
  future work.
- **SMS or email codes.** Rejected: weaker (SIM swap, mailbox compromise), and they need
  delivery services the project does not run.
- **An external identity provider enforcing MFA.** The production path, but out of scope for a
  self-contained local system. Its `amr` claim fits the same check.
- **Hashing the TOTP secret.** Not possible: checking a code needs the secret itself.

## Consequences

### Positive

- A stolen password alone no longer signs in a member who uses two-step sign-in.
- Organizations can require it, and the compliance views reflect the real state.

### Negative or Risk

- **The encryption key is a single point of failure.** Losing or changing
  `VERIDEPLOY_MFA_ENCRYPTION_KEY` makes every enrollment unreadable, and admins would have to
  reset everyone. Rotation needs a re-encryption step that does not exist yet; the `v1.`
  prefix leaves room for it.
- **TOTP can be phished in real time,** unlike WebAuthn.
- **The password step itself still has no rate limit** (threat T15). The second-step lockout
  does not cover it.
- **Clock skew** of more than about 30 seconds on a member's phone makes codes fail; the error
  message says so.

## Validation

- `apps/api/tests/test_mfa.py`:
  - RFC vectors, replay and drift
  - sealing bound to the owner
  - enrollment, including a repeated setup returning the same secret
  - challenge tokens refused as sessions
  - old sessions refused after enrollment
  - recovery codes working once
  - lockout after five failures
  - turning it off with password and code
  - admin reset, and self-reset refused
  - the organization requirement, with enrollment-only access and the platform check moving
    from failing to at risk to met
  - MCP delegation keeping `amr`, and a password-only MCP token refused
  - development headers unaffected
- Portal tests:
  - the second sign-in step with a recovery code
  - setup with the session swapped at once and recovery codes shown
  - the forced setup page, without a background request loop
  - moving to setup when the policy starts mid-session
  - admin reset with its warning
- `apps/portal/e2e/admin-capabilities.spec.ts` (12 passing, twice): the admin enrolls with
  real TOTP codes, requires MFA for everyone, signs in again with the next code, sees the ISO
  check change, and an unenrolled member is sent to setup before anything else.
- The PostgreSQL integration tests pass with migration 0014.
