"""OpenTelemetry tracing and PHI-free Prometheus metrics."""

import time

from fastapi import APIRouter, FastAPI, Request, Response
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

HTTP_REQUESTS_TOTAL = Counter(
    "medicall_http_requests_total",
    "Total HTTP requests by method, route template, and status class (zero PHI)",
    ["method", "route", "status_class"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "medicall_http_request_duration_seconds",
    "HTTP request latency seconds (zero PHI)",
    ["method", "route"],
)

metrics_router = APIRouter(tags=["observability"])


@metrics_router.get("/metrics", include_in_schema=False)
async def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        route_obj = request.scope.get("route")
        route_template = getattr(route_obj, "path", "unmatched")
        status_class = f"{response.status_code // 100}xx"
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            route=route_template,
            status_class=status_class,
        ).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(
            method=request.method,
            route=route_template,
        ).observe(elapsed)
        return response


def configure_telemetry(app: FastAPI, *, service_name: str = "medicall-queue-backend") -> None:
    if not isinstance(trace.get_tracer_provider(), TracerProvider):
        provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
        trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)
