# ADR 0020 - Runnable Agent and MCP Demonstration

**Status:** Accepted

**Date:** 2026-09-14

## Context

Phase 5 proved typed AI-agent and MCP-server release profiles but did not run those workload
types. A reviewer could therefore mistake metadata validation for runtime integration. The
project needs a small, reliable demonstration that proves separate processes and one real
agent-to-MCP interaction without adding a paid model dependency or autonomous production
authority.

## Decision

Add a bounded release-advisor agent and a read-only release-safety MCP server to the existing
Python package. Run them as separate processes from the same container image to avoid three
nearly identical images.

Use the official MCP Python SDK v2 and stateless Streamable HTTP. The MCP server exposes two
read-only tools: release-readiness assessment and workload-control explanation. The agent
discovers tools through MCP before calling one and retains a four-step trace.

Use a deterministic offline answer composer by default. Support Ollama through optional
environment variables, but never require a model download or API key for the presentation.
The MCP tool result remains authoritative even when a model generates the wording.

Include the services in Docker Compose and the local Kustomize overlay. Add portal health and
agent-run controls, focused tests, live browser evidence and fail-closed verification scripts.

## Consequences

- All three workload types now have real local runtime processes.
- The demonstration remains free and reliable without internet access.
- One shared image reduces storage, build time and dependency drift.
- The default agent is bounded and deterministic; it must not be described as a general
  autonomous LLM agent.
- The local MCP endpoint has no production OAuth or TLS termination and must not be exposed to
  untrusted networks.
- Arbitrary tool execution, production mutation and prompt-injection defense remain future
  work.
