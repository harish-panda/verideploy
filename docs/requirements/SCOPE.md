# Scope Freeze

## Must Have

Two logical tenants; five roles; FastAPI sample; release/evidence/policy/decision/audit flow; SBOM, Trivy, Gitleaks and signature/provenance evidence; GitHub Actions; PostgreSQL; local portal; kind; Argo CD; blue-green rollout; Kyverno; basic OpenTelemetry/Prometheus; deterministic failure demonstrations; reproducible evidence/report.

## Should Have

Manual approvals with separation of duties; tenant-specific policy overrides; evidence export; AI-agent and MCP workload profiles; automated rollback; Grafana dashboard.

## Could Have

Canary rollout, Loki, Terraform cloud extension, Falco runtime signal, notification integration, policy authoring UI.

## Won't Have in Semester MVP

Enterprise billing, cluster-per-tenant isolation, arbitrary customer code execution, custom ML risk model, multi-cloud production deployment, commercial compliance certification, full CI/CD replacement, autonomous remediation in production.

## Success Metrics

- All defined unsafe scenarios blocked; safe baseline passes.
- Zero successful cross-tenant tests across API, data, evidence and deployment paths.
- Every decision links to commit, digest, policy version and evidence hashes.
- Unhealthy rollout does not reach stable promotion.
- Clean local setup and primary demo are reproducible from documentation.

Scope changes require an ADR and must not endanger the First, Second, Final Review or report freeze.

