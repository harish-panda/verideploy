# ADR 0001: Modular Monolith with Workers

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Build one FastAPI control-plane deployment with internal domain modules and a separately runnable worker process sharing versioned domain contracts. Do not use microservices in the MVP.

## Why and Consequences

It fits one developer, local resources and deadlines while keeping extraction possible. It requires disciplined module boundaries and makes the main API a larger failure domain, mitigated by worker isolation and tests.

