"""Transactional outbox dispatcher with retry, dead-letter, and restart recovery."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.enums import OutboxStatus
from app.models.system import OutboxEvent

MAX_OUTBOX_ATTEMPTS = 5

EventSink = Callable[[dict[str, object]], Awaitable[None]]


class OutboxDispatcher:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        sink: EventSink,
        *,
        max_attempts: int = MAX_OUTBOX_ATTEMPTS,
    ) -> None:
        self._session_factory = session_factory
        self._sink = sink
        self._max_attempts = max_attempts

    async def dispatch_pending_batch(self, limit: int = 50) -> int:
        """Read committed PENDING/FAILED events, publish to sink, update status."""
        published_count = 0
        async with self._session_factory() as session:
            stmt = (
                select(OutboxEvent)
                .where(
                    OutboxEvent.status.in_(
                        [OutboxStatus.PENDING.value, OutboxStatus.FAILED.value]
                    ),
                    OutboxEvent.attempts < self._max_attempts,
                )
                .order_by(OutboxEvent.created_at.asc())
                .limit(limit)
            )
            events = list((await session.execute(stmt)).scalars().all())
            for evt in events:
                if evt.sequence_number == 0:
                    max_seq_stmt = select(
                        func.coalesce(func.max(OutboxEvent.sequence_number), 0)
                    ).where(
                        OutboxEvent.hospital_id == evt.hospital_id,
                        OutboxEvent.scope_type == evt.scope_type,
                        OutboxEvent.scope_id == evt.scope_id,
                    )
                    max_seq = int((await session.execute(max_seq_stmt)).scalar_one())
                    evt.sequence_number = max_seq + 1

                envelope: dict[str, object] = {
                    "event_id": str(evt.id),
                    "event_type": evt.event_type,
                    "hospital_id": str(evt.hospital_id),
                    "scope_type": evt.scope_type,
                    "scope_id": evt.scope_id,
                    "sequence_number": evt.sequence_number,
                    "timestamp": evt.created_at.isoformat(),
                    "payload": evt.payload,
                }
                try:
                    await self._sink(envelope)
                    evt.status = OutboxStatus.PUBLISHED.value
                    evt.published_at = datetime.now(UTC)
                    evt.attempts += 1
                    evt.last_error = None
                    published_count += 1
                except Exception as exc:
                    evt.attempts += 1
                    evt.last_error = str(exc)[:500]
                    if evt.attempts >= self._max_attempts:
                        evt.status = OutboxStatus.DEAD_LETTER.value
                    else:
                        evt.status = OutboxStatus.FAILED.value
            await session.commit()
        return published_count
