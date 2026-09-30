# ADR 0027: Server-Side Lists, an Approver Inbox and Release Comparison

- **Status:** Accepted
- **Date:** 2026-09-30
- **Owner:** Harish
- **Relates to:** ADR 0023 (portal information architecture), ADR 0025 (teams), ADR 0026
  (monitoring), roadmap phase B

## Context

The portal downloaded every release and every audit event once, then filtered, sorted and
paged them in the browser. That stops working as an organization grows, and it made list
counts and pages disagree with the server. The release list did not say which service or
team a release belonged to, so it did not work for an organization with many teams.
Decisions waiting on people were spread across several pages:
- rollouts awaiting approval
- releases with warnings
- rollbacks recommended by monitoring

There was also no way to see what changed between two releases of the same service.

## Decision

- **Lists are filtered, counted and paged by the database.**
  - `GET /api/v1/releases` accepts `state` (including `pending`), `team_id` (a team or
    `shared`), `workload_id`, `q`, `sort` (`newest`, `oldest`, `status`, `author`),
    `limit` (1 to 500, default 100) and `offset`.
  - `GET /api/v1/audit-events` accepts `outcome`, `q`, `action` (an exact action or a
    family prefix such as `release`), `actor`, `since`, `order`, `limit` and `offset`.
  - Both still return a JSON list, so existing clients keep working. The filtered total is
    in the `X-Total-Count` header.
  - Searches are case-insensitive, and `LIKE` wildcards in them are escaped.
- **Counts for tabs.** `GET /releases/stats` and `GET /audit-events/stats` return per-status
  and per-outcome counts under the same non-status filters.
- **Releases carry context.** Release list items add the workload's name and type, the
  project, and the owning team. The response is a superset of the old one.
- **Inbox.** `GET /api/v1/inbox` returns, oldest first:
  - rollouts awaiting approval
  - releases in `warning`
  - open alerts that recommend a rollback, grouped into one decision per service

  Each item states whether the caller can act on it, and if not, why: separation of duties,
  or the caller's role. The inbox shows nothing the caller could not already read.
  Approving from the inbox requires a written reason, which is audited.
- **Comparison.** The portal's `#/compare?a=&b=` page compares two releases of the same
  service. It fetches both release details and diffs them in the browser:
  - identity and decision
  - rule outcomes, changed rules first, with an "only changes" filter
  - scan facts
  - delivery

  It adds no API.
- **Portal wiring.** App state keeps only summaries: status counts, the five latest
  releases, recent activity and the inbox count. Releases and Audit log fetch their own
  pages. Searches are debounced. A refetch keeps the previous page on screen, dimmed.
  Approvers no longer see a "View only" label.

## Alternatives Considered

- **A page envelope object** (`{items, total}`). Cleaner, but it would break every existing
  client and test. The header keeps the contract backward compatible.
- **Cursor pagination.** Better for very large, fast-changing lists, but offset paging
  matches the portal's numbered pages and is enough at this scale.
- **A server-side comparison endpoint.** Unnecessary: both releases are already readable in
  full, and the diff is presentation.

## Consequences

### Positive

- Page size, not history size, bounds list latency and payload size, and counts always
  agree with the server.
- One place shows every decision waiting on a person, with the reason when someone cannot
  act.
- Reviewers can see exactly which rules and scan facts changed between two releases.

### Negative or Risk

- Offset paging can skip or repeat a row if releases arrive while someone is paging.
- `q` uses `LIKE` over several columns without a full-text index. That is acceptable at this
  scale, and a search index is future work.
- Acknowledging a grouped rollback decision acknowledges each alert in turn. If one request
  fails, the others may already be acknowledged; the portal reports the error and reloads.

## Validation

- `apps/api/tests/test_lists_and_inbox.py`:
  - service and team context on list items
  - server paging and its bounds
  - every release filter and sort
  - literal wildcards
  - stats under filters
  - organization isolation
  - audit filters, order and stats
  - the inbox with grouped rollbacks, can-act rules for approvers, creators and viewers,
    and removal after approval
- `apps/api/tests/test_postgres_integration.py` runs the same queries on PostgreSQL.
- Portal tests cover:
  - the Releases and Audit log requests against a fake server that applies the same
    parameters, including debouncing
  - team filter links
  - inbox approval with a reason, blocked explanations and grouped acknowledgement
  - the comparison defaults, rule and scan diffs, the change filter and the swap
- The mocked Playwright suite passed.
- A live browser run covered:
  - team and search filtering with matching counts
  - comparing a release with warnings against an approved one
  - audit category filtering
  - an approval refused for the release author and completed by an approver from the inbox
  - a mobile width without horizontal overflow
