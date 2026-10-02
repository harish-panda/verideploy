"""Audit sealing, verification and export; legal holds; evidence retention (ADR 0028)."""

import csv
import io
import json
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from verideploy.api.dependencies import RequestIdentity
from verideploy.database import bind_tenant
from verideploy.domain import service
from verideploy.domain.models import AuditChainHead, AuditEvent, Evidence, Release, now
from verideploy.domain.queries import _audit_query
from verideploy.security.audit_chain import GENESIS_HASH, event_hash, verify_events

MAX_EXPORT = 50_000
SEAL_BATCH = 5_000
# Pruning removes these raw fields; policy inputs such as counts and verified flags remain.
RAW_EVIDENCE_FIELDS = ("raw_report", "report", "redacted_findings", "identities")


# ---------- Sealing and verification ----------


def _fields(event: AuditEvent) -> dict:
    return {
        "tenant_id": event.tenant_id,
        "sequence": event.sequence,
        "id": event.id,
        "actor_id": event.actor_id,
        "action": event.action,
        "target_type": event.target_type,
        "target_id": event.target_id,
        "outcome": event.outcome,
        "details": event.details,
        "occurred_at": event.occurred_at,
        "previous_hash": event.previous_hash,
        "event_hash": event.event_hash,
    }


def seal_chain(session: Session, tenant_id: str) -> int:
    """Seal an organization's unsealed events in time order; return how many were sealed.

    PostgreSQL serializes sealers on the chain-head row lock. On SQLite a concurrent sealer
    fails the unique sequence constraint and its caller simply rolls back.
    """
    bind_tenant(session, tenant_id)
    head = session.scalar(
        select(AuditChainHead).where(AuditChainHead.tenant_id == tenant_id).with_for_update()
    )
    if head is None:
        head = AuditChainHead(tenant_id=tenant_id, sequence=0, event_hash=GENESIS_HASH)
        session.add(head)
        session.flush()
    events = session.scalars(
        select(AuditEvent)
        .where(AuditEvent.tenant_id == tenant_id, AuditEvent.sequence.is_(None))
        .order_by(AuditEvent.occurred_at, AuditEvent.id)
        .limit(SEAL_BATCH)
    )
    sealed = 0
    for event in events:
        event.sequence = head.sequence + 1
        event.previous_hash = head.event_hash
        event.event_hash = event_hash(_fields(event), head.event_hash)
        head.sequence = event.sequence
        head.event_hash = event.event_hash
        sealed += 1
    if sealed:
        head.updated_at = now()
        session.flush()
    return sealed


def seal_all(session: Session) -> int:
    """Seal every organization's pending events; used by the background loop."""
    tenants = list(
        session.scalars(
            select(AuditEvent.tenant_id).where(AuditEvent.sequence.is_(None)).distinct()
        )
    )
    total = 0
    for tenant_id in tenants:
        try:
            total += seal_chain(session, tenant_id)
            session.commit()
        except IntegrityError:
            # Another sealer won this round; its result is equally valid.
            session.rollback()
    return total


def _seal_now(session: Session, identity: RequestIdentity) -> None:
    try:
        seal_chain(session, identity.tenant_id)
        session.commit()
    except IntegrityError:
        session.rollback()


