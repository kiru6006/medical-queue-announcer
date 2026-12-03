import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, Field

from app.domain.enums import AppointmentType, PrivacyMode


class PatientCreateRequest(BaseModel):
    patient_code: str | None = Field(default=None, max_length=40)
    full_name: str = Field(min_length=2, max_length=200)
    preferred_display_name: str | None = Field(default=None, max_length=120)
    preferred_pronunciation: str | None = Field(default=None, max_length=200)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=24)
    mobile_number: str | None = Field(default=None, max_length=32)
    preferred_language: str = Field(default="en-IN", max_length=16)
    name_announcement_opt_in: bool = False
    patient_id_display_consent: bool = False
    privacy_preference: PrivacyMode = PrivacyMode.TOKEN_ONLY


class PatientUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    preferred_display_name: str | None = Field(default=None, max_length=120)
    preferred_pronunciation: str | None = Field(default=None, max_length=200)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=24)
    mobile_number: str | None = Field(default=None, max_length=32)
    preferred_language: str | None = Field(default=None, max_length=16)
    name_announcement_opt_in: bool | None = None
    patient_id_display_consent: bool | None = None
    privacy_preference: PrivacyMode | None = None


class PatientResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    patient_code: str
    full_name: str
    preferred_display_name: str | None
    preferred_pronunciation: str | None
    age: int | None
    gender: str | None
    mobile_number: str | None
    preferred_language: str
    name_announcement_opt_in: bool
    patient_id_display_consent: bool
    privacy_preference: str
    potential_duplicates: list[str] = Field(default_factory=list)


class ImportRowPreview(BaseModel):
    row_number: int
    patient_code: str | None
    full_name: str
    age: int | None
    gender: str | None
    mobile_number: str | None
    preferred_language: str
    status: str  # VALID | INVALID | DUPLICATE
    errors: list[str] = Field(default_factory=list)


class ImportPreviewResponse(BaseModel):
    total_rows: int
    valid_count: int
    invalid_count: int
    duplicate_count: int
    rows: list[ImportRowPreview]


class ImportConfirmRow(BaseModel):
    patient_code: str | None = Field(default=None, max_length=40)
    full_name: str = Field(min_length=2, max_length=200)
    age: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=24)
    mobile_number: str | None = Field(default=None, max_length=32)
    preferred_language: str = Field(default="en-IN", max_length=16)


class ImportConfirmRequest(BaseModel):
    rows: list[ImportConfirmRow] = Field(min_length=1, max_length=500)


class ImportConfirmResponse(BaseModel):
    inserted_count: int
    skipped_duplicate_count: int
    inserted_patient_codes: list[str]
    skipped_rows: list[dict[str, str]]


class DoctorResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    department_id: uuid.UUID
    default_room_id: uuid.UUID | None
    doctor_code: str
    full_name: str
    specialization: str
    token_prefix: str
    availability_status: str


class RoomResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    department_id: uuid.UUID | None
    room_number: str
    name: str


class AppointmentCreateRequest(BaseModel):
    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    room_id: uuid.UUID | None = None
    appointment_type: AppointmentType = AppointmentType.SCHEDULED
    service_date: date | None = None
    scheduled_time: time | None = None
    check_in_immediately: bool = False


class AppointmentResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    department_id: uuid.UUID
    room_id: uuid.UUID | None
    appointment_code: str
    appointment_type: str
    service_date: date
    scheduled_time: time | None
    status: str
    checked_in_at: datetime | None
    queue_entry_id: uuid.UUID | None = None
    token_number: str | None = None


class QueueEntryResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    appointment_id: uuid.UUID
    patient_id: uuid.UUID
    patient_code: str
    patient_name: str
    doctor_id: uuid.UUID
    room_id: uuid.UUID | None
    service_date: date
    token_number: str
    token_sequence: int
    status: str
    priority_level: int
    priority_reason: str | None
    checked_in_at: datetime
    called_at: datetime | None
    consultation_started_at: datetime | None
    consultation_completed_at: datetime | None
    recall_count: int
    version: int


class QueueActionRequest(BaseModel):
    room_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=255)
    expected_version: int | None = None


class CompleteActionRequest(BaseModel):
    call_next: bool = False
    room_id: uuid.UUID | None = None
    expected_version: int | None = None


class RecallResponse(BaseModel):
    queue_entry: QueueEntryResponse
    announcement_event_id: uuid.UUID
    rendered_text: str


class CompleteResponse(BaseModel):
    completed_entry: QueueEntryResponse
    next_called_entry: QueueEntryResponse | None = None
