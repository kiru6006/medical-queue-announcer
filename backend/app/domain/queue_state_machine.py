from app.domain.enums import QueueStatus

ALLOWED_TRANSITIONS: dict[QueueStatus, frozenset[QueueStatus]] = {
    QueueStatus.SCHEDULED: frozenset(
        {
            QueueStatus.CHECKED_IN,
            QueueStatus.WAITING,
            QueueStatus.CANCELLED,
        }
    ),
    QueueStatus.CHECKED_IN: frozenset(
        {
            QueueStatus.WAITING,
            QueueStatus.ON_HOLD,
            QueueStatus.CANCELLED,
        }
    ),
    QueueStatus.WAITING: frozenset(
        {
            QueueStatus.CALLED,
            QueueStatus.ON_HOLD,
            QueueStatus.CANCELLED,
            QueueStatus.TRANSFERRED,
        }
    ),
    QueueStatus.CALLED: frozenset(
        {
            QueueStatus.IN_CONSULTATION,
            QueueStatus.WAITING,  # Audited undo only
            QueueStatus.RECALL_PENDING,
            QueueStatus.NO_SHOW,
            QueueStatus.ON_HOLD,
            QueueStatus.TRANSFERRED,
        }
    ),
    QueueStatus.RECALL_PENDING: frozenset(
        {
            QueueStatus.CALLED,
            QueueStatus.IN_CONSULTATION,
            QueueStatus.NO_SHOW,
            QueueStatus.ON_HOLD,
            QueueStatus.WAITING,
        }
    ),
    QueueStatus.IN_CONSULTATION: frozenset(
        {
            QueueStatus.COMPLETED,
            QueueStatus.ON_HOLD,
            QueueStatus.TRANSFERRED,
        }
    ),
    QueueStatus.ON_HOLD: frozenset(
        {
            QueueStatus.WAITING,
            QueueStatus.CANCELLED,
            QueueStatus.NO_SHOW,
            QueueStatus.TRANSFERRED,
        }
    ),
    QueueStatus.NO_SHOW: frozenset(
        {
            QueueStatus.WAITING,  # Requeue
        }
    ),
    QueueStatus.TRANSFERRED: frozenset(
        {
            QueueStatus.WAITING,
        }
    ),
    QueueStatus.COMPLETED: frozenset(),
    QueueStatus.CANCELLED: frozenset(),
}


def can_transition(current: QueueStatus, target: QueueStatus) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def assert_transition_allowed(current: QueueStatus, target: QueueStatus) -> None:
    if not can_transition(current, target):
        raise ValueError(f"Illegal queue transition: {current.value} -> {target.value}")