def check_chain(session: Session, identity: RequestIdentity) -> dict:
    """Seal pending events, then recompute every hash and link in the organization's chain.

    Unlike verify_chain this records nothing, so compliance reports can use it on every view.
    """
    service.assert_tenant(session, identity)
    _seal_now(session, identity)
    bind_tenant(session, identity.tenant_id)
    events = [
        _fields(event)
        for event in session.scalars(
            select(AuditEvent)
            .where(AuditEvent.tenant_id == identity.tenant_id, AuditEvent.sequence.is_not(None))
            .order_by(AuditEvent.sequence)
        )
    ]
    problems = verify_events(events, continuous=True)
    head = session.scalar(
        select(AuditChainHead).where(AuditChainHead.tenant_id == identity.tenant_id)
    )
    last = events[-1] if events else None
    head_sequence = head.sequence if head else 0
    head_hash = head.event_hash if head else GENESIS_HASH
    # A head ahead of the last event means sealed events were deleted from the end.
    if (last["sequence"] if last else 0) != head_sequence or (
        last["event_hash"] if last else GENESIS_HASH
    ) != head_hash:
        problems.append({"sequence": head_sequence, "event_id": None, "problem": "head_mismatch"})
    unsealed = session.scalar(
        select(func.count())
        .select_from(AuditEvent)
        .where(AuditEvent.tenant_id == identity.tenant_id, AuditEvent.sequence.is_(None))
    )
    result = {
        "valid": not problems,
        "sealed_events": len(events),
        "unsealed_events": int(unsealed or 0),
        "head_sequence": head_sequence,
        "head_hash": head_hash,
        "checked_at": now(),
        "problems": problems[:20],
        "problem_count": len(problems),
    }
    return result


def verify_chain(session: Session, identity: RequestIdentity) -> dict:
    """Check the chain on request and record that someone verified it."""
    result = check_chain(session, identity)
    problems = result.pop("problem_count")
    tenant = service.assert_tenant(session, identity)
    service.audit(
        session,
        identity,
        "audit.verified",
        tenant,
        {"valid": result["valid"], "sealed_events": result["sealed_events"], "problems": problems},
        outcome="success" if result["valid"] else "failure",
    )
    session.commit()
    return result


def export_audit(
    session: Session,
    identity: RequestIdentity,
    *,
    export_format: str,
    filters: dict,
) -> tuple[str, str, str]:
    """Return (content, media type, filename) for the filtered audit trail, oldest first."""
    tenant = service.assert_tenant(session, identity)
    _seal_now(session, identity)
    bind_tenant(session, identity.tenant_id)
    statement = _audit_query(
        identity,
        query=filters.get("q"),
        action=filters.get("action"),
        actor=filters.get("actor"),
        since=filters.get("since"),
    )
    if filters.get("outcome"):
        statement = statement.where(AuditEvent.outcome == filters["outcome"])
    events = list(
        session.scalars(
            statement.order_by(
                AuditEvent.sequence.is_(None), AuditEvent.sequence, AuditEvent.occurred_at
            ).limit(MAX_EXPORT + 1)
        )
    )
    if len(events) > MAX_EXPORT:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            {
                "code": "export_too_large",
                "message": f"Narrow the filters: exports hold at most {MAX_EXPORT} events.",
            },
        )
    exported_at = now()
    rows = [_fields(event) for event in events]
    stamp = exported_at.strftime("%Y%m%dT%H%M%SZ")
    active = {key: value for key, value in filters.items() if value}
    head = session.scalar(
        select(AuditChainHead).where(AuditChainHead.tenant_id == identity.tenant_id)
    )
    if export_format == "csv":
        buffer = io.StringIO()
        columns = [
            "sequence",
            "occurred_at",
            "actor_id",
            "action",
            "target_type",
            "target_id",
            "outcome",
            "details",
            "id",
            "previous_hash",
            "event_hash",
        ]
        writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "occurred_at": row["occurred_at"].isoformat(),
                    "details": json.dumps(row["details"], sort_keys=True),
                }
            )
        content, media_type = buffer.getvalue(), "text/csv"
    else:
        document = {
            "format": "verideploy-audit-export",
            "version": 1,
            "organization": {"id": tenant.id, "slug": tenant.slug, "name": tenant.name},
            "exported_at": exported_at.isoformat(),
            "exported_by": identity.actor_id,
            "filters": {key: str(value) for key, value in active.items()},
            "chain": {
                "head_sequence": head.sequence if head else 0,
                "head_hash": head.event_hash if head else GENESIS_HASH,
            },
            "events": [{**row, "occurred_at": row["occurred_at"].isoformat()} for row in rows],
        }
        content = json.dumps(document, indent=2, ensure_ascii=False, default=str)
        media_type = "application/json"
    service.audit(
        session,
        identity,
        "audit.exported",
        tenant,
        {"format": export_format, "events": len(rows), "filters": sorted(active)},
    )
    session.commit()
    return content, media_type, f"verideploy-audit-{tenant.slug}-{stamp}.{export_format}"


