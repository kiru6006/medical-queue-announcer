import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.enums import AppointmentType, DoctorAvailability, PrivacyMode
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Patient(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("hospital_id", "patient_code", name="uq_patients_hospital_code"),
        Index("ix_patients_hospital_name", "hospital_id", "full_name"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    patient_code: Mapped[str] = mapped_column(String(40), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    preferred_display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_pronunciation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(24), nullable=True)
    mobile_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(16), nullable=False, default="en-IN")
    name_announcement_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    patient_id_display_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    privacy_preference: Mapped[str] = mapped_column(
        String(32), nullable=False, default=PrivacyMode.TOKEN_ONLY.value
    )


class Doctor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "doctors"
    __table_args__ = (
        UniqueConstraint("hospital_id", "doctor_code", name="uq_doctors_hospital_code"),
        Index("ix_doctors_hospital_dept", "hospital_id", "department_id"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    default_room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("consultation_rooms.id", ondelete="SET NULL"), nullable=True
    )
    doctor_code: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    specialization: Mapped[str] = mapped_column(String(150), nullable=False, default="")
    token_prefix: Mapped[str] = mapped_column(String(12), nullable=False, default="DR")
    availability_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DoctorAvailability.AVAILABLE.value
    )
    auto_call_next: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class DoctorSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "doctor_sessions"
    __table_args__ = (
        Index("ix_doctor_sessions_hospital_date", "hospital_id", "service_date"),
        Index("ix_doctor_sessions_doctor_id", "doctor_id"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consultation_rooms.id", ondelete="RESTRICT"), nullable=False
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DoctorAvailability.AVAILABLE.value
    )
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Appointment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("hospital_id", "appointment_code", name="uq_appointments_hospital_code"),
        Index("ix_appointments_hospital_date", "hospital_id", "service_date"),
        Index("ix_appointments_doctor_date", "doctor_id", "service_date"),
    )

    hospital_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("consultation_rooms.id", ondelete="SET NULL"), nullable=True
    )
    appointment_code: Mapped[str] = mapped_column(String(40), nullable=False)
    appointment_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default=AppointmentType.SCHEDULED.value
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SCHEDULED")
