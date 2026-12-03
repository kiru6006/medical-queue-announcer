import uuid
from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import AuthenticatedPrincipal, AuthService
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import constant_time_equals, hash_token
from app.domain.rbac import Permission
from app.models.auth import UserSession


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory = request.app.state.session_factory
    async with session_factory() as session:
        yield session


def get_app_settings(request: Request) -> Settings:
    settings: Settings | None = getattr(request.app.state, "settings", None)
    return settings if settings is not None else get_settings()


async def get_current_session_context(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> tuple[AuthenticatedPrincipal, UserSession]:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHENTICATED",
            message="Authentication required",
        )
    service = AuthService(db, settings)
    return await service.resolve_session(raw_token)


async def get_current_principal(
    ctx: Annotated[
        tuple[AuthenticatedPrincipal, UserSession],
        Depends(get_current_session_context),
    ],
) -> AuthenticatedPrincipal:
    return ctx[0]


async def verify_csrf(
    request: Request,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    csrf_header = request.headers.get(settings.csrf_header_name)
    if not csrf_header or not constant_time_equals(
        hash_token(csrf_header), principal.csrf_token_hash
    ):
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="CSRF_INVALID",
            message="Missing or invalid CSRF token",
        )


def require_permission(
    permission: Permission,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedPrincipal]]:
    async def _checker(
        principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    ) -> AuthenticatedPrincipal:
        if permission not in principal.permissions:
            raise AppError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="FORBIDDEN",
                message=f"Missing required permission: {permission.value}",
            )
        return principal

    return _checker


def enforce_hospital_scope(
    principal: AuthenticatedPrincipal,
    target_hospital_id: uuid.UUID,
) -> None:
    if principal.is_super_admin:
        return
    if principal.hospital_id != target_hospital_id:
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="CLINIC_ISOLATION_VIOLATION",
            message="Access to another hospital is forbidden",
        )
