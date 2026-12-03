import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission, verify_csrf
from app.application.auth_service import AuthenticatedPrincipal
from app.application.queue_ops_service import QueueOpsService
from app.domain.rbac import Permission
from app.schemas.ops import (
    DoctorAvailabilityRequest,
    PriorityOverrideRequest,
    TransferRequest,
)
from app.schemas.queue import DoctorResponse, QueueActionRequest, QueueEntryResponse

router = APIRouter(prefix="/api/v1", tags=["queue-operations"])


@router.post(
    "/queue-entries/{entry_id}/priority",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def override_priority(
    entry_id: uuid.UUID,
    payload: PriorityOverrideRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_PRIORITY_OVERRIDE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QueueEntryResponse:
    service = QueueOpsService(db)
    return await service.set_priority(principal=principal, entry_id=entry_id, payload=payload)


@router.post(
    "/queue-entries/{entry_id}/hold",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def hold_patient(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: QueueActionRequest | None = None,
) -> QueueEntryResponse:
    service = QueueOpsService(db)
    return await service.hold_entry(
        principal=principal, entry_id=entry_id, payload=payload or QueueActionRequest()
    )


@router.post(
    "/queue-entries/{entry_id}/no-show",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def mark_no_show(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: QueueActionRequest | None = None,
) -> QueueEntryResponse:
    service = QueueOpsService(db)
    return await service.mark_no_show(
        principal=principal, entry_id=entry_id, payload=payload or QueueActionRequest()
    )


@router.post(
    "/queue-entries/{entry_id}/requeue",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def requeue_patient(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: QueueActionRequest | None = None,
) -> QueueEntryResponse:
    service = QueueOpsService(db)
    return await service.requeue_entry(
        principal=principal, entry_id=entry_id, payload=payload or QueueActionRequest()
    )


@router.post(
    "/queue-entries/{entry_id}/transfer",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def transfer_patient(
    entry_id: uuid.UUID,
    payload: TransferRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_TRANSFER)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QueueEntryResponse:
    service = QueueOpsService(db)
    return await service.transfer_entry(
        principal=principal, entry_id=entry_id, payload=payload
    )


@router.patch(
    "/doctors/{doctor_id}/availability",
    response_model=DoctorResponse,
    dependencies=[Depends(verify_csrf)],
)
async def update_doctor_availability(
    doctor_id: uuid.UUID,
    payload: DoctorAvailabilityRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorResponse:
    service = QueueOpsService(db)
    return await service.update_doctor_availability(
        principal=principal, doctor_id=doctor_id, payload=payload
    )
