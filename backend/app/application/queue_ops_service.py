import uuid

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import AuthenticatedPrincipal
from app.application.queue_service import _to_queue_entry_response
from app.core.errors import AppError
from app.domain.enums import DoctorAvailability, QueueStatus
from app.domain.queue_state_machine import can_transition
from app.repositories.auth_repo import AuthRepository
from app.repositories.queue_repo import QueueRepository
from app.schemas.ops import (
    DoctorAvailabilityRequest,
    PriorityOverrideRequest,
    TransferRequest,
)
from app.schemas.queue import DoctorResponse, QueueActionRequest, QueueEntryResponse


class QueueOpsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = QueueRepository(session)
        self._audit = AuthRepository(session)

    @staticmethod
    def _primary_role(principal: AuthenticatedPrincipal) -> str | None:
        return next(iter(sorted(r.value for r in principal.roles)), None)

    async def set_priority(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: PriorityOverrideRequest,
    ) -> QueueEntryResponse:
        entry = await self._repo.get_queue_entry(principal.hospital_id, entry_id, for_update=True)
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        prev_priority = entry.priority_level
        entry.priority_level = payload.priority_level
        entry.priority_reason = payload.reason.strip()
        entry.version += 1

        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=self._primary_role(principal),
            action="queue.priority.overridden",
            entity_type="queue_entry",
            entity_id=str(entry.id),
            metadata={
                "from_priority": prev_priority,
                "to_priority": payload.priority_level,
                "reason": entry.priority_reason,
            },
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="queue.updated",
            scope_type="doctor",
            scope_id=str(entry.doctor_id),
            payload={"queue_entry_id": str(entry.id), "priority_level": entry.priority_level},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        await self._session.commit()
        return _to_queue_entry_response(entry, patient)

    async def hold_entry(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: QueueActionRequest,
    ) -> QueueEntryResponse:
        entry = await self._repo.get_queue_entry(principal.hospital_id, entry_id, for_update=True)
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        current = QueueStatus(entry.status)
        if not can_transition(current, QueueStatus.ON_HOLD):
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ILLEGAL_STATE_TRANSITION",
                message=f"Cannot place entry on hold from {entry.status}",
            )
        entry.status = QueueStatus.ON_HOLD.value
        entry.room_id = None
        entry.version += 1
        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.ON_HOLD.value,
            actor_user_id=principal.user_id,
            reason=payload.reason or "Placed on hold",
        )
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=self._primary_role(principal),
            action="queue.patient.held",
            entity_type="queue_entry",
            entity_id=str(entry.id),
            metadata={"reason": payload.reason or "Placed on hold"},
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="queue.updated",
            scope_type="doctor",
            scope_id=str(entry.doctor_id),
            payload={"queue_entry_id": str(entry.id), "status": QueueStatus.ON_HOLD.value},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        await self._session.commit()
        return _to_queue_entry_response(entry, patient)

    async def mark_no_show(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: QueueActionRequest,
    ) -> QueueEntryResponse:
        entry = await self._repo.get_queue_entry(principal.hospital_id, entry_id, for_update=True)
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        current = QueueStatus(entry.status)
        if not can_transition(current, QueueStatus.NO_SHOW):
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ILLEGAL_STATE_TRANSITION",
                message=f"Cannot mark no-show from {entry.status}",
            )
        entry.status = QueueStatus.NO_SHOW.value
        entry.room_id = None
        entry.version += 1
        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.NO_SHOW.value,
            actor_user_id=principal.user_id,
            reason=payload.reason or "Patient absent",
        )
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=self._primary_role(principal),
            action="queue.patient.no_show",
            entity_type="queue_entry",
            entity_id=str(entry.id),
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="patient.no_show",
            scope_type="doctor",
            scope_id=str(entry.doctor_id),
            payload={"queue_entry_id": str(entry.id), "token_number": entry.token_number},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        await self._session.commit()
        return _to_queue_entry_response(entry, patient)

    async def requeue_entry(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: QueueActionRequest,
    ) -> QueueEntryResponse:
        entry = await self._repo.get_queue_entry(principal.hospital_id, entry_id, for_update=True)
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        current = QueueStatus(entry.status)
        if current not in {QueueStatus.ON_HOLD, QueueStatus.NO_SHOW}:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ILLEGAL_STATE_TRANSITION",
                message=f"Cannot requeue from {entry.status}",
            )
        entry.status = QueueStatus.WAITING.value
        entry.version += 1
        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.WAITING.value,
            actor_user_id=principal.user_id,
            reason=payload.reason or "Requeued",
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="queue.updated",
            scope_type="doctor",
            scope_id=str(entry.doctor_id),
            payload={"queue_entry_id": str(entry.id), "status": QueueStatus.WAITING.value},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        await self._session.commit()
        return _to_queue_entry_response(entry, patient)

    async def transfer_entry(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: TransferRequest,
    ) -> QueueEntryResponse:
        """Transfer patient to another doctor while preserving original checked_in_at."""
        entry = await self._repo.get_queue_entry(principal.hospital_id, entry_id, for_update=True)
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        target_doctor = await self._repo.get_doctor(
            principal.hospital_id, payload.target_doctor_id
        )
        if target_doctor is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DOCTOR_NOT_FOUND",
                message="Target doctor not found",
            )
        current = QueueStatus(entry.status)
        if not can_transition(current, QueueStatus.TRANSFERRED):
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ILLEGAL_STATE_TRANSITION",
                message=f"Cannot transfer from {entry.status}",
            )

        from_doctor_id = entry.doctor_id
        entry.doctor_id = target_doctor.id
        entry.room_id = None
        entry.called_at = None
        entry.status = QueueStatus.WAITING.value
        entry.version += 1

        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.TRANSFERRED.value,
            actor_user_id=principal.user_id,
            reason=payload.reason.strip(),
        )
        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=QueueStatus.TRANSFERRED.value,
            to_status=QueueStatus.WAITING.value,
            actor_user_id=principal.user_id,
            reason=f"Transferred to {target_doctor.doctor_code}",
        )
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=self._primary_role(principal),
            action="queue.patient.transferred",
            entity_type="queue_entry",
            entity_id=str(entry.id),
            metadata={
                "from_doctor_id": str(from_doctor_id),
                "to_doctor_id": str(target_doctor.id),
                "reason": payload.reason.strip(),
            },
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="patient.transferred",
            scope_type="doctor",
            scope_id=str(target_doctor.id),
            payload={
                "queue_entry_id": str(entry.id),
                "from_doctor_id": str(from_doctor_id),
                "to_doctor_id": str(target_doctor.id),
            },
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        await self._session.commit()
        return _to_queue_entry_response(entry, patient)

    async def update_doctor_availability(
        self,
        *,
        principal: AuthenticatedPrincipal,
        doctor_id: uuid.UUID,
        payload: DoctorAvailabilityRequest,
    ) -> DoctorResponse:
        doctor = await self._repo.get_doctor(principal.hospital_id, doctor_id)
        if doctor is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DOCTOR_NOT_FOUND",
                message="Doctor not found",
            )
        prev = doctor.availability_status
        doctor.availability_status = payload.availability_status.value
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=self._primary_role(principal),
            action="doctor.availability.changed",
            entity_type="doctor",
            entity_id=str(doctor.id),
            metadata={"from": prev, "to": doctor.availability_status},
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="doctor.availability_changed",
            scope_type="doctor",
            scope_id=str(doctor.id),
            payload={
                "doctor_id": str(doctor.id),
                "availability_status": doctor.availability_status,
            },
        )
        await self._session.commit()
        return DoctorResponse(
            id=doctor.id,
            hospital_id=doctor.hospital_id,
            department_id=doctor.department_id,
            default_room_id=doctor.default_room_id,
            doctor_code=doctor.doctor_code,
            full_name=doctor.full_name,
            specialization=doctor.specialization,
            token_prefix=doctor.token_prefix,
            availability_status=doctor.availability_status,
        )


def is_doctor_callable(availability_status: str) -> bool:
    return availability_status in {
        DoctorAvailability.AVAILABLE.value,
        DoctorAvailability.BUSY.value,
    }
