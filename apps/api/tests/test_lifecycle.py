import pytest
from verideploy.domain.enums import ReleaseState
from verideploy.domain.lifecycle import InvalidReleaseTransition, transition


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ReleaseState.EVIDENCE_PENDING, ReleaseState.EVALUATING),
        (ReleaseState.EVALUATING, ReleaseState.APPROVED),
        (ReleaseState.EVALUATING, ReleaseState.WARNING),
        (ReleaseState.EVALUATING, ReleaseState.BLOCKED),
        (ReleaseState.APPROVED, ReleaseState.EVIDENCE_PENDING),
        (ReleaseState.WARNING, ReleaseState.EVIDENCE_PENDING),
        (ReleaseState.BLOCKED, ReleaseState.EVIDENCE_PENDING),
    ],
)
def test_allowed_release_transitions(current, target):
    assert transition(current.value, target) == target.value


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ReleaseState.EVIDENCE_PENDING, ReleaseState.APPROVED),
        (ReleaseState.APPROVED, ReleaseState.BLOCKED),
        (ReleaseState.BLOCKED, ReleaseState.EVALUATING),
    ],
)
def test_invalid_release_transitions_are_rejected(current, target):
    with pytest.raises(InvalidReleaseTransition):
        transition(current.value, target)
