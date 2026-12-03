import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncEngine

from app.api.v1.appointments import router as appointments_router
from app.api.v1.audit import router as audit_router
from app.api.v1.auth import router as auth_router
from app.api.v1.displays import router as displays_router
from app.api.v1.health import router as health_router
from app.api.v1.hospitals import router as hospitals_router
from app.api.v1.patients import router as patients_router
from app.api.v1.queue_ops import router as queue_ops_router
from app.api.v1.queues import router as queues_router
from app.api.v1.reports import router as reports_router
from app.api.v1.ws import router as ws_router
from app.core.config import Settings, get_settings
from app.core.database import build_engine, build_session_factory
from app.core.errors import register_exception_handlers
from app.core.security_middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from app.core.telemetry import MetricsMiddleware, configure_telemetry, metrics_router
from app.event_engine.outbox_dispatcher import OutboxDispatcher
from app.event_engine.ws_hub import DisplayWebSocketHub


def create_app(
    settings: Settings | None = None,
    *,
    engine: AsyncEngine | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    db_engine = engine or build_engine(app_settings.database_url)
    owns_engine = engine is None

    session_factory = build_session_factory(db_engine)
    ws_hub = DisplayWebSocketHub()

    async def _dispatch_to_hub(envelope: dict[str, object]) -> None:
        await ws_hub.broadcast_event(
            hospital_id=uuid.UUID(str(envelope["hospital_id"])),
            scope_type=str(envelope["scope_type"]),
            scope_id=str(envelope["scope_id"]),
            envelope=envelope,
        )

    dispatcher = OutboxDispatcher(session_factory, _dispatch_to_hub)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        stop_event = asyncio.Event()

        async def _outbox_loop() -> None:
            while not stop_event.is_set():
                with suppress(Exception):
                    await dispatcher.dispatch_pending_batch()
                with suppress(TimeoutError):
                    await asyncio.wait_for(stop_event.wait(), timeout=0.5)

        worker = (
            asyncio.create_task(_outbox_loop())
            if app_settings.app_env != "test"
            else None
        )
        yield
        stop_event.set()
        if worker is not None:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker
        if owns_engine:
            await db_engine.dispose()

    app = FastAPI(
        title=app_settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.state.settings = app_settings
    app.state.engine = db_engine
    app.state.session_factory = session_factory
    app.state.ws_hub = ws_hub
    app.state.outbox_dispatcher = dispatcher

    app.add_middleware(SecurityHeadersMiddleware, settings=app_settings)
    app.add_middleware(MetricsMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=500 if app_settings.app_env == "test" else 120,
        window_seconds=60,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key", "X-Device-Token"],
    )

    register_exception_handlers(app)
    configure_telemetry(app)

    app.include_router(health_router)
    app.include_router(metrics_router)
    app.include_router(auth_router)
    app.include_router(hospitals_router)
    app.include_router(patients_router)
    app.include_router(appointments_router)
    app.include_router(queues_router)
    app.include_router(queue_ops_router)
    app.include_router(reports_router)
    app.include_router(audit_router)
    app.include_router(displays_router)
    app.include_router(ws_router)

    return app


app = create_app()
