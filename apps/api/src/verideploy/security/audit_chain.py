"""A per-organization hash chain over the audit trail (ADR 0028).

Every sealed audit event stores a sequence number, the previous event's hash and its own
hash. The hash covers the event's fields and the previous hash, so editing, deleting,
inserting or reordering a sealed event breaks the chain from that point on. This makes the
log tamper-evident, not tamper-proof: someone with database access can still change it, but
not without verification noticing.

Events are written unsealed and sealed shortly afterwards, in one place, so concurrent
writers never contend for the next sequence number. Formula version 1 is frozen; changing
what is hashed needs a new version.

Offline check of an exported file:

    python -m verideploy.security.audit_chain verify audit-export.json
"""

import json
import sys
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

CHAIN_VERSION = "1"
GENESIS_HASH = "0" * 64


def canonical_time(value: datetime | str) -> str:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    # SQLite returns naive datetimes for timezone-aware columns; they are stored in UTC.
    value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return value.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def event_hash(fields: dict[str, Any], previous_hash: str) -> str:
    """Hash one event. ``fields`` needs the event's identity, content and time."""
    canonical = {
        "v": CHAIN_VERSION,
        "tenant_id": fields["tenant_id"],
        "sequence": fields["sequence"],
        "id": fields["id"],
        "actor_id": fields["actor_id"],
        "action": fields["action"],
        "target_type": fields["target_type"],
        "target_id": fields["target_id"],
        "outcome": fields["outcome"],
        "details": fields["details"] or {},
        "occurred_at": canonical_time(fields["occurred_at"]),
        "previous_hash": previous_hash,
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(encoded.encode()).hexdigest()


def verify_events(events: list[dict[str, Any]], *, continuous: bool) -> list[dict[str, Any]]:
    """Return problems in sealed events ordered by sequence; an empty list means intact.

    ``continuous`` also checks that sequences have no gaps and link to each other, which only
    holds for a complete trail rather than a filtered export.
    """
    problems: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for event in events:
        expected = event_hash(event, event["previous_hash"])
        if expected != event["event_hash"]:
            problems.append(
                {"sequence": event["sequence"], "event_id": event["id"], "problem": "modified"}
            )
        if continuous:
            expected_sequence = 1 if previous is None else previous["sequence"] + 1
            expected_previous = GENESIS_HASH if previous is None else previous["event_hash"]
            if event["sequence"] != expected_sequence:
                problems.append(
                    {
                        "sequence": event["sequence"],
                        "event_id": event["id"],
                        "problem": "missing_before"
                        if event["sequence"] > expected_sequence
                        else "out_of_order",
                    }
                )
            elif event["previous_hash"] != expected_previous:
                problems.append(
                    {"sequence": event["sequence"], "event_id": event["id"], "problem": "relinked"}
                )
        previous = event
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "verify":
        print("usage: python -m verideploy.security.audit_chain verify <audit-export.json>")
        return 2
    with open(argv[1], encoding="utf-8") as handle:
        export = json.load(handle)
    events = sorted(
        (event for event in export["events"] if event.get("sequence") is not None),
        key=lambda event: event["sequence"],
    )
    complete = not any(export.get("filters", {}).values())
    problems = verify_events(events, continuous=complete)
    if (
        complete
        and events
        and export.get("chain", {}).get("head_hash")
        not in (
            None,
            events[-1]["event_hash"],
        )
    ):
        problems.append({"sequence": events[-1]["sequence"], "problem": "head_mismatch"})
    scope = "complete trail" if complete else "filtered export (hashes only)"
    if problems:
        print(f"TAMPERED: {len(problems)} problem(s) in {len(events)} sealed events ({scope})")
        for problem in problems[:20]:
            print(f"  sequence {problem['sequence']}: {problem['problem']}")
        return 1
    print(f"INTACT: {len(events)} sealed events verified ({scope})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
