# Learning Protocol

## Goal

Harish should finish the project able to build, debug, operate and explain it during interviews and the viva. Code completion alone is not success.

## Lesson Cycle

Every meaningful technology follows this sequence:

1. **Purpose:** identify the real problem and why the project needs the technology.
2. **Mental model:** explain the minimum concepts and where data/control flows.
3. **Observe:** run or inspect the smallest working example.
4. **Implement:** Harish writes or changes a bounded part with guidance.
5. **Review:** inspect correctness, security, maintainability and failure behavior.
6. **Break and recover:** trigger one safe failure and diagnose it.
7. **Prove:** run tests or capture evidence.
8. **Explain:** Harish summarizes the design and trade-offs in their own words.

## Required Learning Record

For each milestone, `LEARNING-LOG.md` records:

- Concept and purpose
- Files and commands used
- What Harish implemented or changed
- Failure reproduced and diagnosis
- Proof/test result
- Questions Harish can answer
- Remaining confusion or follow-up

## Assistance Levels

- **Level 1 — Explain:** concepts and architecture; no code.
- **Level 2 — Guide:** pseudocode, file locations and checkpoints.
- **Level 3 — Pair:** small code changes with line-by-line reasoning.
- **Level 4 — Implement and teach:** Codex implements when integration, deadlines or recovery require it, then provides a walkthrough and an exercise.

Default to Level 2 or 3 for learning-critical work. Use Level 4 deliberately, not automatically.

## Phase 1 Learning Outcomes

Harish should be able to explain and operate:

- HTTP request/response, FastAPI routing, validation and dependency injection
- SQLAlchemy models, sessions, tenant filters and migrations
- Release states, evidence normalization and deterministic policy evaluation
- Authentication versus authorization and tenant isolation
- Unit, integration and API tests; coverage meaning and limitations
- Environment configuration, local SQLite persistence, backup and restore
- Container image versus running container and Compose service relationships
- CI checks and why failures block merging

