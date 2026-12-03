import pytest

from app.domain.csv_safety import sanitize_spreadsheet_cell
from app.domain.enums import QueueStatus
from app.domain.queue_state_machine import (
    ALLOWED_TRANSITIONS,
    assert_transition_allowed,
    can_transition,
)


def test_all_allowed_transitions_succeed() -> None:
    for current, targets in ALLOWED_TRANSITIONS.items():
        for target in targets:
            assert can_transition(current, target) is True
            assert_transition_allowed(current, target)


def test_illegal_transitions_rejected() -> None:
    illegal_pairs = [
        (QueueStatus.WAITING, QueueStatus.COMPLETED),
        (QueueStatus.WAITING, QueueStatus.IN_CONSULTATION),
        (QueueStatus.CANCELLED, QueueStatus.CALLED),
        (QueueStatus.COMPLETED, QueueStatus.WAITING),
        (QueueStatus.COMPLETED, QueueStatus.CALLED),
        (QueueStatus.SCHEDULED, QueueStatus.COMPLETED),
        (QueueStatus.IN_CONSULTATION, QueueStatus.CALLED),
    ]
    for current, target in illegal_pairs:
        assert can_transition(current, target) is False
        with pytest.raises(ValueError, match="Illegal queue transition"):
            assert_transition_allowed(current, target)


def test_csv_formula_injection_neutralization() -> None:
    assert sanitize_spreadsheet_cell("=HYPERLINK(\"http://evil\",\"click\")").startswith("'=")
    assert sanitize_spreadsheet_cell("+1+1") == "'+1+1"
    assert sanitize_spreadsheet_cell("-2+3") == "'-2+3"
    assert sanitize_spreadsheet_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_spreadsheet_cell("\t=1") == "'\t=1"
    assert sanitize_spreadsheet_cell("Normal Name") == "Normal Name"
    assert sanitize_spreadsheet_cell(None) == ""
