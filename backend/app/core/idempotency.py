import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.system import IdempotencyKey

IDEMPOTENCY_TTL_HOURS = 24


def compute_request_fingerprint(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class IdempotencyManager:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lookup(
        self,
        *,
        hospital_id: uuid.UUID,
        idempotency_key: str | None,
        endpoint: str,
        payload: Any,
    ) -> tuple[int, dict[str, object]] | None:
        if not idempotency_key:
            return None
        fingerprint = compute_request_fingerprint(payload)
        stmt = select(IdempotencyKey).where(
            IdempotencyKey.hospital_id == hospital_id,
            IdempotencyKey.idempotency_key == idempotency_key,
            IdempotencyKey.endpoint == endpoint,
        )
        res = await self._session.execute(stmt)
        existing = res.scalar_one_or_none()
        if existing is None:
            return None
        if existing.request_fingerprint != fingerprint:
            raise AppError(
                status_code=status.HTTP_409_CONFLICT,
                code="IDEMPOTENCY_KEY_CONFLICT",
                message="Idempotency-Key already used with a different request payload",
            )
        return existing.response_status, existing.response_body

    async def record(
        self,
        *,
        hospital_id: uuid.UUID,
        idempotency_key: str | None,
        endpoint: str,
        payload: Any,
        response_status: int,
        response_body: dict[str, object],
    ) -> None:
        if not idempotency_key:
            return
        fingerprint = compute_request_fingerprint(payload)
        entry = IdempotencyKey(
            hospital_id=hospital_id,
            idempotency_key=idempotency_key,
            endpoint=endpoint,
            request_fingerprint=fingerprint,
            response_status=response_status,
            response_body=response_body,
            expires_at=datetime.now(UTC) + timedelta(hours=IDEMPOTENCY_TTL_HOURS),
        )
        self._session.add(entry)
        await self._session.flush()
