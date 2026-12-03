import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission, verify_csrf
from app.application.auth_service import AuthenticatedPrincipal
from app.application.queue_service import QueueService
from app.domain.rbac import Permission
from app.repositories.queue_repo import QueueRepository
from app.schemas.queue import (
    AppointmentCreateRequest,
    AppointmentResponse,
    DoctorResponse,
    QueueEntryResponse,
    RoomResponse,
)

router = APIRouter(prefix="/api/v1", tags=["appointments"])


@router.get("/doctors", response_model=list[DoctorResponse])
async def list_doctors(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DoctorResponse]:
    repo = QueueRepository(db)
    docs = await repo.list_doctors(principal.hospital_id)
    return [
        DoctorResponse(
            id=d.id,
            hospital_id=d.hospital_id,
            department_id=d.department_id,
            default_room_id=d.default_room_id,
            doctor_code=d.doctor_code,
            full_name=d.full_name,
            specialization=d.specialization,
            token_prefix=d.token_prefix,
            availability_status=d.availability_status,
        )
        for d in docs
    ]


@router.get("/rooms", response_model=list[RoomResponse])
async def list_rooms(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RoomResponse]:
    repo = QueueRepository(db)
    rooms = await repo.list_rooms(principal.hospital_id)
    return [
        RoomResponse(
            id=r.id,
            hospital_id=r.hospital_id,
            department_id=r.department_id,
            room_number=r.room_number,
            name=r.name,
        )
        for r in rooms
    ]


@router.get("/appointments", response_model=list[AppointmentResponse])
async def list_appointments(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    service_date: Annotated[date | None, Query()] = None,
    doctor_id: Annotated[uuid.UUID | None, Query()] = None,
) -> list[AppointmentResponse]:
    repo = QueueRepository(db)
    appts = await repo.list_appointments(
        hospital_id=principal.hospital_id,
        service_date=service_date,
        doctor_id=doctor_id,
    )
    return [
        AppointmentResponse(
            id=a.id,
            hospital_id=a.hospital_id,
            patient_id=a.patient_id,
            doctor_id=a.doctor_id,
            department_id=a.department_id,
            room_id=a.room_id,
            appointment_code=a.appointment_code,
            appointment_type=a.appointment_type,
            service_date=a.service_date,
            scheduled_time=a.scheduled_time,
            status=a.status,
            checked_in_at=a.checked_in_at,
        )
        for a in appts
    ]


@router.post(
    "/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_appointment(
    payload: AppointmentCreateRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.APPOINTMENTS_MANAGE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> AppointmentResponse:
    service = QueueService(db)
    return await service.create_appointment(
        principal=principal,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/appointments/{appointment_id}/check-in",
    response_model=QueueEntryResponse,
    dependencies=[Depends(verify_csrf)],
)
async def check_in_appointment(
    appointment_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.APPOINTMENTS_MANAGE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> QueueEntryResponse:
    service = QueueService(db)
    return await service.check_in_appointment(
        principal=principal,
        appointment_id=appointment_id,
        idempotency_key=idempotency_key,
    )
