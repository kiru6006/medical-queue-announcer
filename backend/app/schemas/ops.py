import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.domain.enums import DoctorAvailability


class PriorityOverrideRequest(BaseModel):
    priority_level: int = Field(ge=0, le=10)
    reason: str = Field(min_length=3, max_length=255)


class TransferRequest(BaseModel):
    target_doctor_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=255)


class DoctorAvailabilityRequest(BaseModel):
    availability_status: DoctorAvailability


class DoctorReportItem(BaseModel):
    doctor_id: uuid.UUID
    doctor_name: str
    served_count: int
    waiting_count: int


class HourlyArrivalItem(BaseModel):
    hour: int
    count: int


class OperationalReportResponse(BaseModel):
    service_date: date
    total_appointments: int
    checked_in_count: int
    waiting_count: int
    called_count: int
    in_consultation_count: int
    completed_count: int
    no_show_count: int
    avg_wait_seconds: float | None
    median_wait_seconds: float | None
    p90_wait_seconds: float | None
    longest_current_wait_seconds: float | None
    avg_consultation_seconds: float | None
    no_show_rate: float
    recall_rate: float
    announcement_failure_rate: float
    offline_displays_count: int
    patients_served_per_doctor: list[DoctorReportItem]
    hourly_arrivals: list[HourlyArrivalItem]


class OperationalAlertItem(BaseModel):
    alert_key: str
    severity: str  # WARNING | CRITICAL
    category: str
    message: str
    owner_role: str
    status: str  # OPEN
    detected_at: datetime


class AlertResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=3, max_length=255)


class AlertResolveResponse(BaseModel):
    alert_key: str
    status: str = "RESOLVED"
    resolved_at: datetime
