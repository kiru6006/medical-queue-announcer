import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission, verify_csrf
from app.application.auth_service import AuthenticatedPrincipal
from app.application.patient_service import PatientService
from app.core.idempotency import IdempotencyManager
from app.domain.rbac import Permission
from app.schemas.queue import (
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportPreviewResponse,
    PatientCreateRequest,
    PatientResponse,
    PatientUpdateRequest,
)

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])


@router.get("", response_model=list[PatientResponse])
async def list_patients(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.PATIENTS_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(default=None, max_length=120),
) -> list[PatientResponse]:
    service = PatientService(db)
    return await service.list_patients(hospital_id=principal.hospital_id, query=q)


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def register_patient(
    payload: PatientCreateRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.PATIENTS_WRITE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> PatientResponse:
    idem = IdempotencyManager(db)
    endpoint = "POST /api/v1/patients"
    req_dict = payload.model_dump(mode="json")
    cached = await idem.lookup(
        hospital_id=principal.hospital_id,
        idempotency_key=idempotency_key,
        endpoint=endpoint,
        payload=req_dict,
    )
    if cached is not None:
        return PatientResponse.model_validate(cached[1])

    service = PatientService(db)
    resp = await service.register_patient(principal=principal, payload=payload)
    if idempotency_key:
        await idem.record(
            hospital_id=principal.hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            payload=req_dict,
            response_status=201,
            response_body=resp.model_dump(mode="json"),
        )
        await db.commit()
    return resp


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    dependencies=[Depends(verify_csrf)],
)
async def update_patient(
    patient_id: uuid.UUID,
    payload: PatientUpdateRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.PATIENTS_WRITE)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PatientResponse:
    service = PatientService(db)
    return await service.update_patient(
        principal=principal, patient_id=patient_id, payload=payload
    )


@router.post(
    "/import/preview",
    response_model=ImportPreviewResponse,
    dependencies=[Depends(verify_csrf)],
)
async def preview_patient_import(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.PATIENTS_IMPORT)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File()],
) -> ImportPreviewResponse:
    content = await file.read()
    service = PatientService(db)
    return await service.preview_import(
        hospital_id=principal.hospital_id,
        filename=file.filename or "upload.csv",
        content=content,
    )


@router.post(
    "/import/confirm",
    response_model=ImportConfirmResponse,
    dependencies=[Depends(verify_csrf)],
)
async def confirm_patient_import(
    payload: ImportConfirmRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.PATIENTS_IMPORT)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ImportConfirmResponse:
    service = PatientService(db)
    return await service.confirm_import(principal=principal, payload=payload)


@router.get("/export.csv")
async def export_patients_csv(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.REPORTS_EXPORT)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    service = PatientService(db)
    csv_body = await service.export_patients_csv(hospital_id=principal.hospital_id)
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="patients-export.csv"'},
    )
