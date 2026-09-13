# Three-Workload Runtime Proof

**Date:** 2026-09-14
**Tested implementation:** `fa69a18bbe2f73298839738bef9ff1da23e4f0ae`

## Verified Processes

The same source and shared Python image ran as three independent services in both Docker
Compose and kind Kubernetes:

- `verideploy-api`: cloud-native FastAPI control plane
- `verideploy-release-advisor-agent`: bounded release-advisor agent
- `verideploy-release-safety-mcp`: read-only MCP server

All three Kubernetes Deployments reached `1/1` Ready with zero restarts during verification.
The agent and MCP server each requested 25m CPU and 64 MiB memory and retained explicit
limits, probes and non-root security contexts.

## Protocol Proof

The official MCP Python SDK 2.2 negotiated protocol `2026-07-28` over stateless Streamable
HTTP. The agent discovered:

```text
assess_release_readiness
explain_workload_controls
```

The safe case called `assess_release_readiness` and returned `accept` because the policy was
approved, the deployment was healthy and the rollout was promoted.

The unsafe MCP case returned `block` for failed rule
`mcp.token_passthrough_disabled` and instructed the operator to remediate, replace evidence
and re-evaluate.

Both responses retained an inspect, discover, call-tool and explain trace.

## Quality Proof

- API suite: 133 passed, 2 optional PostgreSQL cases skipped
- Statement coverage: 96 percent across 1,972 statements
- Agent/MCP focused coverage: 96 percent; MCP server module: 100 percent
- Portal: 6 component tests, lint and production build passed
- Live Chrome: 5 scenarios passed
- PostgreSQL migration and RLS profile: 2 integration tests passed
- Compose: API, portal, agent, MCP server and PostgreSQL healthy
- Kubernetes: all three workload Deployments `1/1`

Visual proof: `docs/evidence/screenshots/phase6-three-workloads.png`.

## Operational Boundary

The default engine is `deterministic-offline`; no model or API key is required. An optional
Ollama adapter is implemented and its success and failure fallback paths are tested, but
Ollama is not installed on this Mac.

The agent and MCP server are present in the local Kustomize overlay. They were applied and
verified directly from the working tree. Argo CD continues to report the earlier remote
revision until these commits are pushed to the private GitHub repository.
