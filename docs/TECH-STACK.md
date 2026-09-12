# Proposed Technology Stack

- **Frontend:** Next.js, TypeScript, Tailwind CSS, accessible component primitives
- **API:** Python 3.13, FastAPI, Pydantic, SQLAlchemy, Alembic
- **Portal:** React 19, TypeScript 6, Vite 8, Lucide, semantic CSS design tokens
- **Portal testing:** Vitest, Testing Library, Playwright with installed Chrome
- **Workers:** Python workers with Redis-backed processing; library chosen through an ADR
- **Database:** PostgreSQL with tenant scoping and selected row-level security
- **Authentication:** OIDC/OAuth 2.1; local provider chosen during planning
- **Containers:** Docker and Docker Compose
- **Local Kubernetes:** kind with a resource-limited initial configuration
- **CI/CD:** GitHub Actions
- **GitOps/delivery:** Argo CD and Argo Rollouts
- **Policy:** OPA/Rego for release decisions; Kyverno for admission policies
- **Supply chain:** Syft, Trivy, Gitleaks, Cosign, CycloneDX or SPDX
- **Observability:** OpenTelemetry, Prometheus, Grafana, and optional Loki
- **Testing:** Pytest, integration/contract tests, Playwright, policy tests, and isolation tests
- **Infrastructure:** Terraform for optional cloud extension; Helm/Kustomize for Kubernetes
- **Documentation:** Markdown, Mermaid-compatible diagrams, ADRs, OpenAPI, and generated evidence

The MVP uses a modular monolith. Microservices are a future scaling choice, not a semester requirement.
