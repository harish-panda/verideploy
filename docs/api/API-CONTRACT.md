# API Resource Contract

Base path: `/api/v1`. JSON APIs use OIDC bearer identity, tenant context derived from authorized membership, correlation IDs, idempotency keys for mutations and RFC 9457-style problem responses.

## Resources

- `GET /me`, `GET /tenants`, `GET /tenants/{tenantId}/members`
- `GET|POST /tenants/{tenantId}/projects`
- `GET|POST /tenants/{tenantId}/workloads`
- `GET|POST /tenants/{tenantId}/releases`
- `GET /tenants/{tenantId}/releases/{releaseId}`
- `POST /.../releases/{releaseId}/evidence`
- `POST /.../releases/{releaseId}/evaluations`
- `GET /.../releases/{releaseId}/decisions`
- `POST /.../decisions/{decisionId}/approvals`
- `POST /.../releases/{releaseId}/deployments`
- `GET /.../deployments/{deploymentId}`
- `POST /.../deployments/{deploymentId}/verification-results`
- `GET /tenants/{tenantId}/policies`
- `GET /tenants/{tenantId}/audit-events`
- `GET /.../releases/{releaseId}/evidence-bundle`
- `GET /health/live`, `GET /health/ready`, `GET /metrics`

## Contract Rules

IDs alone never authorize access. List endpoints paginate and filter. Mutations return resource/version identifiers. Webhooks authenticate issuer and bind repository/workload/digest. Errors distinguish unauthorized, forbidden, conflict, invalid transition, unavailable dependency and failed policy. OpenAPI becomes executable source of truth in Phase 1.

