# Architecture Decision Records

Use ADRs for choices that affect architecture, security, tenancy, data, deployment, operations, or major tools. Name files `NNNN-short-title.md` and use Proposed, Accepted, Superseded, or Rejected status.

The current decision set runs from ADR 0001 through ADR 0033. ADR 0019 freezes feature
scope. ADR 0020 records the explicitly requested runnable agent and MCP demonstration added
after that freeze. ADR 0021 recorded a credential-less, development-only portal sign-in; it
is superseded by ADR 0022, which adds tenant users with scrypt-hashed passwords at Harish's
explicit request. ADR 0023 restructures the portal into routed SaaS-style pages with a new
design system. ADR 0024 removes public sign-up: a seeded super admin creates organizations. ADR 0025 adds teams with enforced service
ownership, member deactivation and organization suspension, as phase A of the post-freeze
roadmap Harish approved on 2026-09-27. ADR 0026 adds release-aware service monitoring: built-in
metrics and collection, objectives, alerts attributed to releases and an optional Prometheus
and Grafana profile. ADR 0027 moves release and audit filtering and paging to
the server and adds the approver inbox and release comparison (roadmap phase B). ADR 0028 seals the audit trail into a verifiable hash chain,
adds export, legal holds, evidence retention and an indicative compliance mapping (roadmap phase
C). ADR 0029 adds the separate worker with atomic job claims
and recovery, serialized migrations, operations status, the HA overlay, a Helm chart and load
evidence (roadmap phase E). ADR 0030 adds MCP authorization with audience-bound tokens and
token exchange, live read-only MCP tools, and agent tool authorization, injection screening and
an output guard (roadmap phase F). ADR 0031 adds service
registration, deployment and rollout controls to the portal. ADR 0032 adds platform
checks and the ISO 27001, PCI DSS, HIPAA and AI governance (EU AI Act, ISO 42001) views. ADR 0033 adds two-step
sign-in (TOTP and recovery codes) with an organization-wide requirement.
