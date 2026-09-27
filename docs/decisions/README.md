# Architecture Decision Records

Use ADRs for choices that affect architecture, security, tenancy, data, deployment, operations, or major tools. Name files `NNNN-short-title.md` and use Proposed, Accepted, Superseded, or Rejected status.

The current decision set runs from ADR 0001 through ADR 0024. ADR 0019 freezes feature
scope. ADR 0020 records the explicitly requested runnable agent and MCP demonstration added
after that freeze. ADR 0021 recorded a credential-less, development-only portal sign-in; it
is superseded by ADR 0022, which adds tenant users with scrypt-hashed passwords at Harish's
explicit request. ADR 0023 restructures the portal into routed SaaS-style pages with a new
design system. ADR 0024 removes public sign-up: a seeded super admin creates organizations.
