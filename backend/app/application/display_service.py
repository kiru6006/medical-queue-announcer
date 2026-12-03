import secrets
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import AuthenticatedPrincipal
from app.core.errors import AppError
from app.core.security import generate_token, hash_token
from app.domain.enums import DisplayStatus, PlaybackStatus, PrivacyMode, QueueStatus
from app.domain.privacy_masker import build_masked_patient_view
from app.models.announcement import AnnouncementEvent, AnnouncementPlayback
from app.models.clinical import Doctor, Patient
from app.models.display import DisplayAssignment, DisplayDevice
from app.models.organization import AudioZone, ConsultationRoom
from app.models.queue import QueueEntry
from app.models.system import OutboxEvent
from app.repositories.auth_repo import AuthRepository
from app.schemas.display import (
    AnnouncementAckRequest,
    AnnouncementAckResponse,
    DisplayCreateRequest,
    DisplayResponse,
    DisplaySnapshotResponse,
    HeartbeatRequest,
    HeartbeatResponse,
    MaskedQueueItem,
    PairDeviceResponse,
    PairingCodeResponse,
)

PAIRING_TTL_MINUTES = 10


class DisplayService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuthRepository(session)

    async def _get_assigned_room_ids(self, display_id: uuid.UUID) -> list[uuid.UUID]:
        stmt = select(DisplayAssignment.room_id).where(
            DisplayAssignment.display_device_id == display_id
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def create_display(
        self,
        *,
        principal: AuthenticatedPrincipal,
        payload: DisplayCreateRequest,
    ) -> DisplayResponse:
        device = DisplayDevice(
            hospital_id=principal.hospital_id,
            department_id=payload.department_id,
            waiting_area_id=payload.waiting_area_id,
            audio_zone_id=payload.audio_zone_id,
            display_code=payload.display_code.strip(),
            name=payload.name.strip(),
            layout_mode=payload.layout_mode,
            privacy_mode=payload.privacy_mode.value,
            is_primary_audio=payload.is_primary_audio,
            status=DisplayStatus.OFFLINE.value,
        )
        self._session.add(device)
        await self._session.flush()

        for rid in payload.room_ids:
            self._session.add(DisplayAssignment(display_device_id=device.id, room_id=rid))

        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="display.created",
            entity_type="display_device",
            entity_id=str(device.id),
        )
        await self._session.commit()
        return DisplayResponse(
            id=device.id,
            hospital_id=device.hospital_id,
            display_code=device.display_code,
            name=device.name,
            layout_mode=device.layout_mode,
            privacy_mode=device.privacy_mode,
            is_primary_audio=device.is_primary_audio,
            audio_enabled=device.audio_enabled,
            status=device.status,
            room_ids=payload.room_ids,
            last_heartbeat_at=device.last_heartbeat_at,
            last_error=device.last_error,
        )

    async def list_displays(self, hospital_id: uuid.UUID) -> list[DisplayResponse]:
        stmt = (
            select(DisplayDevice)
            .where(DisplayDevice.hospital_id == hospital_id)
            .order_by(DisplayDevice.display_code)
        )
        devices = list((await self._session.execute(stmt)).scalars().all())
        out: list[DisplayResponse] = []
        for d in devices:
            rids = await self._get_assigned_room_ids(d.id)
            out.append(
                DisplayResponse(
                    id=d.id,
                    hospital_id=d.hospital_id,
                    display_code=d.display_code,
                    name=d.name,
                    layout_mode=d.layout_mode,
                    privacy_mode=d.privacy_mode,
                    is_primary_audio=d.is_primary_audio,
                    audio_enabled=d.audio_enabled,
                    status=d.status,
                    room_ids=rids,
                    last_heartbeat_at=d.last_heartbeat_at,
                    last_error=d.last_error,
                )
            )
        return out

    async def issue_pairing_code(
        self,
        *,
        principal: AuthenticatedPrincipal,
        display_id: uuid.UUID,
    ) -> PairingCodeResponse:
        stmt = select(DisplayDevice).where(
            DisplayDevice.id == display_id,
            DisplayDevice.hospital_id == principal.hospital_id,
        )
        device = (await self._session.execute(stmt)).scalar_one_or_none()
        if device is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DISPLAY_NOT_FOUND",
                message="Display device not found",
            )
        raw_code = f"PAIR-{secrets.token_hex(4).upper()}"
        expires_at = datetime.now(UTC) + timedelta(minutes=PAIRING_TTL_MINUTES)
        device.pairing_code_hash = hash_token(raw_code)
        device.pairing_expires_at = expires_at
        device.revoked_at = None

        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="display.pairing_code.issued",
            entity_type="display_device",
            entity_id=str(device.id),
        )
        await self._session.commit()
        return PairingCodeResponse(
            display_id=device.id,
            pairing_code=raw_code,
            expires_at=expires_at,
        )

    async def pair_device(self, pairing_code: str) -> PairDeviceResponse:
        now = datetime.now(UTC)
        code_hash = hash_token(pairing_code.strip())
        stmt = select(DisplayDevice).where(
            DisplayDevice.pairing_code_hash == code_hash,
            DisplayDevice.revoked_at.is_(None),
        )
        device = (await self._session.execute(stmt)).scalar_one_or_none()
        if device is None or device.pairing_expires_at is None:
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_PAIRING_CODE",
                message="Invalid or expired pairing code",
            )
        exp = (
            device.pairing_expires_at
            if device.pairing_expires_at.tzinfo is not None
            else device.pairing_expires_at.replace(tzinfo=UTC)
        )
        if exp < now:
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="PAIRING_CODE_EXPIRED",
                message="Pairing code has expired",
            )

        raw_credential = generate_token(32)
        device.credential_hash = hash_token(raw_credential)
        device.pairing_code_hash = None
        device.pairing_expires_at = None
        device.status = DisplayStatus.ONLINE.value
        device.last_heartbeat_at = now

        await self._audit.add_audit_event(
            hospital_id=device.hospital_id,
            actor_user_id=None,
            actor_role="DISPLAY_DEVICE",
            action="display.paired",
            entity_type="display_device",
            entity_id=str(device.id),
        )
        await self._session.commit()
        return PairDeviceResponse(
            display_id=device.id,
            hospital_id=device.hospital_id,
            display_name=device.name,
            device_token=raw_credential,
            layout_mode=device.layout_mode,
            is_primary_audio=device.is_primary_audio,
        )

    async def revoke_display(
        self,
        *,
        principal: AuthenticatedPrincipal,
        display_id: uuid.UUID,
    ) -> None:
        stmt = select(DisplayDevice).where(
            DisplayDevice.id == display_id,
            DisplayDevice.hospital_id == principal.hospital_id,
        )
        device = (await self._session.execute(stmt)).scalar_one_or_none()
        if device is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="DISPLAY_NOT_FOUND",
                message="Display device not found",
            )
        device.revoked_at = datetime.now(UTC)
        device.credential_hash = None
        device.pairing_code_hash = None
        device.status = DisplayStatus.REVOKED.value
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="display.revoked",
            entity_type="display_device",
            entity_id=str(device.id),
        )
        await self._session.commit()

    async def authenticate_device(self, raw_device_token: str) -> DisplayDevice:
        token_hash = hash_token(raw_device_token)
        stmt = select(DisplayDevice).where(
            DisplayDevice.credential_hash == token_hash,
            DisplayDevice.revoked_at.is_(None),
        )
        device = (await self._session.execute(stmt)).scalar_one_or_none()
        if device is None:
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_DEVICE_CREDENTIAL",
                message="Invalid or revoked display device credential",
            )
        return device

    async def get_snapshot(self, device: DisplayDevice) -> DisplaySnapshotResponse:
        hospital = await self._audit.get_hospital(device.hospital_id)
        if hospital is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="HOSPITAL_NOT_FOUND",
                message="Hospital not found",
            )
        today = datetime.now(ZoneInfo(hospital.timezone)).date()
        assigned_rooms = await self._get_assigned_room_ids(device.id)

        fencing_epoch = 1
        if device.audio_zone_id:
            az = (
                await self._session.execute(
                    select(AudioZone).where(AudioZone.id == device.audio_zone_id)
                )
            ).scalar_one_or_none()
            if az is not None:
                fencing_epoch = az.fencing_epoch

        latest_seq = int(
            (
                await self._session.execute(
                    select(func.coalesce(func.max(OutboxEvent.sequence_number), 0)).where(
                        OutboxEvent.hospital_id == device.hospital_id
                    )
                )
            ).scalar_one()
        )

        q_stmt = select(QueueEntry).where(
            QueueEntry.hospital_id == device.hospital_id,
            QueueEntry.service_date == today,
            QueueEntry.status.in_(
                [
                    QueueStatus.CALLED.value,
                    QueueStatus.IN_CONSULTATION.value,
                    QueueStatus.WAITING.value,
                ]
            ),
        )
        if assigned_rooms:
            q_stmt = q_stmt.where(
                (QueueEntry.room_id.in_(assigned_rooms)) | (QueueEntry.room_id.is_(None))
            )
        q_stmt = q_stmt.order_by(
            QueueEntry.priority_level.desc(),
            QueueEntry.checked_in_at.asc(),
            QueueEntry.token_sequence.asc(),
        )
        entries = list((await self._session.execute(q_stmt)).scalars().all())

        clinic_mode = PrivacyMode(hospital.default_privacy_mode)
        display_mode = PrivacyMode(device.privacy_mode)

        now_calling: list[MaskedQueueItem] = []
        upcoming: list[MaskedQueueItem] = []

        for entry in entries:
            patient = (
                await self._session.execute(
                    select(Patient).where(Patient.id == entry.patient_id)
                )
            ).scalar_one_or_none()
            doctor = (
                await self._session.execute(select(Doctor).where(Doctor.id == entry.doctor_id))
            ).scalar_one_or_none()
            room = (
                (
                    await self._session.execute(
                        select(ConsultationRoom).where(ConsultationRoom.id == entry.room_id)
                    )
                ).scalar_one_or_none()
                if entry.room_id
                else None
            )
            if patient is None or doctor is None:
                continue

            masked = build_masked_patient_view(
                token_number=entry.token_number,
                full_name=patient.full_name,
                preferred_display_name=patient.preferred_display_name,
                patient_code=patient.patient_code,
                clinic_mode=clinic_mode,
                display_mode=display_mode,
                patient_mode=PrivacyMode(patient.privacy_preference),
                patient_name_opt_in=patient.name_announcement_opt_in,
                hospital_allow_patient_id=hospital.allow_patient_id_on_display,
                patient_id_consent=patient.patient_id_display_consent,
            )
            item = MaskedQueueItem(
                queue_entry_id=entry.id,
                token_number=masked.token_number,
                display_name=masked.display_name,
                patient_code=masked.patient_code,
                room_number=room.room_number if room else None,
                doctor_name=doctor.full_name,
                status=entry.status,
                recall_count=entry.recall_count,
                called_at=entry.called_at,
            )
            if entry.status in {QueueStatus.CALLED.value, QueueStatus.IN_CONSULTATION.value}:
                now_calling.append(item)
            else:
                upcoming.append(item)

        return DisplaySnapshotResponse(
            display_id=device.id,
            hospital_name=hospital.name,
            display_name=device.name,
            layout_mode=device.layout_mode,
            privacy_mode=device.privacy_mode,
            is_primary_audio=device.is_primary_audio,
            fencing_epoch=fencing_epoch,
            latest_sequence=latest_seq,
            server_time=datetime.now(UTC),
            now_calling=now_calling,
            upcoming=upcoming[:12],
        )

    async def record_heartbeat(
        self, device: DisplayDevice, payload: HeartbeatRequest
    ) -> HeartbeatResponse:
        now = datetime.now(UTC)
        device.last_heartbeat_at = now
        device.audio_enabled = payload.audio_enabled
        device.last_error = payload.last_error
        device.browser_info = payload.browser_info
        device.status = (
            DisplayStatus.DEGRADED.value if payload.last_error else DisplayStatus.ONLINE.value
        )
        await self._session.commit()
        return HeartbeatResponse(
            display_id=device.id,
            status=device.status,
            server_time=now,
        )

    async def record_announcement_ack(
        self,
        *,
        device: DisplayDevice,
        announcement_event_id: uuid.UUID,
        payload: AnnouncementAckRequest,
    ) -> AnnouncementAckResponse:
        ann = (
            await self._session.execute(
                select(AnnouncementEvent).where(
                    AnnouncementEvent.id == announcement_event_id,
                    AnnouncementEvent.hospital_id == device.hospital_id,
                )
            )
        ).scalar_one_or_none()
        if ann is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="ANNOUNCEMENT_NOT_FOUND",
                message="Announcement event not found",
            )

        existing = (
            await self._session.execute(
                select(AnnouncementPlayback).where(
                    AnnouncementPlayback.announcement_event_id == announcement_event_id,
                    AnnouncementPlayback.display_device_id == device.id,
                )
            )
        ).scalar_one_or_none()

        now = datetime.now(UTC)
        if existing is None:
            existing = AnnouncementPlayback(
                announcement_event_id=announcement_event_id,
                display_device_id=device.id,
                status=payload.status.value,
                started_at=now if payload.status == PlaybackStatus.STARTED else None,
                completed_at=(
                    now
                    if payload.status
                    in {
                        PlaybackStatus.COMPLETED,
                        PlaybackStatus.FAILED,
                        PlaybackStatus.DELIVERY_UNKNOWN,
                    }
                    else None
                ),
                error_message=payload.error_message,
            )
            self._session.add(existing)
        else:
            existing.status = payload.status.value
            if payload.status == PlaybackStatus.STARTED:
                existing.started_at = now
            if payload.status in {
                PlaybackStatus.COMPLETED,
                PlaybackStatus.FAILED,
                PlaybackStatus.DELIVERY_UNKNOWN,
            }:
                existing.completed_at = now
            existing.error_message = payload.error_message

        await self._session.commit()
        return AnnouncementAckResponse(
            announcement_event_id=announcement_event_id,
            display_device_id=device.id,
            status=existing.status,
        )
