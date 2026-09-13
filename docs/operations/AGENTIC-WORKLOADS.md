# Agentic Workload Profiles

## Purpose

An AI agent or MCP server can call tools and cross data boundaries, so a container scan alone cannot prove its release is safe. VeriDeploy makes authority explicit before the normal supply-chain and deployment gates run.

## Mental Model

`typed profile -> immutable release -> supply-chain evidence -> workload rules -> decision -> GitOps delivery -> runtime proof`

The profile declares intended authority. It does not execute an AI model, discover tools from a live server, store credentials or replace runtime authorization.

## Profiles

- Application: public exposure, authentication, service account, health path, egress and secret references.
- AI agent: provider/model identity, capabilities, tools, scopes, egress, secret references, data class, memory and telemetry.
- MCP server: protocol, transport, HTTPS endpoint, tools, resource scopes, OAuth checks, token handling, consent, task binding and telemetry.

Use the request bodies under `samples/workload-profiles/`. Secret values are never accepted; profiles contain only logical references such as `secret://agent/model-api-key`.

## Fail-Closed Rules

- Every write or execute tool requires human approval.
- Persistent agent memory requires encryption, at most 30 days and no restricted data.
- Agentic telemetry must be enabled.
- Remote MCP requires OAuth with audience and issuer validation.
- Inbound MCP tokens must not pass through to downstream APIs.
- MCP tool calls require visible consent and tasks bind to authorization context.
- MCP `2025-11-25` remains compatible but produces a migration warning; `2026-07-28` is current.

These choices follow the current MCP security model: the 2026 protocol is stateless and strengthens issuer/credential handling, while authorization binds tokens to the intended resource and prohibits passthrough. Tool descriptions remain untrusted and users retain control over invocation. See the [MCP 2026-07-28 release](https://blog.modelcontextprotocol.io/posts/2026-07-28/), [MCP authorization specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization), and [MCP security principles](https://modelcontextprotocol.io/specification/2025-06-18#security-and-trust--safety).

## Tenant Hardening

- Every resource lookup includes tenant ownership.
- Viewer identities can inspect but cannot modify registry or controls.
- Tenant-admin/platform-admin roles alone can change quotas and retention windows.
- `GET /api/v1/retention-preview` reports eligible record counts without mutation.
- PostgreSQL RLS applies the transaction-local `verideploy.tenant_id` to all tenant tables for non-owner application roles. Tenant-facing service entry points bind this setting before querying tenant rows.

## Proof

```bash
.venv/bin/pytest apps/api/tests/test_agentic_tenancy.py -q
docker compose --profile integration up -d postgres-test
VERIDEPLOY_TEST_POSTGRES_URL=postgresql+psycopg://verideploy:verideploy@127.0.0.1:5433/verideploy_test \
  .venv/bin/pytest apps/api/tests/test_postgres_integration.py -q
docker compose --profile integration stop postgres-test
```

## Failure Cases to Explain

- Unknown or wrongly typed profile fields fail request validation with `422`.
- An unapproved execute tool blocks the release even when its image evidence is clean.
- Remote MCP without audience/issuer validation blocks the release.
- A guessed workload ID from another tenant returns the same `404` as a missing ID.
- A tenant above quota receives an explainable `409`.
- RLS returns only rows matching the transaction tenant for a non-owner role.
