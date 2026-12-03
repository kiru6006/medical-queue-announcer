import uuid

from sqlalchemy import Boolean, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import AnnouncementMode, PrivacyMode
from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin


class Hospital(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "hospitals"

    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    default_privacy_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=PrivacyMode.TOKEN_ONLY.value
    )
    default_announcement_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AnnouncementMode.TOKEN_ONLY.value
    )
    allow_patient_id_on_display: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Department(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_departments_hospital_code"),
        Index("ix_departments_hospital_id", "hospital_id"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(12), nullable=False, default="GN")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class WaitingArea(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "waiting_areas"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_waiting_areas_hospital_code"),
        Index("ix_waiting_areas_hospital_id", "hospital_id"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AudioZone(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "audio_zones"
    __table_args__ = (
        UniqueConstraint("hospital_id", "code", name="uq_audio_zones_hospital_code"),
        Index("ix_audio_zones_hospital_id", "hospital_id"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    waiting_area_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("waiting_areas.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    fencing_epoch: Mapped[int] = mapped_column(nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class ConsultationRoom(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "consultation_rooms"
    __table_args__ = (
        UniqueConstraint("hospital_id", "room_number", name="uq_rooms_hospital_number"),
        Index("ix_rooms_hospital_department", "hospital_id", "department_id"),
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
    room_number: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AppSetting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "app_settings"
    __table_args__ = (
        UniqueConstraint("hospital_id", "setting_key", name="uq_app_settings_hospital_key"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    setting_key: Mapped[str] = mapped_column(String(100), nullable=False)
    setting_value: Mapped[dict[str, object]] = mapped_column(JSONType, nullable=False, default=dict)
