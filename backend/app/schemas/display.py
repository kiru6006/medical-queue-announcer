import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.domain.enums import PlaybackStatus, PrivacyMode


class DisplayCreateRequest(BaseModel):
    display_code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=150)
    department_id: uuid.UUID | None = None
    waiting_area_id: uuid.UUID | None = None
    audio_zone_id: uuid.UUID | None = None
    room_ids: list[uuid.UUID] = Field(default_factory=list)
    layout_mode: str = Field(default="LAYOUT_A", max_length=32)
    privacy_mode: PrivacyMode = PrivacyMode.TOKEN_ONLY
    is_primary_audio: bool = False


class DisplayResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    display_code: str
    name: str
    layout_mode: str
    privacy_mode: str
    is_primary_audio: bool
    audio_enabled: bool
    status: str
    room_ids: list[uuid.UUID]
    last_heartbeat_at: datetime | None
    last_error: str | None


class PairingCodeResponse(BaseModel):
    display_id: uuid.UUID
    pairing_code: str
    expires_at: datetime


class PairDeviceRequest(BaseModel):
    pairing_code: str = Field(min_length=6, max_length=64)


class PairDeviceResponse(BaseModel):
    display_id: uuid.UUID
    hospital_id: uuid.UUID
    display_name: str
    device_token: str
    layout_mode: str
    is_primary_audio: bool


class MaskedQueueItem(BaseModel):
    queue_entry_id: uuid.UUID
    token_number: str
    display_name: str | None
    patient_code: str | None
    room_number: str | None
    doctor_name: str
    status: str
    recall_count: int
    called_at: datetime | None


class DisplaySnapshotResponse(BaseModel):
    display_id: uuid.UUID
    hospital_name: str
    display_name: str
    layout_mode: str
    privacy_mode: str
    is_primary_audio: bool
    fencing_epoch: int
    latest_sequence: int
    server_time: datetime
    now_calling: list[MaskedQueueItem]
    upcoming: list[MaskedQueueItem]


class HeartbeatRequest(BaseModel):
    audio_enabled: bool = False
    last_error: str | None = Field(default=None, max_length=255)
    browser_info: dict[str, object] | None = None


class HeartbeatResponse(BaseModel):
    display_id: uuid.UUID
    status: str
    server_time: datetime


class AnnouncementAckRequest(BaseModel):
    status: PlaybackStatus
    error_message: str | None = Field(default=None, max_length=255)


class AnnouncementAckResponse(BaseModel):
    announcement_event_id: uuid.UUID
    display_device_id: uuid.UUID
    status: str
