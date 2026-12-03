import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission, verify_csrf
from app.application.auth_service import AuthenticatedPrincipal
from app.application.queue_service import QueueService
from app.domain.rbac import Permission
from app.schemas.queue import (
    CompleteActionRequest,
    CompleteResponse,
    QueueActionRequest,
    QueueEntryResponse,
    RecallResponse,
)

router = APIRouter(prefix="/api/v1", tags=["queues"])


@router.get("/queues/{doctor_id}", response_model=list[QueueEntryResponse])
async def get_doctor_queue(
    doctor_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    service_date: Annotated[date | None, Query()] = None,
) -> list[QueueEntryResponse]:
    service = QueueService(db)
    return await service.get_doctor_queue(
        principal=principal,
        doctor_id=doctor_id,
        service_date=service_date,
    )


@router.post(
    "/queues/{doctor_id}/call-next",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def call_next_patient(
    doctor_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: QueueActionRequest | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> QueueEntryResponse:
    service = QueueService(db)
    return await service.call_next(
        principal=principal,
        doctor_id=doctor_id,
        payload=payload or QueueActionRequest(),
        idempotency_key=idempotency_key,
    )


@router.post(
    "/queue-entries/{entry_id}/call",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def call_selected_patient(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: QueueActionRequest | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> QueueEntryResponse:
    service = QueueService(db)
    return await service.call_selected(
        principal=principal,
        entry_id=entry_id,
        payload=payload or QueueActionRequest(),
        idempotency_key=idempotency_key,
    )


@router.post(
    "/queue-entries/{entry_id}/recall",
    response_model=RecallResponse,
    dependencies=[Depends(verify_csrf)],
)
async def recall_patient(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> RecallResponse:
    service = QueueService(db)
    return await service.recall_entry(
        principal=principal,
        entry_id=entry_id,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/queue-entries/{entry_id}/undo",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def undo_call(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: QueueActionRequest | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> QueueEntryResponse:
    service = QueueService(db)
    return await service.undo_call(
        principal=principal,
        entry_id=entry_id,
        payload=payload or QueueActionRequest(),
        idempotency_key=idempotency_key,
    )


@router.post(
    "/queue-entries/{entry_id}/start",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def start_consultation(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CONSULTATION)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> QueueEntryResponse:
    service = QueueService(db)
    return await service.start_consultation(
        principal=principal,
        entry_id=entry_id,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/queue-entries/{entry_id}/complete",
    response_model=CompleteResponse,
    dependencies=[Depends(verify_csrf)],
)
async def complete_consultation(
    entry_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CONSULTATION)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: CompleteActionRequest | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CompleteResponse:
    service = QueueService(db)
    return await service.complete_consultation(
        principal=principal,
        entry_id=entry_id,
        payload=payload or CompleteActionRequest(),
        idempotency_key=idempotency_key,
    )
