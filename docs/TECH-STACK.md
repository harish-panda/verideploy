# Technology Stack

This page separates the verified implementation from future production extensions.

## Verified Implementation

- **Frontend:** React 19, TypeScript, Vite, semantic CSS design tokens, Lucide icons
- **Frontend testing:** Vitest, Testing Library, Playwright, ESLint
- **API:** Python 3.12, FastAPI, Pydantic
- **Identity:** per-organization users with standard-library scrypt password hashes; a
  seeded super admin creates organizations; sign-in issues the local signed HS256 bearer token
  with OIDC-compatible claims and six roles; no external provider
- **MCP runtime:** official MCP Python SDK 2.2 with stateless Streamable HTTP
- **Agent runtime:** bounded Python agent, MCP client, deterministic offline composer and optional Ollama adapter
- **Data access:** SQLAlchemy and Alembic migrations
- **Databases:** persistent local SQLite and PostgreSQL 17 compatibility/RLS profile
- **Background work:** database-backed jobs with a local dispatcher
- **Containers:** Docker and Docker Compose
- **Local Kubernetes:** kind with resource quotas, probes, limits and persistent storage
- **Declarative deployment:** Kustomize
- **GitOps:** Argo CD v3.5.2 with read-only private-repository access
- **Progressive delivery:** Argo Rollouts v1.10.0 with rolling, canary and blue-green examples
- **CI:** GitHub Actions with least-privilege workflow permissions
- **Supply-chain evidence contracts:** Syft CycloneDX, Trivy JSON, Gitleaks JSON, Cosign verification and SLSA provenance
- **Policy:** deterministic, versioned Python rules with named results and remediation
- **Metrics:** Prometheus-compatible HTTP metrics without a bundled Prometheus server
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
- Redis or another distributed job broker
- OPA/Rego and Kyverno policy enforcement
- OpenTelemetry collection, Prometheus server, Grafana and Loki
- Terraform and a public-cloud deployment profile
- Hosted artifact registry and hosted scanner execution
- Physical tenant isolation with separate databases, namespaces or clusters
- High-availability control-plane deployment
- Hosted LLM gateway and unrestricted agent-tool execution

Each extension needs its own threat model, resource budget and acceptance proof before it
can replace a current verified claim.
