from verideploy.domain.enums import ReleaseState


class InvalidReleaseTransition(ValueError):
    pass


ALLOWED_TRANSITIONS: dict[ReleaseState, frozenset[ReleaseState]] = {
    ReleaseState.EVIDENCE_PENDING: frozenset({ReleaseState.EVALUATING}),
    ReleaseState.EVALUATING: frozenset(
        {ReleaseState.APPROVED, ReleaseState.WARNING, ReleaseState.BLOCKED}
    ),
    ReleaseState.APPROVED: frozenset({ReleaseState.EVIDENCE_PENDING}),
    ReleaseState.WARNING: frozenset({ReleaseState.EVIDENCE_PENDING}),
    ReleaseState.BLOCKED: frozenset({ReleaseState.EVIDENCE_PENDING}),
}


def transition(current: str, target: ReleaseState) -> str:
    """Return the validated target state without mutating persistence."""
    current_state = ReleaseState(current)
    if target not in ALLOWED_TRANSITIONS.get(current_state, frozenset()):
        raise InvalidReleaseTransition(f"Cannot transition from {current_state} to {target}")
    return target.value
