import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission, verify_csrf
from app.application.auth_service import AuthenticatedPrincipal
from app.application.display_service import DisplayService
from app.core.errors import AppError
from app.domain.rbac import Permission
from app.models.display import DisplayDevice
from app.schemas.display import (
    AnnouncementAckRequest,
    AnnouncementAckResponse,
    DisplayCreateRequest,
    DisplayResponse,
    DisplaySnapshotResponse,
    HeartbeatRequest,
    HeartbeatResponse,
    PairDeviceRequest,
    PairDeviceResponse,
    PairingCodeResponse,
)

router = APIRouter(prefix="/api/v1", tags=["displays"])


async def get_authenticated_display(
    db: Annotated[AsyncSession, Depends(get_db)],
    device_token: Annotated[str | None, Header(alias="X-Device-Token")] = None,
) -> DisplayDevice:
    if not device_token:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="DEVICE_TOKEN_REQUIRED",
            message="X-Device-Token header is required",
        )
    service = DisplayService(db)
    return await service.authenticate_device(device_token)


@router.get("/displays", response_model=list[DisplayResponse])
async def list_displays(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.DISPLAYS_MANAGE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DisplayResponse]:
    service = DisplayService(db)
    return await service.list_displays(principal.hospital_id)


@router.post(
    "/displays",
    response_model=DisplayResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_display(
    payload: DisplayCreateRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.DISPLAYS_MANAGE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DisplayResponse:
    service = DisplayService(db)
    return await service.create_display(principal=principal, payload=payload)


@router.post(
    "/displays/{display_id}/pairing-code",
    response_model=PairingCodeResponse,
    dependencies=[Depends(verify_csrf)],
)
async def issue_pairing_code(
    display_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.DISPLAYS_MANAGE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PairingCodeResponse:
    service = DisplayService(db)
    return await service.issue_pairing_code(principal=principal, display_id=display_id)


@router.post(
    "/displays/{display_id}/revoke",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def revoke_display(
    display_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.DISPLAYS_MANAGE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    service = DisplayService(db)
    await service.revoke_display(principal=principal, display_id=display_id)


@router.post("/displays/pair", response_model=PairDeviceResponse)
async def pair_display(
    payload: PairDeviceRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PairDeviceResponse:
    service = DisplayService(db)
    return await service.pair_device(payload.pairing_code)


@router.get("/displays/snapshot", response_model=DisplaySnapshotResponse)
async def get_display_snapshot(
    device: Annotated[DisplayDevice, Depends(get_authenticated_display)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DisplaySnapshotResponse:
    """Derives display identity strictly from device credential, never from path."""
    service = DisplayService(db)
    return await service.get_snapshot(device)


@router.post("/displays/heartbeat", response_model=HeartbeatResponse)
async def display_heartbeat(
    payload: HeartbeatRequest,
    device: Annotated[DisplayDevice, Depends(get_authenticated_display)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> HeartbeatResponse:
    service = DisplayService(db)
    return await service.record_heartbeat(device, payload)


@router.post(
    "/announcements/{announcement_event_id}/ack",
    response_model=AnnouncementAckResponse,
)
async def acknowledge_announcement(
    announcement_event_id: uuid.UUID,
    payload: AnnouncementAckRequest,
    device: Annotated[DisplayDevice, Depends(get_authenticated_display)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnnouncementAckResponse:
    service = DisplayService(db)
    return await service.record_announcement_ack(
        device=device,
        announcement_event_id=announcement_event_id,
        payload=payload,
    )
