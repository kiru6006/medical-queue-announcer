"""Real PostgreSQL 16 concurrency tests for Gate 2.

Verifies:
1. N parallel walk-in check-ins generate N unique sequential tokens with zero duplicates.
2. Simultaneous call-next requests into the same room produce exactly 1 winner.
"""

import asyncio
import os

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.database import build_engine, build_session_factory
from app.core.security import hash_password
from app.domain.enums import RoleCode
from app.main import create_app
from app.models import (
    Base,
    ConsultationRoom,
    Department,
    Doctor,
    Hospital,
    Patient,
    Role,
    User,
    UserRole,
)


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_concurrent_token_generation_and_simultaneous_call_real_postgres() -> None:
    pg_url = os.environ.get("TEST_DATABASE_URL", "")
    if not pg_url.startswith("postgresql"):
        pytest.skip("Requires real PostgreSQL 16 via TEST_DATABASE_URL")

    settings = Settings(
        app_env="test",
        database_url=pg_url,
        cookie_secure=False,
        secret_key="pg-concurrency-test-secret-key-min-32-bytes",
    )
    engine = build_engine(pg_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    factory = build_session_factory(engine)
    async with factory() as session:
        roles: dict[RoleCode, Role] = {}
        for rc in RoleCode:
            r = Role(code=rc.value, name=rc.value)
            session.add(r)
            roles[rc] = r
        hosp = Hospital(code="PG-CONC", name="PG Concurrency Clinic")
        session.add(hosp)
        await session.flush()

        dept = Department(hospital_id=hosp.id, code="GM", name="General", token_prefix="GM")
        room = ConsultationRoom(hospital_id=hosp.id, room_number="R-01", name="Room 1")
        session.add_all([dept, room])
        await session.flush()

        doc = Doctor(
            hospital_id=hosp.id,
            department_id=dept.id,
            default_room_id=room.id,
            doctor_code="D-PG",
            full_name="Dr. Concurrency",
            token_prefix="GM",
        )
        session.add(doc)

        user = User(
            hospital_id=hosp.id,
            username="pg_admin",
            email="pg_admin@test.local",
            full_name="PG Admin",
            password_hash=hash_password("PgPass!2026"),
        )
        session.add(user)
        await session.flush()
        session.add(UserRole(user_id=user.id, role_id=roles[RoleCode.HOSPITAL_ADMIN].id))

        patients: list[Patient] = []
        for idx in range(10):
            p = Patient(
                hospital_id=hosp.id,
                patient_code=f"PG-P{idx:02d}",
                full_name=f"Fictional Parallel {idx:02d}",
            )
            session.add(p)
            patients.append(p)
        await session.commit()
        doctor_id = str(doc.id)
        room_id = str(room.id)
        patient_ids = [str(p.id) for p in patients]

    app = create_app(settings, engine=engine)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        r_login = await client.post(
            "/api/v1/auth/login", json={"identifier": "pg_admin", "password": "PgPass!2026"}
        )
        assert r_login.status_code == 200
        headers = {"X-CSRF-Token": r_login.json()["csrf_token"]}

        # 1. 10 parallel walk-in check-ins -> 10 unique tokens, zero duplicates
        checkin_tasks = [
            client.post(
                "/api/v1/appointments",
                headers=headers,
                json={
                    "patient_id": pid,
                    "doctor_id": doctor_id,
                    "appointment_type": "WALK_IN",
                    "check_in_immediately": True,
                },
            )
            for pid in patient_ids
        ]
        responses = await asyncio.gather(*checkin_tasks)
        assert all(r.status_code == 201 for r in responses)
        tokens = [r.json()["token_number"] for r in responses]
        assert len(set(tokens)) == 10

        # 2. 5 simultaneous call-next into same room -> exactly 1 winner (200)
        call_tasks = [
            client.post(
                f"/api/v1/queues/{doctor_id}/call-next",
                headers=headers,
                json={"room_id": room_id},
            )
            for _ in range(5)
        ]
        call_res = await asyncio.gather(*call_tasks)
        statuses = [r.status_code for r in call_res]
        assert statuses.count(200) == 1
        assert statuses.count(409) == 4

    await engine.dispose()
