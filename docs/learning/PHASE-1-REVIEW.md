# Phase 1 Learning Review

Phase 1 engineering is complete. Harish marks this review complete only after running the flow and explaining the answers without reading generated text verbatim.

## Operate

- [ ] Start the API and portal from separate terminals.
- [ ] Create or reconnect to a tenant.
- [ ] Run one safe release and one blocked release.
- [ ] Create a SQLite backup and confirm migration head `0004_background_jobs`.
- [ ] Run Python and portal quality commands.

## Explain

- [ ] Why an artifact digest is stronger release identity than an image tag.
- [ ] Why missing evidence blocks rather than passes.
- [ ] How tenant filtering prevents an ID from becoming authorization.
- [ ] Authentication versus authorization; required token claims; viewer versus developer.
- [ ] Evidence revision invalidation and repeated-evaluation reuse.
- [ ] Idempotency key versus artifact uniqueness; how the database resolves concurrent retries.
- [ ] Why a job record is durable even though the Phase 1 local dispatcher is not Redis.
- [ ] Why SQLite is safe for the presentation but PostgreSQL is independently tested.
- [ ] How the blocked portal view connects a failed rule to remediation and audit history.

## Sign-Off

- **Date:**
- **Harish's summary:**
- **Concepts to revisit:**
