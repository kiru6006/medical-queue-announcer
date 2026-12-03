"""Authenticated, Origin-validated WebSocket endpoint for TV displays.

Hard rules:
- No tokens in URL query strings. Device token passed via X-Device-Token header
  or Sec-WebSocket-Protocol (`device-token.<token>`).
- Origin header validated against configured CORS origins.
- Enforces message size and per-connection rate limits.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

from app.application.display_service import DisplayService
from app.event_engine.ws_hub import (
    MAX_WS_MESSAGE_BYTES,
    ConnectedDisplay,
    DisplayWebSocketHub,
)
from app.models.display import DisplayAssignment

router = APIRouter(tags=["websocket"])


def _extract_device_token(websocket: WebSocket) -> tuple[str | None, str | None]:
    header_tok = websocket.headers.get("x-device-token")
    if header_tok:
        return header_tok, None
    proto_header = websocket.headers.get("sec-websocket-protocol", "")
    for proto in (p.strip() for p in proto_header.split(",") if p.strip()):
        if proto.startswith("device-token."):
            return proto.removeprefix("device-token."), proto
    return None, None


@router.websocket("/api/v1/ws/display")
async def display_websocket(websocket: WebSocket) -> None:
    settings = websocket.app.state.settings
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.cors_origin_list:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Origin not allowed")
        return

    raw_token, accepted_subprotocol = _extract_device_token(websocket)
    if not raw_token:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION, reason="Device credential required"
        )
        return

    session_factory = websocket.app.state.session_factory
    async with session_factory() as db:
        service = DisplayService(db)
        try:
            device = await service.authenticate_device(raw_token)
        except Exception:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION, reason="Invalid device credential"
            )
            return
        room_ids = frozenset(
            (
                await db.execute(
                    select(DisplayAssignment.room_id).where(
                        DisplayAssignment.display_device_id == device.id
                    )
                )
            )
            .scalars()
            .all()
        )

    await websocket.accept(subprotocol=accepted_subprotocol)
    hub: DisplayWebSocketHub = websocket.app.state.ws_hub
    conn = ConnectedDisplay(
        display_id=device.id,
        hospital_id=device.hospital_id,
        room_ids=room_ids,
        audio_zone_id=device.audio_zone_id,
        is_primary_audio=device.is_primary_audio,
        socket=websocket,
    )
    hub.register(conn)

    try:
        await websocket.send_json(
            {
                "event_type": "display.connected",
                "display_id": str(device.id),
                "is_primary_audio": device.is_primary_audio,
            }
        )
        while True:
            raw_text = await websocket.receive_text()
            if len(raw_text.encode("utf-8")) > MAX_WS_MESSAGE_BYTES:
                await websocket.close(
                    code=status.WS_1009_MESSAGE_TOO_BIG, reason="Message size limit exceeded"
                )
                break
            if not hub.check_rate_limit(device.id):
                await websocket.close(
                    code=status.WS_1008_POLICY_VIOLATION, reason="Rate limit exceeded"
                )
                break
            if raw_text == "ping":
                await websocket.send_json({"event_type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        hub.unregister(device.id)
