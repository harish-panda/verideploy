# ADR 0028: Tamper-Evident Audit, Legal Holds, Evidence Retention and Compliance Mapping

- **Status:** Accepted
- **Date:** 2026-09-30
- **Owner:** Harish
- **Relates to:** ADR 0018 (retention deferred), ADR 0025 (teams), roadmap phase C

## Context

Before this change:
- The audit trail was append-only through the application, but anyone with database access
  could edit or delete events, and nothing would notice.
- There was no way to export the trail for an auditor.
- Retention was preview-only. ADR 0018 deferred deletion because it could weaken audit
  proof.
- Nothing connected release decisions to the frameworks that organizations are assessed
  against.

## Decision

- **Hash-chained audit trail.**
  - Every audit event is sealed into a per-organization chain with a sequence number, the
    previous event's hash and its own SHA-256 hash.
  - The hash covers the event's identity, content, time and the previous hash
    (`security/audit_chain.py`, formula version 1, frozen).
  - Editing, deleting, reordering or re-linking a sealed event breaks the chain. A head
    record catches deletions from the end.
- **Asynchronous sealing.**
  - Events are written unsealed and sealed in time order by one step
    (`governance.seal_chain`). That step runs every background cycle
    (`VERIDEPLOY_BACKGROUND_ENABLED`, every `VERIDEPLOY_MONITORING_INTERVAL_SECONDS`) and
    immediately before every verification and export.
  - This way, concurrent writers never contend for the next sequence number.
  - On PostgreSQL, sealers are serialized by a row lock on the chain head. On SQLite, a
    losing sealer hits the unique sequence constraint and rolls back.
- **Verification.**
  - `GET /api/v1/audit-events/verify` seals, then recomputes the whole chain. It reports
    each problem as `modified`, `missing_before`, `out_of_order`, `relinked` or
    `head_mismatch`, and records the check as `audit.verified`.
  - Audit list items show each event's sequence and hash.
- **Export.**
  - `GET /api/v1/audit-events/export` returns JSON or CSV with the same filters as the list,
    including sequences and hashes.
  - The JSON form includes the chain head. `python -m verideploy.security.audit_chain verify
    <file>` checks it offline: the full chain for a complete export, and each event's hash
    for a filtered one.
  - Exports are audited as `audit.exported` and capped at 50,000 events.
- **Legal holds.**
  - `PUT /api/v1/releases/{id}/legal-hold` (organization admins) places a hold, with a
    required reason, or releases it. Both are audited.
  - Hold fields appear on release detail but not on the schema the evidence bundle hashes,
    so placing a hold never changes a bundle hash.
- **Retention.**
  - `POST /api/v1/retention/apply` (organization admins) removes raw reports (`raw_report`,
    `report`, `redacted_findings`, `identities`) from evidence older than the retention
    window. Evidence of releases on legal hold is skipped.
  - Content hashes, the policy's inputs (counts, verified flags, builder) and every decision
    are kept, so past decisions stay explainable and re-evaluation still works. Pruned
    evidence carries `pruned: true` and `pruned_at`.
  - Audit events are never deleted, because deleting them would break the chain;
    organizations export them instead. The retention preview reports prunable, held and
    already-pruned evidence.
- **Compliance mapping.**
  - `domain/compliance.py` maps rule identifiers, including wildcard patterns, to NIST SSDF,
    SOC 2 and EU CRA Annex I controls.
  - `GET /api/v1/compliance/report?framework=&team_id=` reports each control as met, at
    risk, failing or without evidence, from the current decision of each service's newest
    evaluated release, and lists the failing services with remediation.
  - The mapping is labelled indicative and is not a certification.
- **Portal:**
  - The Audit log gains an integrity check (naming each problem), JSON and CSV export, and a
    seal column.
  - Releases gain an evidence-bundle download and a legal-hold dialog and banner.
  - Settings gains a retention card with a consequence-listing confirmation.
  - A new Compliance page shows the framework tabs, a team filter, status tiles, controls
    with findings, and a report download.

## Alternatives Considered

- **Sealing inside every audited write.** Stronger, with no unsealed window, but it
  serializes all audited writes per organization and races on SQLite.
- **An external ledger or signed timestamps** (for example RFC 3161 or Sigstore Rekor). These
  resist a compromised database better, but they add an external service, so they remain
  future work.
- **Deleting old audit events after archiving them.** Deletion would break the chain, and
  anchoring checkpoints adds complexity without a clear need at this scale.
- **Deleting old evidence rows entirely.** That would orphan decisions and make them
  unexplainable. Pruning only the raw report keeps the decision trail whole.

## Consequences

### Positive

- Any edit or deletion of sealed audit history is detected in the portal, by the API and
  offline from an export.
- Retention reduces stored data without losing the ability to explain a decision, and legal
  holds protect evidence that matters.
- Teams see, in one place, which controls their latest releases support and what to fix.

### Negative or Risk

- The chain is tamper-evident, not tamper-proof. Someone with database access who rewrites
  the whole chain consistently goes undetected unless they are compared with an earlier
  export or head hash, so organizations should keep exports.
- Events stay unsealed for up to one background interval (30 seconds by default).
- Pruning removes raw reports for good, and the evidence bundle of a pruned release changes
  to show the pruning.
- The compliance mapping is interpretive and covers only what the rules evaluate.

## Validation

- `apps/api/tests/test_governance.py`:
  - sealing and an intact chain
  - edits, deletions and truncation detected
  - background sealing
  - JSON and CSV export, with offline verification that passes and then detects an edit
  - filtered export
  - legal hold rules and an unchanged bundle hash
  - retention with holds and preserved policy inputs
  - rule patterns
  - compliance status from the latest release per service, with team filters
  - organization isolation
- `apps/api/tests/test_postgres_integration.py`: sealing, verification and tamper detection
  on PostgreSQL, where JSON and `timestamptz` round-trips could change a hash, plus the RLS
  check covering `audit_chain_heads`.
- Portal tests cover:
  - the integrity result, both intact and tampered
  - export with the active filters
  - the legal-hold dialog, banner and role gating
  - retention confirmation
  - compliance controls with findings and framework switching
- A live browser run covered:
  - an exported trail that verified offline (62 events)
  - a database edit detected at event 5
  - a legal hold that kept 5 reports while retention pruned 15
