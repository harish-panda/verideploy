# ADR 0004: PostgreSQL Metadata and File-Backed Evidence

- **Status:** Accepted
- **Date:** 2026-09-12

## Decision

Store transactional metadata, normalized summaries, hashes and decisions in PostgreSQL. Store original reports behind an evidence-store interface using a bind-mounted local filesystem first; add S3-compatible storage only if needed.

## Consequences

This minimizes RAM and image usage while preserving an object-store migration path. Local files are not highly available, so integrity hashes, backups and missing-object handling are required.

