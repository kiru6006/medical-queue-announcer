import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import DisplayStatus, PrivacyMode
from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class DisplayDevice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "display_devices"
    __table_args__ = (
        UniqueConstraint("hospital_id", "display_code", name="uq_display_devices_hospital_code"),
        Index(
            "uq_display_devices_one_primary_audio_per_zone",
            "audio_zone_id",
            unique=True,
            postgresql_where=text(
                "is_primary_audio = true AND audio_zone_id IS NOT NULL AND revoked_at IS NULL"
            ),
            sqlite_where=text(
                "is_primary_audio = 1 AND audio_zone_id IS NOT NULL AND revoked_at IS NULL"
            ),
        ),
        Index("ix_display_devices_hospital_id", "hospital_id"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    waiting_area_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("waiting_areas.id", ondelete="SET NULL"), nullable=True
    )
    audio_zone_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("audio_zones.id", ondelete="SET NULL"), nullable=True
    )
    display_code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    layout_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="LAYOUT_A")
    privacy_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=PrivacyMode.TOKEN_ONLY.value
    )
    is_primary_audio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audio_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pairing_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pairing_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    credential_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=DisplayStatus.OFFLINE.value
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(String(255), nullable=True)
    browser_info: Mapped[dict[str, object] | None] = mapped_column(JSONType, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DisplayAssignment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "display_assignments"
    __table_args__ = (
        UniqueConstraint("display_device_id", "room_id", name="uq_display_assignments_pair"),
        Index("ix_display_assignments_room_id", "room_id"),
    )

    display_device_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("display_devices.id", ondelete="CASCADE"), nullable=False
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultation_rooms.id", ondelete="CASCADE"), nullable=False
    )
