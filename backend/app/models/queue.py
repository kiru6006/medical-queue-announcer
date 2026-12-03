import uuid
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import QueueStatus
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class QueueCounter(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "queue_counters"
    __table_args__ = (
        UniqueConstraint(
            "hospital_id",
            "queue_scope",
            "service_date",
            name="uq_queue_counters_scope_date",
        ),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    queue_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(12), nullable=False)
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    last_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class QueueEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "queue_entries"
    __table_args__ = (
        UniqueConstraint(
            "hospital_id",
            "service_date",
            "token_number",
            name="uq_queue_entries_hospital_date_token",
        ),
        Index(
            "uq_queue_entries_one_active_per_room",
            "room_id",
            unique=True,
            postgresql_where=text(
                "status IN ('CALLED', 'IN_CONSULTATION') AND room_id IS NOT NULL"
            ),
            sqlite_where=text(
                "status IN ('CALLED', 'IN_CONSULTATION') AND room_id IS NOT NULL"
            ),
        ),
        Index("ix_queue_entries_hospital_date_status", "hospital_id", "service_date", "status"),
        Index("ix_queue_entries_doctor_date_status", "doctor_id", "service_date", "status"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("consultation_rooms.id", ondelete="SET NULL"), nullable=True
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    token_number: Mapped[str] = mapped_column(String(32), nullable=False)
    token_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=QueueStatus.WAITING.value
    )
    priority_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    checked_in_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consultation_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consultation_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    recall_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class QueueStatusHistory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "queue_status_history"
    __table_args__ = (
        Index("ix_queue_status_history_entry_id", "queue_entry_id"),
        Index("ix_queue_status_history_hospital_created", "hospital_id", "created_at"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    queue_entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queue_entries.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
