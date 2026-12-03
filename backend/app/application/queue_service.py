import uuid
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import AuthenticatedPrincipal
from app.core.errors import AppError
from app.core.idempotency import IdempotencyManager
from app.domain.enums import AnnouncementMode, QueueStatus
from app.domain.queue_state_machine import can_transition
from app.models.clinical import Appointment, Patient
from app.models.queue import QueueEntry
from app.repositories.auth_repo import AuthRepository
from app.repositories.queue_repo import QueueRepository
from app.schemas.queue import (
    AppointmentCreateRequest,
    AppointmentResponse,
    CompleteActionRequest,
    CompleteResponse,
    QueueActionRequest,
    QueueEntryResponse,
    RecallResponse,
)


def _clinic_today(tz_name: str) -> date:
    return datetime.now(ZoneInfo(tz_name)).date()


def _to_queue_entry_response(entry: QueueEntry, patient: Patient) -> QueueEntryResponse:
    return QueueEntryResponse(
        id=entry.id,
        hospital_id=entry.hospital_id,
        appointment_id=entry.appointment_id,
        patient_id=entry.patient_id,
        patient_code=patient.patient_code,
        patient_name=patient.full_name,
        doctor_id=entry.doctor_id,
        room_id=entry.room_id,
        service_date=entry.service_date,
        token_number=entry.token_number,
        token_sequence=entry.token_sequence,
        status=entry.status,
        priority_level=entry.priority_level,
        priority_reason=entry.priority_reason,
        checked_in_at=entry.checked_in_at,
        called_at=entry.called_at,
        consultation_started_at=entry.consultation_started_at,
        consultation_completed_at=entry.consultation_completed_at,
        recall_count=entry.recall_count,
        version=entry.version,
    )


