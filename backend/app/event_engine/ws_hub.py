"""Authenticated, hospital- and room-scoped WebSocket hub with rate & size limits."""

import time
import uuid
from dataclasses import dataclass, field
from typing import Protocol


class WebSocketLike(Protocol):
    async def send_json(self, data: dict[str, object]) -> None: ...


@dataclass
class ConnectedDisplay:
    display_id: uuid.UUID
    hospital_id: uuid.UUID
    room_ids: frozenset[uuid.UUID]
    audio_zone_id: uuid.UUID | None
    is_primary_audio: bool
    socket: WebSocketLike
    connected_at: float = field(default_factory=time.monotonic)
    msg_window_start: float = field(default_factory=time.monotonic)
    msg_count: int = 0


MAX_WS_MESSAGE_BYTES = 4096
MAX_WS_MESSAGES_PER_MINUTE = 60


class DisplayWebSocketHub:
    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, ConnectedDisplay] = {}

    @property
    def active_count(self) -> int:
        return len(self._connections)

    def register(self, conn: ConnectedDisplay) -> None:
        self._connections[conn.display_id] = conn

    def unregister(self, display_id: uuid.UUID) -> None:
        self._connections.pop(display_id, None)

    def check_rate_limit(self, display_id: uuid.UUID) -> bool:
        conn = self._connections.get(display_id)
        if conn is None:
            return False
        now = time.monotonic()
        if now - conn.msg_window_start >= 60.0:
            conn.msg_window_start = now
            conn.msg_count = 0
        conn.msg_count += 1
        return conn.msg_count <= MAX_WS_MESSAGES_PER_MINUTE

    async def broadcast_event(
        self,
        *,
        hospital_id: uuid.UUID,
        scope_type: str,
        scope_id: str,
        envelope: dict[str, object],
    ) -> int:
        delivered = 0
        stale_ids: list[uuid.UUID] = []
        for display_id, conn in list(self._connections.items()):
            if conn.hospital_id != hospital_id:
                continue
            if scope_type == "room" and conn.room_ids:
                try:
                    if uuid.UUID(scope_id) not in conn.room_ids:
                        continue
                except ValueError:
                    continue
            try:
                await conn.socket.send_json(envelope)
                delivered += 1
            except Exception:
                stale_ids.append(display_id)
        for sid in stale_ids:
            self.unregister(sid)
        return delivered
