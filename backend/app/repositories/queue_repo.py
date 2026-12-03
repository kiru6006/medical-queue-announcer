import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import QueueStatus
from app.models.announcement import AnnouncementEvent
from app.models.clinical import Appointment, Doctor, Patient
from app.models.organization import ConsultationRoom, Department
from app.models.queue import QueueCounter, QueueEntry, QueueStatusHistory
from app.models.system import OutboxEvent


class QueueRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_patients(
        self,
        *,
        hospital_id: uuid.UUID,
        query: str | None = None,
        limit: int = 100,
    ) -> list[Patient]:
        stmt = select(Patient).where(Patient.hospital_id == hospital_id)
        if query:
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    Patient.patient_code.ilike(pattern),
                    Patient.full_name.ilike(pattern),
                    Patient.mobile_number.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Patient.created_at.desc()).limit(limit)
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_patient(
        self, hospital_id: uuid.UUID, patient_id: uuid.UUID
    ) -> Patient | None:
        stmt = select(Patient).where(
            Patient.hospital_id == hospital_id, Patient.id == patient_id
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def find_patient_by_code(
        self, hospital_id: uuid.UUID, patient_code: str
    ) -> Patient | None:
        stmt = select(Patient).where(
            Patient.hospital_id == hospital_id, Patient.patient_code == patient_code
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def find_duplicate_patients(
        self,
        *,
        hospital_id: uuid.UUID,
        full_name: str,
        mobile_number: str | None,
    ) -> list[Patient]:
        conditions = [func.lower(Patient.full_name) == full_name.strip().lower()]
        if mobile_number:
            conditions.append(Patient.mobile_number == mobile_number.strip())
        stmt = select(Patient).where(Patient.hospital_id == hospital_id, or_(*conditions))
        return list((await self._session.execute(stmt)).scalars().all())

    async def count_patients(self, hospital_id: uuid.UUID) -> int:
        stmt = select(func.count()).select_from(Patient).where(Patient.hospital_id == hospital_id)
        return int((await self._session.execute(stmt)).scalar_one())

    async def get_doctor(self, hospital_id: uuid.UUID, doctor_id: uuid.UUID) -> Doctor | None:
        stmt = select(Doctor).where(Doctor.hospital_id == hospital_id, Doctor.id == doctor_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_doctors(self, hospital_id: uuid.UUID) -> list[Doctor]:
        stmt = (
            select(Doctor)
            .where(Doctor.hospital_id == hospital_id, Doctor.is_active.is_(True))
            .order_by(Doctor.full_name)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_rooms(self, hospital_id: uuid.UUID) -> list[ConsultationRoom]:
        stmt = (
            select(ConsultationRoom)
            .where(
                ConsultationRoom.hospital_id == hospital_id,
                ConsultationRoom.is_active.is_(True),
            )
            .order_by(ConsultationRoom.room_number)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_room(
        self, hospital_id: uuid.UUID, room_id: uuid.UUID
    ) -> ConsultationRoom | None:
        stmt = select(ConsultationRoom).where(
            ConsultationRoom.hospital_id == hospital_id,
            ConsultationRoom.id == room_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_department(
        self, hospital_id: uuid.UUID, department_id: uuid.UUID
    ) -> Department | None:
        stmt = select(Department).where(
            Department.hospital_id == hospital_id,
            Department.id == department_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_appointment(
        self, hospital_id: uuid.UUID, appointment_id: uuid.UUID
    ) -> Appointment | None:
        stmt = select(Appointment).where(
            Appointment.hospital_id == hospital_id,
            Appointment.id == appointment_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_appointments(
        self,
        *,
        hospital_id: uuid.UUID,
        service_date: date | None = None,
        doctor_id: uuid.UUID | None = None,
    ) -> list[Appointment]:
        stmt = select(Appointment).where(Appointment.hospital_id == hospital_id)
        if service_date is not None:
            stmt = stmt.where(Appointment.service_date == service_date)
        if doctor_id is not None:
            stmt = stmt.where(Appointment.doctor_id == doctor_id)
        stmt = stmt.order_by(Appointment.service_date.desc(), Appointment.created_at.asc())
        return list((await self._session.execute(stmt)).scalars().all())

    async def next_token_sequence(
        self,
        *,
        hospital_id: uuid.UUID,
        queue_scope: str,
        token_prefix: str,
        service_date: date,
    ) -> tuple[str, int]:
        """Atomically increment daily token counter.

        Uses PostgreSQL INSERT ... ON CONFLICT DO UPDATE RETURNING for zero-race
        concurrency under high load, with a compatible fallback for SQLite unit tests.
        """
        dialect = self._session.bind.dialect.name if self._session.bind else "postgresql"
        if dialect == "postgresql":
            stmt = (
                pg_insert(QueueCounter)
                .values(
                    hospital_id=hospital_id,
                    queue_scope=queue_scope,
                    token_prefix=token_prefix,
                    service_date=service_date,
                    last_sequence=1,
                )
                .on_conflict_do_update(
                    constraint="uq_queue_counters_scope_date",
                    set_={"last_sequence": QueueCounter.last_sequence + 1},
                )
                .returning(QueueCounter.last_sequence)
            )
            seq = int((await self._session.execute(stmt)).scalar_one())
            return f"{token_prefix}-{seq:03d}", seq

        q = select(QueueCounter).where(
            QueueCounter.hospital_id == hospital_id,
            QueueCounter.queue_scope == queue_scope,
            QueueCounter.service_date == service_date,
        )
        counter = (await self._session.execute(q)).scalar_one_or_none()
        if counter is None:
            counter = QueueCounter(
                hospital_id=hospital_id,
                queue_scope=queue_scope,
                token_prefix=token_prefix,
                service_date=service_date,
                last_sequence=1,
            )
            self._session.add(counter)
            await self._session.flush()
            return f"{token_prefix}-001", 1
        counter.last_sequence += 1
        await self._session.flush()
        return f"{token_prefix}-{counter.last_sequence:03d}", counter.last_sequence

    async def get_queue_entry(
        self,
        hospital_id: uuid.UUID,
        entry_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> QueueEntry | None:
        stmt = select(QueueEntry).where(
            QueueEntry.hospital_id == hospital_id,
            QueueEntry.id == entry_id,
        )
        if for_update:
            stmt = stmt.with_for_update()
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_queue_entry_by_appointment(
        self, hospital_id: uuid.UUID, appointment_id: uuid.UUID
    ) -> QueueEntry | None:
        stmt = select(QueueEntry).where(
            QueueEntry.hospital_id == hospital_id,
            QueueEntry.appointment_id == appointment_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_doctor_queue(
        self,
        *,
        hospital_id: uuid.UUID,
        doctor_id: uuid.UUID,
        service_date: date,
    ) -> list[QueueEntry]:
        stmt = (
            select(QueueEntry)
            .where(
                QueueEntry.hospital_id == hospital_id,
                QueueEntry.doctor_id == doctor_id,
                QueueEntry.service_date == service_date,
            )
            .order_by(
                QueueEntry.priority_level.desc(),
                QueueEntry.checked_in_at.asc(),
                QueueEntry.token_sequence.asc(),
            )
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def pick_next_waiting_entry(
        self,
        *,
        hospital_id: uuid.UUID,
        doctor_id: uuid.UUID,
        service_date: date,
    ) -> QueueEntry | None:
        stmt = (
            select(QueueEntry)
            .where(
                QueueEntry.hospital_id == hospital_id,
                QueueEntry.doctor_id == doctor_id,
                QueueEntry.service_date == service_date,
                QueueEntry.status == QueueStatus.WAITING.value,
            )
            .order_by(
                QueueEntry.priority_level.desc(),
                QueueEntry.checked_in_at.asc(),
                QueueEntry.token_sequence.asc(),
            )
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def find_active_entry_in_room(
        self, hospital_id: uuid.UUID, room_id: uuid.UUID
    ) -> QueueEntry | None:
        stmt = (
            select(QueueEntry)
            .where(
                QueueEntry.hospital_id == hospital_id,
                QueueEntry.room_id == room_id,
                QueueEntry.status.in_(
                    [QueueStatus.CALLED.value, QueueStatus.IN_CONSULTATION.value]
                ),
            )
            .with_for_update()
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def record_status_history(
        self,
        *,
        hospital_id: uuid.UUID,
        queue_entry_id: uuid.UUID,
        from_status: str | None,
        to_status: str,
        actor_user_id: uuid.UUID | None,
        reason: str | None = None,
    ) -> QueueStatusHistory:
        hist = QueueStatusHistory(
            hospital_id=hospital_id,
            queue_entry_id=queue_entry_id,
            from_status=from_status,
            to_status=to_status,
            actor_user_id=actor_user_id,
            reason=reason,
        )
        self._session.add(hist)
        await self._session.flush()
        return hist

    async def enqueue_outbox_event(
        self,
        *,
        hospital_id: uuid.UUID,
        event_type: str,
        scope_type: str,
        scope_id: str,
        payload: dict[str, object],
    ) -> OutboxEvent:
        evt = OutboxEvent(
            hospital_id=hospital_id,
            event_type=event_type,
            scope_type=scope_type,
            scope_id=scope_id,
            payload=payload,
        )
        self._session.add(evt)
        await self._session.flush()
        return evt

    async def create_announcement_event(
        self,
        *,
        hospital_id: uuid.UUID,
        queue_entry_id: uuid.UUID,
        audio_zone_id: uuid.UUID | None,
        language_code: str,
        announcement_mode: str,
        rendered_text: str,
        is_recall: bool,
    ) -> AnnouncementEvent:
        evt = AnnouncementEvent(
            hospital_id=hospital_id,
            queue_entry_id=queue_entry_id,
            audio_zone_id=audio_zone_id,
            language_code=language_code,
            announcement_mode=announcement_mode,
            rendered_text=rendered_text,
            is_recall=is_recall,
        )
        self._session.add(evt)
        await self._session.flush()
        return evt