class QueueService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = QueueRepository(session)
        self._audit = AuthRepository(session)
        self._idem = IdempotencyManager(session)

    async def _primary_role(self, principal: AuthenticatedPrincipal) -> str | None:
        return next(iter(sorted(r.value for r in principal.roles)), None)

    async def _reject_illegal_transition(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry: QueueEntry,
        target: QueueStatus,
    ) -> None:
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=await self._primary_role(principal),
            action="queue.transition.illegal",
            entity_type="queue_entry",
            entity_id=str(entry.id),
            outcome="DENIED",
            metadata={"from_status": entry.status, "to_status": target.value},
        )
        await self._session.commit()
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="ILLEGAL_STATE_TRANSITION",
            message=f"Illegal transition from {entry.status} to {target.value}",
        )

    async def create_appointment(
        self,
        *,
        principal: AuthenticatedPrincipal,
        payload: AppointmentCreateRequest,
        idempotency_key: str | None = None,
    ) -> AppointmentResponse:
        endpoint = "POST /api/v1/appointments"
        req_dict = payload.model_dump(mode="json")
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return AppointmentResponse.model_validate(cached[1])

        hospital = await self._audit.get_hospital(principal.hospital_id)
        if hospital is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOSPITAL_NOT_FOUND",
                message="Hospital not found",
            )
        patient = await self._repo.get_patient(principal.hospital_id, payload.patient_id)
        if patient is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="PATIENT_NOT_FOUND",
                message="Patient not found",
            )
        doctor = await self._repo.get_doctor(principal.hospital_id, payload.doctor_id)
        if doctor is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DOCTOR_NOT_FOUND",
                message="Doctor not found",
            )

        svc_date = payload.service_date or _clinic_today(hospital.timezone)
        room_id = payload.room_id or doctor.default_room_id
        appt_code = f"APT{svc_date.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        appt = Appointment(
            hospital_id=principal.hospital_id,
            patient_id=patient.id,
            doctor_id=doctor.id,
            department_id=doctor.department_id,
            room_id=room_id,
            appointment_code=appt_code,
            appointment_type=payload.appointment_type.value,
            service_date=svc_date,
            scheduled_time=payload.scheduled_time,
            status=QueueStatus.SCHEDULED.value,
        )
        self._session.add(appt)
        await self._session.flush()

        queue_entry_id: uuid.UUID | None = None
        token_number: str | None = None
        if payload.check_in_immediately:
            q_entry = await self._perform_checkin(
                principal=principal,
                appt=appt,
                token_prefix=doctor.token_prefix,
                queue_scope=f"doctor:{doctor.id}",
            )
            queue_entry_id = q_entry.id
            token_number = q_entry.token_number

        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="appointment.created",
            scope_type="doctor",
            scope_id=str(doctor.id),
            payload={"appointment_id": str(appt.id), "token_number": token_number},
        )
        resp = AppointmentResponse(
            id=appt.id,
            hospital_id=appt.hospital_id,
            patient_id=appt.patient_id,
            doctor_id=appt.doctor_id,
            department_id=appt.department_id,
            room_id=appt.room_id,
            appointment_code=appt.appointment_code,
            appointment_type=appt.appointment_type,
            service_date=appt.service_date,
            scheduled_time=appt.scheduled_time,
            status=appt.status,
            checked_in_at=appt.checked_in_at,
            queue_entry_id=queue_entry_id,
            token_number=token_number,
        )
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=201,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def _perform_checkin(
        self,
        *,
        principal: AuthenticatedPrincipal,
        appt: Appointment,
        token_prefix: str,
        queue_scope: str,
    ) -> QueueEntry:
        now = datetime.now(UTC)
        token_number, token_seq = await self._repo.next_token_sequence(
            hospital_id=appt.hospital_id,
            queue_scope=queue_scope,
            token_prefix=token_prefix,
            service_date=appt.service_date,
        )
        appt.checked_in_at = now
        appt.status = QueueStatus.WAITING.value

        entry = QueueEntry(
            hospital_id=appt.hospital_id,
            appointment_id=appt.id,
            patient_id=appt.patient_id,
            doctor_id=appt.doctor_id,
            room_id=None,
            service_date=appt.service_date,
            token_number=token_number,
            token_sequence=token_seq,
            status=QueueStatus.WAITING.value,
            checked_in_at=now,
        )
        self._session.add(entry)
        await self._session.flush()

        await self._repo.record_status_history(
            hospital_id=appt.hospital_id,
            queue_entry_id=entry.id,
            from_status=QueueStatus.SCHEDULED.value,
            to_status=QueueStatus.WAITING.value,
            actor_user_id=principal.user_id,
            reason="Patient checked in",
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=appt.hospital_id,
            event_type="patient.checked_in",
            scope_type="doctor",
            scope_id=str(appt.doctor_id),
            payload={"queue_entry_id": str(entry.id), "token_number": token_number},
        )
        return entry

    async def check_in_appointment(
        self,
        *,
        principal: AuthenticatedPrincipal,
        appointment_id: uuid.UUID,
        idempotency_key: str | None = None,
    ) -> QueueEntryResponse:
        endpoint = f"POST /api/v1/appointments/{appointment_id}/check-in"
        req_dict = {"appointment_id": str(appointment_id)}
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return QueueEntryResponse.model_validate(cached[1])

        appt = await self._repo.get_appointment(principal.hospital_id, appointment_id)
        if appt is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="APPOINTMENT_NOT_FOUND",
                message="Appointment not found",
            )
        existing_entry = await self._repo.get_queue_entry_by_appointment(
            principal.hospital_id, appointment_id
        )
        if existing_entry is not None:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ALREADY_CHECKED_IN",
                message="Appointment is already checked in",
            )

        doctor = await self._repo.get_doctor(principal.hospital_id, appt.doctor_id)
        patient = await self._repo.get_patient(principal.hospital_id, appt.patient_id)
        if doctor is None or patient is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="RELATION_NOT_FOUND",
                message="Doctor or patient not found",
            )

        entry = await self._perform_checkin(
            principal=principal,
            appt=appt,
            token_prefix=doctor.token_prefix,
            queue_scope=f"doctor:{doctor.id}",
        )
        resp = _to_queue_entry_response(entry, patient)
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def get_doctor_queue(
        self,
        *,
        principal: AuthenticatedPrincipal,
        doctor_id: uuid.UUID,
        service_date: date | None = None,
    ) -> list[QueueEntryResponse]:
        hospital = await self._audit.get_hospital(principal.hospital_id)
        if hospital is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOSPITAL_NOT_FOUND",
                message="Hospital not found",
            )
        svc_date = service_date or _clinic_today(hospital.timezone)
        entries = await self._repo.list_doctor_queue(
            hospital_id=principal.hospital_id,
            doctor_id=doctor_id,
            service_date=svc_date,
        )
        results: list[QueueEntryResponse] = []
        for entry in entries:
            patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
            if patient is not None:
                results.append(_to_queue_entry_response(entry, patient))
        return results

    async def _call_entry_internal(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry: QueueEntry,
        room_id: uuid.UUID | None,
    ) -> QueueEntryResponse:
        current = QueueStatus(entry.status)
        if not can_transition(current, QueueStatus.CALLED):
            await self._reject_illegal_transition(
                principal=principal, entry=entry, target=QueueStatus.CALLED
            )

        doctor = await self._repo.get_doctor(principal.hospital_id, entry.doctor_id)
        target_room_id = room_id or (doctor.default_room_id if doctor else None)
        if target_room_id is None:
            raise AppError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="ROOM_REQUIRED",
                message="Consultation room is required to call a patient",
            )

        occupied = await self._repo.find_active_entry_in_room(
            principal.hospital_id, target_room_id
        )
        if occupied is not None and occupied.id != entry.id:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ROOM_OCCUPIED",
                message="Another patient is already called or in consultation in this room",
            )

        room = await self._repo.get_room(principal.hospital_id, target_room_id)
        room_label = room.room_number if room else str(target_room_id)

        entry.status = QueueStatus.CALLED.value
        entry.room_id = target_room_id
        entry.called_at = datetime.now(UTC)
        entry.version += 1

        try:
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="ROOM_OCCUPIED",
                message="Room already has an active patient",
            ) from exc

        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.CALLED.value,
            actor_user_id=principal.user_id,
        )
        announcement_text = (
            f"Attention please. Token {entry.token_number}, "
            f"please proceed to {room_label}. Thank you."
        )
        ann = await self._repo.create_announcement_event(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            audio_zone_id=room.audio_zone_id if room else None,
            language_code="en-IN",
            announcement_mode=AnnouncementMode.TOKEN_ONLY.value,
            rendered_text=announcement_text,
            is_recall=False,
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="patient.called",
            scope_type="room",
            scope_id=str(target_room_id),
            payload={
                "queue_entry_id": str(entry.id),
                "token_number": entry.token_number,
                "room_number": room_label,
                "announcement_event_id": str(ann.id),
                "rendered_text": announcement_text,
            },
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        return _to_queue_entry_response(entry, patient)

    async def call_next(
        self,
        *,
        principal: AuthenticatedPrincipal,
        doctor_id: uuid.UUID,
        payload: QueueActionRequest,
        idempotency_key: str | None = None,
    ) -> QueueEntryResponse:
        endpoint = f"POST /api/v1/queues/{doctor_id}/call-next"
        req_dict = payload.model_dump(mode="json")
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return QueueEntryResponse.model_validate(cached[1])

        hospital = await self._audit.get_hospital(principal.hospital_id)
        if hospital is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOSPITAL_NOT_FOUND",
                message="Hospital not found",
            )
        doctor = await self._repo.get_doctor(principal.hospital_id, doctor_id)
        if doctor is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DOCTOR_NOT_FOUND",
                message="Doctor not found",
            )
        if doctor.availability_status in {"ON_BREAK", "UNAVAILABLE", "CONSULTATION_CLOSED"}:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="DOCTOR_UNAVAILABLE",
                message=f"Doctor is currently {doctor.availability_status}",
            )

        svc_date = _clinic_today(hospital.timezone)
        entry = await self._repo.pick_next_waiting_entry(
            hospital_id=principal.hospital_id,
            doctor_id=doctor_id,
            service_date=svc_date,
        )
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_EMPTY",
                message="No waiting patients in queue",
            )

        resp = await self._call_entry_internal(
            principal=principal, entry=entry, room_id=payload.room_id
        )
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def call_selected(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: QueueActionRequest,
        idempotency_key: str | None = None,
    ) -> QueueEntryResponse:
        endpoint = f"POST /api/v1/queue-entries/{entry_id}/call"
        req_dict = payload.model_dump(mode="json")
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return QueueEntryResponse.model_validate(cached[1])

        entry = await self._repo.get_queue_entry(
            principal.hospital_id, entry_id, for_update=True
        )
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        if payload.expected_version is not None and entry.version != payload.expected_version:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="VERSION_CONFLICT",
                message="Queue entry was modified concurrently",
            )

        resp = await self._call_entry_internal(
            principal=principal, entry=entry, room_id=payload.room_id
        )
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def recall_entry(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        idempotency_key: str | None = None,
    ) -> RecallResponse:
        """Recall creates a new announcement without mutating queue status."""
        endpoint = f"POST /api/v1/queue-entries/{entry_id}/recall"
        req_dict = {"entry_id": str(entry_id)}
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return RecallResponse.model_validate(cached[1])

        entry = await self._repo.get_queue_entry(
            principal.hospital_id, entry_id, for_update=True
        )
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        if entry.status != QueueStatus.CALLED.value:
            await self._reject_illegal_transition(
                principal=principal, entry=entry, target=QueueStatus.RECALL_PENDING
            )

        room = (
            await self._repo.get_room(principal.hospital_id, entry.room_id)
            if entry.room_id
            else None
        )
        room_label = room.room_number if room else "Consultation Room"
        entry.recall_count += 1
        entry.version += 1

        announcement_text = (
            f"Recall announcement. Token {entry.token_number}, "
            f"please proceed to {room_label}. Thank you."
        )
        ann = await self._repo.create_announcement_event(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            audio_zone_id=room.audio_zone_id if room else None,
            language_code="en-IN",
            announcement_mode=AnnouncementMode.TOKEN_ONLY.value,
            rendered_text=announcement_text,
            is_recall=True,
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="patient.recalled",
            scope_type="room",
            scope_id=str(entry.room_id or entry.doctor_id),
            payload={
                "queue_entry_id": str(entry.id),
                "token_number": entry.token_number,
                "announcement_event_id": str(ann.id),
                "rendered_text": announcement_text,
            },
        )
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=await self._primary_role(principal),
            action="queue.patient.recalled",
            entity_type="queue_entry",
            entity_id=str(entry.id),
            metadata={"announcement_event_id": str(ann.id), "recall_count": entry.recall_count},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        resp = RecallResponse(
            queue_entry=_to_queue_entry_response(entry, patient),
            announcement_event_id=ann.id,
            rendered_text=announcement_text,
        )
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def undo_call(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: QueueActionRequest,
        idempotency_key: str | None = None,
    ) -> QueueEntryResponse:
        endpoint = f"POST /api/v1/queue-entries/{entry_id}/undo"
        req_dict = payload.model_dump(mode="json")
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return QueueEntryResponse.model_validate(cached[1])

        entry = await self._repo.get_queue_entry(
            principal.hospital_id, entry_id, for_update=True
        )
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        if entry.status != QueueStatus.CALLED.value:
            await self._reject_illegal_transition(
                principal=principal, entry=entry, target=QueueStatus.WAITING
            )

        entry.status = QueueStatus.WAITING.value
        entry.room_id = None
        entry.called_at = None
        entry.version += 1

        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=QueueStatus.CALLED.value,
            to_status=QueueStatus.WAITING.value,
            actor_user_id=principal.user_id,
            reason=payload.reason or "Undo call",
        )
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=await self._primary_role(principal),
            action="queue.call.undone",
            entity_type="queue_entry",
            entity_id=str(entry.id),
            metadata={"reason": payload.reason or "Undo call"},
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
        resp = _to_queue_entry_response(entry, patient)
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def start_consultation(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        idempotency_key: str | None = None,
    ) -> QueueEntryResponse:
        endpoint = f"POST /api/v1/queue-entries/{entry_id}/start"
        req_dict = {"entry_id": str(entry_id)}
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return QueueEntryResponse.model_validate(cached[1])

        entry = await self._repo.get_queue_entry(
            principal.hospital_id, entry_id, for_update=True
        )
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        current = QueueStatus(entry.status)
        if not can_transition(current, QueueStatus.IN_CONSULTATION):
            await self._reject_illegal_transition(
                principal=principal, entry=entry, target=QueueStatus.IN_CONSULTATION
            )

        entry.status = QueueStatus.IN_CONSULTATION.value
        entry.consultation_started_at = datetime.now(UTC)
        entry.version += 1

        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.IN_CONSULTATION.value,
            actor_user_id=principal.user_id,
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="consultation.started",
            scope_type="doctor",
            scope_id=str(entry.doctor_id),
            payload={"queue_entry_id": str(entry.id), "token_number": entry.token_number},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        resp = _to_queue_entry_response(entry, patient)
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp

    async def complete_consultation(
        self,
        *,
        principal: AuthenticatedPrincipal,
        entry_id: uuid.UUID,
        payload: CompleteActionRequest,
        idempotency_key: str | None = None,
    ) -> CompleteResponse:
        endpoint = f"POST /api/v1/queue-entries/{entry_id}/complete"
        req_dict = payload.model_dump(mode="json")
        cached = await self._idem.lookup(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
        )
        if cached is not None:
            return CompleteResponse.model_validate(cached[1])

        entry = await self._repo.get_queue_entry(
            principal.hospital_id, entry_id, for_update=True
        )
        if entry is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="QUEUE_ENTRY_NOT_FOUND",
                message="Queue entry not found",
            )
        current = QueueStatus(entry.status)
        if not can_transition(current, QueueStatus.COMPLETED):
            await self._reject_illegal_transition(
                principal=principal, entry=entry, target=QueueStatus.COMPLETED
            )

        prev_room_id = entry.room_id
        entry.status = QueueStatus.COMPLETED.value
        entry.consultation_completed_at = datetime.now(UTC)
        entry.version += 1
        await self._session.flush()

        await self._repo.record_status_history(
            hospital_id=principal.hospital_id,
            queue_entry_id=entry.id,
            from_status=current.value,
            to_status=QueueStatus.COMPLETED.value,
            actor_user_id=principal.user_id,
        )
        await self._repo.enqueue_outbox_event(
            hospital_id=principal.hospital_id,
            event_type="consultation.completed",
            scope_type="doctor",
            scope_id=str(entry.doctor_id),
            payload={"queue_entry_id": str(entry.id), "token_number": entry.token_number},
        )
        patient = await self._repo.get_patient(principal.hospital_id, entry.patient_id)
        assert patient is not None
        completed_resp = _to_queue_entry_response(entry, patient)

        next_called: QueueEntryResponse | None = None
        if payload.call_next:
            next_entry = await self._repo.pick_next_waiting_entry(
                hospital_id=principal.hospital_id,
                doctor_id=entry.doctor_id,
                service_date=entry.service_date,
            )
            if next_entry is not None:
                next_called = await self._call_entry_internal(
                    principal=principal,
                    entry=next_entry,
                    room_id=payload.room_id or prev_room_id,
                )

        resp = CompleteResponse(
            completed_entry=completed_resp,
            next_called_entry=next_called,
        )
        await self._idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
        )
        await self._session.commit()
        return resp
