"""Real SQL-backed operational reporting and live alert detection (zero fabricated stats)."""

import csv
import io
import statistics
import uuid
from collections import Counter
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import AuthenticatedPrincipal
from app.domain.csv_safety import sanitize_spreadsheet_cell
from app.domain.enums import (
    DisplayStatus,
    DoctorAvailability,
    PlaybackStatus,
    QueueStatus,
)
from app.models import (
    AnnouncementPlayback,
    Appointment,
    DisplayDevice,
    Doctor,
    Hospital,
    QueueEntry,
)
from app.repositories.auth_repo import AuthRepository
from app.schemas.ops import (
    AlertResolveResponse,
    DoctorReportItem,
    HourlyArrivalItem,
    OperationalAlertItem,
    OperationalReportResponse,
)

LONG_WAIT_THRESHOLD_SECONDS = 1800  # 30 minutes


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _percentile(sorted_vals: list[float], pct: float) -> float | None:
    if not sorted_vals:
        return None
    idx = int(round((pct / 100.0) * (len(sorted_vals) - 1)))
    return round(sorted_vals[max(0, min(idx, len(sorted_vals) - 1))], 2)


class ReportingService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuthRepository(session)

    async def build_summary(
        self,
        *,
        hospital_id: uuid.UUID,
        service_date: date | None = None,
    ) -> OperationalReportResponse:
        hospital = (
            await self._session.execute(select(Hospital).where(Hospital.id == hospital_id))
        ).scalar_one()
        tz = ZoneInfo(hospital.timezone)
        target_date = service_date or datetime.now(tz).date()

        appts = list(
            (
                await self._session.execute(
                    select(Appointment).where(
                        Appointment.hospital_id == hospital_id,
                        Appointment.service_date == target_date,
                    )
                )
            )
            .scalars()
            .all()
        )
        entries = list(
            (
                await self._session.execute(
                    select(QueueEntry).where(
                        QueueEntry.hospital_id == hospital_id,
                        QueueEntry.service_date == target_date,
                    )
                )
            )
            .scalars()
            .all()
        )
        doctors = list(
            (
                await self._session.execute(
                    select(Doctor).where(Doctor.hospital_id == hospital_id)
                )
            )
            .scalars()
            .all()
        )
        displays = list(
            (
                await self._session.execute(
                    select(DisplayDevice).where(
                        DisplayDevice.hospital_id == hospital_id,
                        DisplayDevice.revoked_at.is_(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        playbacks = list(
            (await self._session.execute(select(AnnouncementPlayback))).scalars().all()
        )

        now = datetime.now(UTC)
        wait_durations: list[float] = []
        current_waits: list[float] = []
        consult_durations: list[float] = []
        hourly_counter: Counter[int] = Counter()

        for e in entries:
            local_checkin = _as_utc(e.checked_in_at).astimezone(tz)
            hourly_counter[local_checkin.hour] += 1
            if e.called_at is not None:
                wait_durations.append(
                    max(0.0, (_as_utc(e.called_at) - _as_utc(e.checked_in_at)).total_seconds())
                )
            elif e.status == QueueStatus.WAITING.value:
                current_waits.append(
                    max(0.0, (now - _as_utc(e.checked_in_at)).total_seconds())
                )
            if e.consultation_started_at and e.consultation_completed_at:
                consult_durations.append(
                    max(
                        0.0,
                        (
                            _as_utc(e.consultation_completed_at)
                            - _as_utc(e.consultation_started_at)
                        ).total_seconds(),
                    )
                )

        sorted_waits = sorted(wait_durations)
        total_entries = len(entries)
        no_show_count = sum(1 for e in entries if e.status == QueueStatus.NO_SHOW.value)
        recalled_entries = sum(1 for e in entries if e.recall_count > 0)
        failed_playbacks = sum(
            1 for p in playbacks if p.status == PlaybackStatus.FAILED.value
        )

        doc_items: list[DoctorReportItem] = []
        for d in doctors:
            served = sum(
                1
                for e in entries
                if e.doctor_id == d.id and e.status == QueueStatus.COMPLETED.value
            )
            waiting = sum(
                1
                for e in entries
                if e.doctor_id == d.id and e.status == QueueStatus.WAITING.value
            )
            doc_items.append(
                DoctorReportItem(
                    doctor_id=d.id,
                    doctor_name=d.full_name,
                    served_count=served,
                    waiting_count=waiting,
                )
            )

        return OperationalReportResponse(
            service_date=target_date,
            total_appointments=len(appts),
            checked_in_count=total_entries,
            waiting_count=sum(1 for e in entries if e.status == QueueStatus.WAITING.value),
            called_count=sum(1 for e in entries if e.status == QueueStatus.CALLED.value),
            in_consultation_count=sum(
                1 for e in entries if e.status == QueueStatus.IN_CONSULTATION.value
            ),
            completed_count=sum(
                1 for e in entries if e.status == QueueStatus.COMPLETED.value
            ),
            no_show_count=no_show_count,
            avg_wait_seconds=(
                round(statistics.mean(sorted_waits), 2) if sorted_waits else None
            ),
            median_wait_seconds=(
                round(statistics.median(sorted_waits), 2) if sorted_waits else None
            ),
            p90_wait_seconds=_percentile(sorted_waits, 90.0),
            longest_current_wait_seconds=(
                round(max(current_waits), 2) if current_waits else None
            ),
            avg_consultation_seconds=(
                round(statistics.mean(consult_durations), 2) if consult_durations else None
            ),
            no_show_rate=round(no_show_count / total_entries, 4) if total_entries else 0.0,
            recall_rate=round(recalled_entries / total_entries, 4) if total_entries else 0.0,
            announcement_failure_rate=(
                round(failed_playbacks / len(playbacks), 4) if playbacks else 0.0
            ),
            offline_displays_count=sum(
                1 for d in displays if d.status != DisplayStatus.ONLINE.value
            ),
            patients_served_per_doctor=doc_items,
            hourly_arrivals=[
                HourlyArrivalItem(hour=h, count=c)
                for h, c in sorted(hourly_counter.items())
            ],
        )

    async def export_summary_csv(
        self, *, hospital_id: uuid.UUID, service_date: date | None = None
    ) -> str:
        summary = await self.build_summary(hospital_id=hospital_id, service_date=service_date)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["metric", "value"])
        for key, val in [
            ("service_date", summary.service_date.isoformat()),
            ("total_appointments", summary.total_appointments),
            ("checked_in_count", summary.checked_in_count),
            ("waiting_count", summary.waiting_count),
            ("completed_count", summary.completed_count),
            ("no_show_count", summary.no_show_count),
            ("avg_wait_seconds", summary.avg_wait_seconds),
            ("median_wait_seconds", summary.median_wait_seconds),
            ("p90_wait_seconds", summary.p90_wait_seconds),
            ("no_show_rate", summary.no_show_rate),
            ("recall_rate", summary.recall_rate),
            ("offline_displays_count", summary.offline_displays_count),
        ]:
            writer.writerow([sanitize_spreadsheet_cell(key), sanitize_spreadsheet_cell(val)])
        return buf.getvalue()

    async def list_operational_alerts(
        self, *, hospital_id: uuid.UUID
    ) -> list[OperationalAlertItem]:
        now = datetime.now(UTC)
        alerts: list[OperationalAlertItem] = []

        # 1. Offline displays
        displays = list(
            (
                await self._session.execute(
                    select(DisplayDevice).where(
                        DisplayDevice.hospital_id == hospital_id,
                        DisplayDevice.revoked_at.is_(None),
                        DisplayDevice.status != DisplayStatus.ONLINE.value,
                    )
                )
            )
            .scalars()
            .all()
        )
        for d in displays:
            alerts.append(
                OperationalAlertItem(
                    alert_key=f"display-offline:{d.id}",
                    severity="CRITICAL",
                    category="DISPLAY_OFFLINE",
                    message=f"Display {d.display_code} ({d.name}) is {d.status}",
                    owner_role="HOSPITAL_ADMIN",
                    status="OPEN",
                    detected_at=now,
                )
            )

        # 2. Doctor unavailable while patients waiting
        doctors = list(
            (
                await self._session.execute(
                    select(Doctor).where(
                        Doctor.hospital_id == hospital_id,
                        Doctor.availability_status.in_(
                            [
                                DoctorAvailability.ON_BREAK.value,
                                DoctorAvailability.UNAVAILABLE.value,
                                DoctorAvailability.CONSULTATION_CLOSED.value,
                            ]
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        for doc in doctors:
            waiting = list(
                (
                    await self._session.execute(
                        select(QueueEntry).where(
                            QueueEntry.hospital_id == hospital_id,
                            QueueEntry.doctor_id == doc.id,
                            QueueEntry.status == QueueStatus.WAITING.value,
                        )
                    )
                )
                .scalars()
                .all()
            )
            if waiting:
                alerts.append(
                    OperationalAlertItem(
                        alert_key=f"doctor-unavailable-queue:{doc.id}",
                        severity="WARNING",
                        category="DOCTOR_UNAVAILABLE_WITH_WAITING",
                        message=(
                            f"{doc.full_name} is {doc.availability_status} "
                            f"with {len(waiting)} patient(s) waiting"
                        ),
                        owner_role="NURSE",
                        status="OPEN",
                        detected_at=now,
                    )
                )

        # 3. Patients waiting beyond threshold
        waiting_entries = list(
            (
                await self._session.execute(
                    select(QueueEntry).where(
                        QueueEntry.hospital_id == hospital_id,
                        QueueEntry.status == QueueStatus.WAITING.value,
                    )
                )
            )
            .scalars()
            .all()
        )
        for e in waiting_entries:
            waited = (now - _as_utc(e.checked_in_at)).total_seconds()
            if waited >= LONG_WAIT_THRESHOLD_SECONDS:
                alerts.append(
                    OperationalAlertItem(
                        alert_key=f"long-wait:{e.id}",
                        severity="WARNING",
                        category="LONG_WAIT_THRESHOLD",
                        message=f"Token {e.token_number} waiting {int(waited // 60)} minutes",
                        owner_role="QUEUE_OPERATOR",
                        status="OPEN",
                        detected_at=now,
                    )
                )

        return alerts

    async def resolve_alert(
        self,
        *,
        principal: AuthenticatedPrincipal,
        alert_key: str,
        resolution_note: str,
    ) -> AlertResolveResponse:
        now = datetime.now(UTC)
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="alert.resolved",
            entity_type="operational_alert",
            entity_id=alert_key,
            metadata={"resolution_note": resolution_note},
        )
        await self._session.commit()
        return AlertResolveResponse(alert_key=alert_key, status="RESOLVED", resolved_at=now)
