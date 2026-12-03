import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.core.security_middleware import RateLimitMiddleware
from app.domain.enums import RoleCode
from app.main import create_app
from app.models import AuditEvent, Hospital, Role, User, UserRole


@pytest.mark.asyncio
async def test_security_headers_and_metrics_zero_phi(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    r_health = await client.get("/healthz")
    assert r_health.status_code == 200
    assert r_health.headers["x-content-type-options"] == "nosniff"
    assert r_health.headers["x-frame-options"] == "DENY"
    assert r_health.headers["referrer-policy"] == "no-referrer"
    assert "content-security-policy" in r_health.headers

    r_metrics = await client.get("/metrics")
    assert r_metrics.status_code == 200
    assert "medicall_http_requests_total" in r_metrics.text
    assert "patient_name" not in r_metrics.text
    assert "mobile_number" not in r_metrics.text


@pytest.mark.asyncio
async def test_audit_hash_chain_and_tamper_detection(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    role = Role(code=RoleCode.AUDITOR.value, name="Auditor")
    hosp = Hospital(code="G5-AUDIT", name="Audit Clinic")
    db_session.add_all([role, hosp])
    await db_session.flush()

    user = User(
        hospital_id=hosp.id,
        username="g5_auditor",
        email="g5_auditor@test.local",
        full_name="Gate5 Auditor",
        password_hash=hash_password("Gate5Pass!2026"),
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(UserRole(user_id=user.id, role_id=role.id))
    await db_session.commit()

    # Login creates first chained audit event; logout + login creates more
    r1 = await client.post(
        "/api/v1/auth/login", json={"identifier": "g5_auditor", "password": "Gate5Pass!2026"}
    )
    assert r1.status_code == 200
    csrf1 = r1.json()["csrf_token"]
    await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf1})
    await client.post(
        "/api/v1/auth/login", json={"identifier": "g5_auditor", "password": "Gate5Pass!2026"}
    )

    r_verify = await client.get("/api/v1/audit/verify-chain")
    assert r_verify.status_code == 200
    assert r_verify.json()["valid"] is True
    assert r_verify.json()["checked_count"] >= 3

    # Tamper with an audit event in SQLite test DB -> verify-chain detects corruption
    evt = (await db_session.execute(select(AuditEvent))).scalars().first()
    assert evt is not None
    evt.action = "tampered.action"
    await db_session.commit()

    r_tampered = await client.get("/api/v1/audit/verify-chain")
    assert r_tampered.status_code == 200
    assert r_tampered.json()["valid"] is False
    assert r_tampered.json()["first_broken_event_id"] == str(evt.id)


@pytest.mark.asyncio
async def test_rate_limiter_enforces_429(
    test_settings: Settings, db_engine: AsyncEngine
) -> None:
    app = create_app(test_settings, engine=db_engine)
    # Attach strict 3-req rate limit to verify 429 behavior deterministically
    app.add_middleware(RateLimitMiddleware, max_requests=3, window_seconds=60)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        for _ in range(3):
            r = await ac.get("/api/v1/auth/me")
            assert r.status_code == 401
        r_limited = await ac.get("/api/v1/auth/me")
        assert r_limited.status_code == 429
        assert r_limited.json()["error"]["code"] == "RATE_LIMITED"
