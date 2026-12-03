import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import enforce_hospital_scope, get_db, require_permission
from app.application.auth_service import AuthenticatedPrincipal
from app.core.errors import AppError
from app.domain.rbac import Permission
from app.repositories.auth_repo import AuthRepository
from app.schemas.auth import HospitalResponse, StaffUserSummaryResponse

router = APIRouter(prefix="/api/v1/hospitals", tags=["hospitals"])


@router.get("", response_model=list[HospitalResponse])
async def list_hospitals(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.HOSPITAL_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[HospitalResponse]:
    repo = AuthRepository(db)
    scope_id = None if principal.is_super_admin else principal.hospital_id
    hospitals = await repo.list_hospitals(hospital_id=scope_id)
    return [
        HospitalResponse(
            id=h.id,
            code=h.code,
            name=h.name,
            timezone=h.timezone,
            default_privacy_mode=h.default_privacy_mode,
            default_announcement_mode=h.default_announcement_mode,
            allow_patient_id_on_display=h.allow_patient_id_on_display,
            is_active=h.is_active,
        )
        for h in hospitals
    ]


@router.get("/{hospital_id}", response_model=HospitalResponse)
async def get_hospital(
    hospital_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.HOSPITAL_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> HospitalResponse:
    enforce_hospital_scope(principal, hospital_id)
    repo = AuthRepository(db)
    hospital = await repo.get_hospital(hospital_id)
    if hospital is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="HOSPITAL_NOT_FOUND",
            message="Hospital not found",
        )
    return HospitalResponse(
        id=hospital.id,
        code=hospital.code,
        name=hospital.name,
        timezone=hospital.timezone,
        default_privacy_mode=hospital.default_privacy_mode,
        default_announcement_mode=hospital.default_announcement_mode,
        allow_patient_id_on_display=hospital.allow_patient_id_on_display,
        is_active=hospital.is_active,
    )


@router.get("/{hospital_id}/users", response_model=list[StaffUserSummaryResponse])
async def list_hospital_users(
    hospital_id: uuid.UUID,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.USERS_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[StaffUserSummaryResponse]:
    enforce_hospital_scope(principal, hospital_id)
    repo = AuthRepository(db)
    users = await repo.list_users_by_hospital(hospital_id)
    return [
        StaffUserSummaryResponse(
            id=u.id,
            hospital_id=u.hospital_id,
            username=u.username,
            email=u.email,
            full_name=u.full_name,
            is_active=u.is_active,
            roles=sorted(link.role.code for link in u.role_links if link.role is not None),
        )
        for u in users
    ]
