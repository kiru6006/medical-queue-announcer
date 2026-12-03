import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import AnnouncementMode, PlaybackStatus
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class AnnouncementTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "announcement_templates"
    __table_args__ = (
        UniqueConstraint(
            "hospital_id",
            "language_code",
            "mode",
            name="uq_announcement_templates_hosp_lang_mode",
        ),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    language_code: Mapped[str] = mapped_column(String(16), nullable=False)
    mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AnnouncementMode.TOKEN_ONLY.value
    )
    template_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AnnouncementEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "announcement_events"
    __table_args__ = (
        Index("ix_announcement_events_hospital_created", "hospital_id", "created_at"),
        Index("ix_announcement_events_zone_seq", "audio_zone_id", "zone_sequence"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    queue_entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queue_entries.id", ondelete="CASCADE"), nullable=False
    )
    audio_zone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("audio_zones.id", ondelete="SET NULL"), nullable=True
    )
    zone_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    language_code: Mapped[str] = mapped_column(String(16), nullable=False, default="en-IN")
    announcement_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AnnouncementMode.TOKEN_ONLY.value
    )
    rendered_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_recall: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class AnnouncementPlayback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "announcement_playbacks"
    __table_args__ = (
        UniqueConstraint(
            "announcement_event_id",
            "display_device_id",
            name="uq_announcement_playbacks_event_device",
        ),
    )

    announcement_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcement_events.id", ondelete="CASCADE"), nullable=False
    )
    display_device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("display_devices.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=PlaybackStatus.PENDING.value
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(255), nullable=True)
