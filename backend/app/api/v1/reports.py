from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission, verify_csrf
from app.application.auth_service import AuthenticatedPrincipal
from app.application.reporting_service import ReportingService
from app.domain.rbac import Permission
from app.schemas.ops import (
    AlertResolveRequest,
    AlertResolveResponse,
    OperationalAlertItem,
    OperationalReportResponse,
)

router = APIRouter(prefix="/api/v1", tags=["reports"])


@router.get("/reports/summary", response_model=OperationalReportResponse)
async def get_operational_report(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.REPORTS_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    service_date: Annotated[date | None, Query()] = None,
) -> OperationalReportResponse:
    service = ReportingService(db)
    return await service.build_summary(
        hospital_id=principal.hospital_id, service_date=service_date
    )


@router.get("/reports/export.csv")
async def export_operational_report_csv(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.REPORTS_EXPORT)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    service_date: Annotated[date | None, Query()] = None,
) -> Response:
    service = ReportingService(db)
    csv_body = await service.export_summary_csv(
        hospital_id=principal.hospital_id, service_date=service_date
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="operational-report.csv"'},
    )


@router.get("/alerts", response_model=list[OperationalAlertItem])
async def list_alerts(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[OperationalAlertItem]:
    service = ReportingService(db)
    return await service.list_operational_alerts(hospital_id=principal.hospital_id)


@router.post(
    "/alerts/{alert_key:path}/resolve",
    response_model=AlertResolveResponse,
    dependencies=[Depends(verify_csrf)],
)
async def resolve_alert(
    alert_key: str,
    payload: AlertResolveRequest,
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.QUEUE_CALL)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AlertResolveResponse:
    service = ReportingService(db)
    return await service.resolve_alert(
        principal=principal,
        alert_key=alert_key,
        resolution_note=payload.resolution_note,
    )
