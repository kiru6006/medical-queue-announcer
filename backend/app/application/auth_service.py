import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    compute_session_expiry,
    generate_token,
    hash_token,
    verify_password,
)
from app.domain.enums import RoleCode
from app.domain.rbac import Permission, resolve_permissions
from app.models.auth import User, UserSession
from app.repositories.auth_repo import AuthRepository

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user_id: uuid.UUID
    hospital_id: uuid.UUID
    username: str
    email: str
    full_name: str
    roles: frozenset[RoleCode]
    permissions: frozenset[Permission]
    session_id: uuid.UUID
    csrf_token_hash: str

    @property
    def is_super_admin(self) -> bool:
        return RoleCode.SUPER_ADMIN in self.roles


@dataclass(frozen=True)
class LoginResult:
    principal: AuthenticatedPrincipal
    raw_session_token: str
    raw_csrf_token: str
    expires_at: datetime


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._repo = AuthRepository(session)

    @staticmethod
    def _extract_roles(user: User) -> frozenset[RoleCode]:
        roles: set[RoleCode] = set()
        for link in user.role_links:
            if link.role is not None:
                roles.add(RoleCode(link.role.code))
        return frozenset(roles)

    async def login(
        self,
        *,
        identifier: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> LoginResult:
        user = await self._repo.find_user_by_identifier(identifier)
        if user is None or not user.is_active:
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid username or password",
            )

        now = datetime.now(UTC)
        if user.locked_until is not None:
            locked_until = (
                user.locked_until
                if user.locked_until.tzinfo is not None
                else user.locked_until.replace(tzinfo=UTC)
            )
            if locked_until > now:
                await self._repo.add_audit_event(
                    hospital_id=user.hospital_id,
                    actor_user_id=user.id,
                    actor_role=None,
                    action="auth.login.locked",
                    entity_type="user",
                    entity_id=str(user.id),
                    outcome="DENIED",
                )
                await self._session.commit()
                raise AppError(
                    status_code=status.HTTP_423_LOCKED,
                    code="ACCOUNT_LOCKED",
                    message="Account temporarily locked due to failed login attempts",
                )

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            await self._repo.add_audit_event(
                hospital_id=user.hospital_id,
                actor_user_id=user.id,
                actor_role=None,
                action="auth.login.failed",
                entity_type="user",
                entity_id=str(user.id),
                outcome="DENIED",
            )
            await self._session.commit()
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="INVALID_CREDENTIALS",
                message="Invalid username or password",
            )

        roles = self._extract_roles(user)
        if RoleCode.DISPLAY_DEVICE in roles and len(roles) == 1:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="DISPLAY_SCOPE_FORBIDDEN",
                message="Display devices cannot authenticate via staff login",
            )

        user.failed_login_attempts = 0
        user.locked_until = None

        raw_session_token = generate_token(32)
        raw_csrf_token = generate_token(24)
        expires_at = compute_session_expiry(self._settings.session_ttl_minutes)

        db_session = await self._repo.create_session(
            user_id=user.id,
            hospital_id=user.hospital_id,
            token_hash=hash_token(raw_session_token),
            csrf_token_hash=hash_token(raw_csrf_token),
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        primary_role = next(iter(sorted(r.value for r in roles)), None)
        await self._repo.add_audit_event(
            hospital_id=user.hospital_id,
            actor_user_id=user.id,
            actor_role=primary_role,
            action="auth.login.success",
            entity_type="user_session",
            entity_id=str(db_session.id),
            outcome="SUCCESS",
        )
        await self._session.commit()

        principal = AuthenticatedPrincipal(
            user_id=user.id,
            hospital_id=user.hospital_id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            roles=roles,
            permissions=resolve_permissions(set(roles)),
            session_id=db_session.id,
            csrf_token_hash=db_session.csrf_token_hash,
        )
        return LoginResult(
            principal=principal,
            raw_session_token=raw_session_token,
            raw_csrf_token=raw_csrf_token,
            expires_at=expires_at,
        )

    async def resolve_session(
        self, raw_session_token: str
    ) -> tuple[AuthenticatedPrincipal, UserSession]:
        db_session = await self._repo.get_active_session_by_hash(hash_token(raw_session_token))
        if db_session is None:
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="UNAUTHENTICATED",
                message="Invalid or expired session",
            )

        user = await self._repo.get_user_by_id(db_session.user_id)
        if user is None or not user.is_active:
            raise AppError(
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="UNAUTHENTICATED",
                message="Account is inactive",
            )

        roles = self._extract_roles(user)
        principal = AuthenticatedPrincipal(
            user_id=user.id,
            hospital_id=user.hospital_id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            roles=roles,
            permissions=resolve_permissions(set(roles)),
            session_id=db_session.id,
            csrf_token_hash=db_session.csrf_token_hash,
        )
        return principal, db_session

    async def logout(self, db_session: UserSession, principal: AuthenticatedPrincipal) -> None:
        await self._repo.revoke_session(db_session)
        primary_role = next(iter(sorted(r.value for r in principal.roles)), None)
        await self._repo.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=primary_role,
            action="auth.logout",
            entity_type="user_session",
            entity_id=str(db_session.id),
            outcome="SUCCESS",
        )
        await self._session.commit()
