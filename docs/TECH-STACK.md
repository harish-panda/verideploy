# Technology Stack

This page separates the verified implementation from future production extensions.

## Verified Implementation

- **Frontend:** React 19, TypeScript, Vite, semantic CSS design tokens, Lucide icons
- **Frontend testing:** Vitest, Testing Library, Playwright, ESLint
- **API:** Python 3.12, FastAPI, Pydantic
- **Identity:** per-organization users with standard-library scrypt password hashes; a
  seeded super admin creates organizations; sign-in issues the local signed HS256 bearer token
  with OIDC-compatible claims and six roles; no external provider; optional or required
  two-step sign-in with TOTP (RFC 6238) and recovery codes, secrets sealed with AES-GCM from the
  `cryptography` package (ADR 0033); the portal draws the enrollment QR code with `uqr`
- **MCP runtime:** official MCP Python SDK 2.2 with stateless Streamable HTTP
- **Agent runtime:** bounded Python agent, MCP client, deterministic offline composer and optional Ollama adapter; read-only tool allowlist, injection screening and output guard (ADR 0030)
- **MCP authorization:** audience-bound MCP tokens, RFC 8693 token exchange and the SDK's
  resource-server mode with RFC 9728 metadata
- **Data access:** SQLAlchemy and Alembic migrations
- **Databases:** persistent local SQLite and PostgreSQL 17 compatibility/RLS profile
- **Background work:** database-backed jobs with atomic claims and stuck-job recovery, run by
  the API or by the separate `python -m verideploy.worker` process (ADR 0029)
- **Packaging:** Kustomize local and HA overlays, and a Helm chart (`deploy/helm/verideploy`)
- **Containers:** Docker and Docker Compose
- **Local Kubernetes:** kind with resource quotas, probes, limits and persistent storage
- **Declarative deployment:** Kustomize
- **GitOps:** Argo CD v3.5.2 with read-only private-repository access
- **Progressive delivery:** Argo Rollouts v1.10.0 with rolling, canary and blue-green examples
- **CI:** GitHub Actions with least-privilege workflow permissions
- **Supply-chain evidence contracts:** Syft CycloneDX, Trivy JSON, Gitleaks JSON, Cosign verification and SLSA provenance
- **Policy:** deterministic, versioned Python rules with named results and remediation
- **Metrics and monitoring:** standard-library Prometheus-format request and process metrics in
  every VeriDeploy process; a built-in collector, per-minute rollups, service-level objectives
  and alerts (ADR 0026); dependency-free SVG charts in the portal
- **Optional observability profile:** Prometheus v3.1.0 and Grafana 11.4.0 with a provisioned
  dashboard (`docker compose --profile observability up`, about 350 MB, off by default)
- **Testing:** Pytest, integration tests, migration tests, RLS tests, browser tests and manifest contract checks
- **Documentation:** Markdown, Mermaid diagrams, ADRs, OpenAPI and retained evidence

## Why This Stack Fits the Project

The modular monolith keeps the semester build understandable on an 18 GB RAM Mac while
still demonstrating production-oriented boundaries. PostgreSQL proves database isolation,
but SQLite preserves a low-risk presentation profile. kind, Argo CD and Argo Rollouts
provide cloud-native behavior without requiring a paid cloud account.

## Planned or Deferred Extensions

These are not part of the verified implementation and must not be presented as completed:

- External OIDC/OAuth identity provider (the local adapter is not a replacement)
- Password reset, email verification, account lockout, rate limiting and token revocation
- Redis or another distributed job broker (the database queue with atomic claims is used)
- OPA/Rego and Kyverno policy enforcement
- OpenTelemetry collection and Loki; Prometheus and Grafana in kind (only the compose profile exists)
- Terraform and a public-cloud deployment profile
- Hosted artifact registry and hosted scanner execution
- Physical tenant isolation with separate databases, namespaces or clusters
- A PostgreSQL failover topology and applying the HA overlay in CI
- Hosted LLM gateway and unrestricted agent-tool execution
- An external authorization server with asymmetric token signing (tokens are HS256 today)

Each extension needs its own threat model, resource budget and acceptance proof before it
can replace a current verified claim.
