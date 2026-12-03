import hashlib
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.application.auth_service import AuthenticatedPrincipal
from app.domain.rbac import Permission
from app.models.system import AuditEvent

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


def compute_audit_hash(
    *,
    prev_hash: str | None,
    hospital_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: str | None,
    outcome: str,
    created_at_iso: str,
) -> str:
    raw = "|".join(
        [
            prev_hash or "GENESIS",
            str(hospital_id),
            action,
            entity_type,
            entity_id or "",
            outcome,
            created_at_iso,
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class AuditEventResponse(BaseModel):
    id: uuid.UUID
    hospital_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: str | None
    outcome: str
    prev_hash: str | None
    entry_hash: str | None
    created_at: datetime


class AuditChainVerifyResponse(BaseModel):
    checked_count: int
    valid: bool
    first_broken_event_id: uuid.UUID | None = None


@router.get("/events", response_model=list[AuditEventResponse])
async def list_audit_events(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.AUDIT_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(default=100, ge=1, le=500),
) -> list[AuditEventResponse]:
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.hospital_id == principal.hospital_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    )
    events = list((await db.execute(stmt)).scalars().all())
    return [
        AuditEventResponse(
            id=e.id,
            hospital_id=e.hospital_id,
            actor_user_id=e.actor_user_id,
            actor_role=e.actor_role,
            action=e.action,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            outcome=e.outcome,
            prev_hash=e.prev_hash,
            entry_hash=e.entry_hash,
            created_at=e.created_at,
        )
        for e in events
    ]


@router.get("/verify-chain", response_model=AuditChainVerifyResponse)
async def verify_audit_chain(
    principal: Annotated[
        AuthenticatedPrincipal,
        Depends(require_permission(Permission.AUDIT_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuditChainVerifyResponse:
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.hospital_id == principal.hospital_id)
        .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
    )
    events = list((await db.execute(stmt)).scalars().all())
    expected_prev: str | None = None
    for e in events:
        ts = e.created_at if e.created_at.tzinfo else e.created_at.replace(tzinfo=UTC)
        expected_hash = compute_audit_hash(
            prev_hash=expected_prev,
            hospital_id=e.hospital_id,
            action=e.action,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            outcome=e.outcome,
            created_at_iso=ts.isoformat(),
        )
        if e.prev_hash != expected_prev or e.entry_hash != expected_hash:
            return AuditChainVerifyResponse(
                checked_count=len(events),
                valid=False,
                first_broken_event_id=e.id,
            )
        expected_prev = e.entry_hash
    return AuditChainVerifyResponse(checked_count=len(events), valid=True)
