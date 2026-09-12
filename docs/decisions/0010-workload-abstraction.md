# ADR 0010: Common Workload Profile with Typed Extensions

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Applications, AI agents and MCP servers share identity, artifact, evidence, policy, decision and deployment contracts. Typed profile extensions add agent/MCP capabilities, tools, endpoints, secrets and data permissions.

## Consequences

The architecture avoids three separate pipelines and directly demonstrates the project claim. Profiles require schema versioning and workload-specific rules; arbitrary agent execution is out of scope.

