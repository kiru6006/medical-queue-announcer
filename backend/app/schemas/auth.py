import uuid

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=6, max_length=128)


class UserPrincipalResponse(BaseModel):
    user_id: uuid.UUID
    hospital_id: uuid.UUID
    username: str
    email: str
    full_name: str
    roles: list[str]
    permissions: list[str]


class LoginResponse(BaseModel):
    user: UserPrincipalResponse
    csrf_token: str


class LogoutResponse(BaseModel):
    status: str = "logged_out"


class HealthResponse(BaseModel):
    status: str
    database: str | None = None


class HospitalResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    timezone: str
    default_privacy_mode: str
    default_announcement_mode: str
    allow_patient_id_on_display: bool
    is_active: bool


class StaffUserSummaryResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    username: str
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