# ---------- Legal hold and retention ----------


def set_legal_hold(
    session: Session, identity: RequestIdentity, release_id: str, hold: bool, reason: str | None
) -> Release:
    release = service.get_release(session, identity, release_id)
    if hold and not (reason and reason.strip()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            {"code": "legal_hold_reason_required", "message": "Say why the release is held."},
        )
    if release.legal_hold == hold:
        return release
    release.legal_hold = hold
    release.legal_hold_reason = reason.strip() if hold and reason else None
    release.legal_hold_by = identity.actor_id if hold else None
    release.legal_hold_at = now() if hold else None
    service.audit(
        session,
        identity,
        "release.legal_hold_set" if hold else "release.legal_hold_released",
        release,
        {"reason": release.legal_hold_reason},
    )
    session.commit()
    session.refresh(release)
    return release


def _old_evidence(session: Session, identity: RequestIdentity, cutoff):
    return (
        select(Evidence, Release)
        .join(Release, Release.id == Evidence.release_id)
        .where(
            Evidence.tenant_id == identity.tenant_id,
            Evidence.observed_at < cutoff,
            Evidence.pruned_at.is_(None),
        )
    )


def preview_retention(session: Session, identity: RequestIdentity) -> dict:
    controls = service.get_tenant_controls(session, identity)
    current = now()
    evidence_cutoff = current - timedelta(days=controls.evidence_retention_days)
    audit_cutoff = current - timedelta(days=controls.audit_retention_days)
    candidates = held = 0
    for _, release in session.execute(_old_evidence(session, identity, evidence_cutoff)):
        if release.legal_hold:
            held += 1
        else:
            candidates += 1
    pruned = session.scalar(
        select(func.count())
        .select_from(Evidence)
        .where(Evidence.tenant_id == identity.tenant_id, Evidence.pruned_at.is_not(None))
    )
    audit_candidates = session.scalar(
        select(func.count())
        .select_from(AuditEvent)
        .where(AuditEvent.tenant_id == identity.tenant_id, AuditEvent.occurred_at < audit_cutoff)
    )
    return {
        "evidence_candidates": candidates,
        "evidence_held": held,
        "evidence_pruned": int(pruned or 0),
        "audit_candidates": int(audit_candidates or 0),
        "evidence_cutoff": evidence_cutoff,
        "audit_cutoff": audit_cutoff,
    }


def apply_retention(session: Session, identity: RequestIdentity) -> dict:
    """Remove raw reports from evidence past its retention window, skipping legal holds.

    Content hashes, summary facts and decisions stay, so every past decision can still be
    explained and its evidence matched to the original report by hash. Audit events are never
    deleted, because deleting them would break the hash chain; export them instead.
    """
    controls = service.get_tenant_controls(session, identity)
    cutoff = now() - timedelta(days=controls.evidence_retention_days)
    pruned = held = 0
    for evidence, release in session.execute(_old_evidence(session, identity, cutoff)):
        if release.legal_hold:
            held += 1
            continue
        evidence.payload = {
            **{
                key: value
                for key, value in evidence.payload.items()
                if key not in RAW_EVIDENCE_FIELDS
            },
            "pruned": True,
        }
        evidence.pruned_at = now()
        pruned += 1
    tenant = service.assert_tenant(session, identity)
    service.audit(
        session,
        identity,
        "retention.applied",
        tenant,
        {"evidence_pruned": pruned, "evidence_held": held, "cutoff": cutoff.isoformat()},
    )
    session.commit()
    return {"evidence_pruned": pruned, "evidence_held": held, "evidence_cutoff": cutoff}
