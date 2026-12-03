from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_app_settings,
    get_current_principal,
    get_current_session_context,
    get_db,
    verify_csrf,
)
from app.application.auth_service import AuthenticatedPrincipal, AuthService
from app.core.config import Settings
from app.models.auth import UserSession
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    UserPrincipalResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _to_user_response(principal: AuthenticatedPrincipal) -> UserPrincipalResponse:
    return UserPrincipalResponse(
        user_id=principal.user_id,
        hospital_id=principal.hospital_id,
        username=principal.username,
        email=principal.email,
        full_name=principal.full_name,
        roles=sorted(r.value for r in principal.roles),
        permissions=sorted(p.value for p in principal.permissions),
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> LoginResponse:
    service = AuthService(db, settings)
    ip_addr = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    result = await service.login(
        identifier=payload.identifier,
        password=payload.password,
        ip_address=ip_addr,
        user_agent=user_agent[:255] if user_agent else None,
    )

    max_age = settings.session_ttl_minutes * 60
    response.set_cookie(
        key=settings.session_cookie_name,
        value=result.raw_session_token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=result.raw_csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    return LoginResponse(
        user=_to_user_response(result.principal),
        csrf_token=result.raw_csrf_token,
    )


@router.post("/logout", response_model=LogoutResponse, dependencies=[Depends(verify_csrf)])
async def logout(
    response: Response,
    ctx: Annotated[
        tuple[AuthenticatedPrincipal, UserSession],
        Depends(get_current_session_context),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> LogoutResponse:
    principal, db_session = ctx
    service = AuthService(db, settings)
    await service.logout(db_session, principal)
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")
    return LogoutResponse()


@router.get("/me", response_model=UserPrincipalResponse)
async def me(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> UserPrincipalResponse:
    return _to_user_response(principal)
