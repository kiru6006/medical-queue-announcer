import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import Role, User, UserSession
from app.models.organization import Hospital
from app.models.system import AuditEvent


class AuthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_user_by_identifier(self, identifier: str) -> User | None:
        stmt = select(User).where(
            or_(User.username == identifier, User.email == identifier)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_users_by_hospital(self, hospital_id: uuid.UUID) -> list[User]:
        stmt = select(User).where(User.hospital_id == hospital_id).order_by(User.username)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def create_session(
        self,
        *,
        user_id: uuid.UUID,
        hospital_id: uuid.UUID,
        token_hash: str,
        csrf_token_hash: str,
        expires_at: datetime,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> UserSession:
        record = UserSession(
            user_id=user_id,
            hospital_id=hospital_id,
            token_hash=token_hash,
            csrf_token_hash=csrf_token_hash,
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def get_active_session_by_hash(self, token_hash: str) -> UserSession | None:
        now = datetime.now(UTC)
        stmt = select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def revoke_session(self, user_session: UserSession) -> None:
        user_session.revoked_at = datetime.now(UTC)
        await self._session.flush()

    async def get_hospital(self, hospital_id: uuid.UUID) -> Hospital | None:
        stmt = select(Hospital).where(Hospital.id == hospital_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_hospitals(self, hospital_id: uuid.UUID | None = None) -> list[Hospital]:
        stmt = select(Hospital).order_by(Hospital.name)
        if hospital_id is not None:
            stmt = stmt.where(Hospital.id == hospital_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_role_by_code(self, code: str) -> Role | None:
        stmt = select(Role).where(Role.code == code)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_audit_event(
        self,
        *,
        hospital_id: uuid.UUID,
        actor_user_id: uuid.UUID | None,
        actor_role: str | None,
        action: str,
        entity_type: str,
        entity_id: str | None,
        outcome: str = "SUCCESS",
        metadata: dict[str, object] | None = None,
    ) -> AuditEvent:
        last_stmt = (
            select(AuditEvent.entry_hash)
            .where(AuditEvent.hospital_id == hospital_id)
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
            .limit(1)
        )
        prev_hash = (await self._session.execute(last_stmt)).scalar_one_or_none()
        now = datetime.now(UTC)
        raw = "|".join(
            [
                prev_hash or "GENESIS",
                str(hospital_id),
                action,
                entity_type,
                entity_id or "",
                outcome,
                now.isoformat(),
            ]
        )
        entry_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        event = AuditEvent(
            hospital_id=hospital_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            outcome=outcome,
            metadata_json=metadata or {},
            prev_hash=prev_hash,
            entry_hash=entry_hash,
            created_at=now,
        )
        self._session.add(event)
        await self._session.flush()
        return event
