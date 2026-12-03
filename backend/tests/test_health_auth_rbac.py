from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.domain.enums import QueueStatus, RoleCode
from app.models import (
    Appointment,
    ConsultationRoom,
    Department,
    Doctor,
    Hospital,
    Patient,
    QueueEntry,
    Role,
    User,
    UserRole,
)


async def _seed_two_hospitals_and_users(db: AsyncSession) -> dict[str, object]:
    roles: dict[RoleCode, Role] = {}
    for rc in RoleCode:
        r = Role(code=rc.value, name=rc.value)
        db.add(r)
        roles[rc] = r

    hosp_a = Hospital(code="HOSP-A", name="Fictional Clinic A")
    hosp_b = Hospital(code="HOSP-B", name="Fictional Clinic B")
    db.add_all([hosp_a, hosp_b])
    await db.flush()

    pw = hash_password("TestPass!2026")

    async def make_user(hosp: Hospital, username: str, role: RoleCode) -> User:
        u = User(
            hospital_id=hosp.id,
            username=username,
            email=f"{username}@test.local",
            full_name=f"User {username}",
            password_hash=pw,
        )
        db.add(u)
        await db.flush()
        db.add(UserRole(user_id=u.id, role_id=roles[role].id))
        return u

    super_admin = await make_user(hosp_a, "super_a", RoleCode.SUPER_ADMIN)
    admin_a = await make_user(hosp_a, "admin_a", RoleCode.HOSPITAL_ADMIN)
    reception_a = await make_user(hosp_a, "reception_a", RoleCode.RECEPTIONIST)
    auditor_a = await make_user(hosp_a, "auditor_a", RoleCode.AUDITOR)
    display_user = await make_user(hosp_a, "display_a", RoleCode.DISPLAY_DEVICE)
    admin_b = await make_user(hosp_b, "admin_b", RoleCode.HOSPITAL_ADMIN)

    await db.commit()
    return {
        "hosp_a": hosp_a,
        "hosp_b": hosp_b,
        "super_admin": super_admin,
        "admin_a": admin_a,
        "reception_a": reception_a,
        "auditor_a": auditor_a,
        "display_user": display_user,
        "admin_b": admin_b,
    }


@pytest.mark.asyncio
async def test_health_endpoints(client: AsyncClient) -> None:
    r_health = await client.get("/healthz")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_ready = await client.get("/readyz")
    assert r_ready.status_code == 200
    assert r_ready.json() == {"status": "ready", "database": "ok"}


@pytest.mark.asyncio
async def test_auth_login_me_csrf_logout_and_lockout(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _seed_two_hospitals_and_users(db_session)

    # Unauthenticated /me rejected
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    # Display device cannot use staff login
    r_disp = await client.post(
        "/api/v1/auth/login", json={"identifier": "display_a", "password": "TestPass!2026"}
    )
    assert r_disp.status_code == 403
    assert r_disp.json()["error"]["code"] == "DISPLAY_SCOPE_FORBIDDEN"

    # Login success
    r_login = await client.post(
        "/api/v1/auth/login", json={"identifier": "admin_a", "password": "TestPass!2026"}
    )
    assert r_login.status_code == 200
    csrf_token = r_login.json()["csrf_token"]
    assert r_login.json()["user"]["username"] == "admin_a"

    # /me succeeds with session cookie
    r_me = await client.get("/api/v1/auth/me")
    assert r_me.status_code == 200
    assert "HOSPITAL_ADMIN" in r_me.json()["roles"]

    # Logout without CSRF fails 403
    assert (await client.post("/api/v1/auth/logout")).status_code == 403

    # Logout with valid CSRF revokes session
    r_out = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert r_out.status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    # Lockout after 5 failed attempts
    for _ in range(5):
        r_bad = await client.post(
            "/api/v1/auth/login", json={"identifier": "reception_a", "password": "WrongPassword!"}
        )
        assert r_bad.status_code == 401

    r_locked = await client.post(
        "/api/v1/auth/login", json={"identifier": "reception_a", "password": "TestPass!2026"}
    )
    assert r_locked.status_code == 423
    assert r_locked.json()["error"]["code"] == "ACCOUNT_LOCKED"


@pytest.mark.asyncio
async def test_rbac_and_clinic_isolation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seeded = await _seed_two_hospitals_and_users(db_session)
    hosp_a: Hospital = seeded["hosp_a"]  # type: ignore[assignment]
    hosp_b: Hospital = seeded["hosp_b"]  # type: ignore[assignment]

    # Receptionist cannot list staff users (missing USERS_READ)
    await client.post(
        "/api/v1/auth/login", json={"identifier": "reception_a", "password": "TestPass!2026"}
    )
    assert (await client.get(f"/api/v1/hospitals/{hosp_a.id}")).status_code == 200
    r_forbid = await client.get(f"/api/v1/hospitals/{hosp_a.id}/users")
    assert r_forbid.status_code == 403
    assert r_forbid.json()["error"]["code"] == "FORBIDDEN"

    # Hospital Admin A can read own users, but CANNOT access Hospital B
    await client.post(
        "/api/v1/auth/login", json={"identifier": "admin_a", "password": "TestPass!2026"}
    )
    r_own_users = await client.get(f"/api/v1/hospitals/{hosp_a.id}/users")
    assert r_own_users.status_code == 200
    assert len(r_own_users.json()) >= 4

    r_list = await client.get("/api/v1/hospitals")
    assert r_list.status_code == 200
    assert [h["id"] for h in r_list.json()] == [str(hosp_a.id)]

    r_cross = await client.get(f"/api/v1/hospitals/{hosp_b.id}")
    assert r_cross.status_code == 403
    assert r_cross.json()["error"]["code"] == "CLINIC_ISOLATION_VIOLATION"

    # Super Admin can view both hospitals
    await client.post(
        "/api/v1/auth/login", json={"identifier": "super_a", "password": "TestPass!2026"}
    )
    r_all = await client.get("/api/v1/hospitals")
    assert r_all.status_code == 200
    assert len(r_all.json()) == 2
    assert (await client.get(f"/api/v1/hospitals/{hosp_b.id}")).status_code == 200


@pytest.mark.asyncio
async def test_db_constraints_unique_token_and_single_active_consultation_per_room(
    db_session: AsyncSession,
) -> None:
    hosp = Hospital(code="CONSTR-H1", name="Constraint Clinic")
    db_session.add(hosp)
    await db_session.flush()

    dept = Department(hospital_id=hosp.id, code="GM", name="General", token_prefix="GM")
    room = ConsultationRoom(hospital_id=hosp.id, room_number="R-01", name="Room 1")
    db_session.add_all([dept, room])
    await db_session.flush()

    doc = Doctor(
        hospital_id=hosp.id,
        department_id=dept.id,
        default_room_id=room.id,
        doctor_code="D1",
        full_name="Dr. Constraint",
    )
    p1 = Patient(hospital_id=hosp.id, patient_code="P1", full_name="Fictional One")
    p2 = Patient(hospital_id=hosp.id, patient_code="P2", full_name="Fictional Two")
    db_session.add_all([doc, p1, p2])
    await db_session.flush()

    today = date.today()
    a1 = Appointment(
        hospital_id=hosp.id,
        patient_id=p1.id,
        doctor_id=doc.id,
        department_id=dept.id,
        room_id=room.id,
        appointment_code="A1",
        service_date=today,
    )
    a2 = Appointment(
        hospital_id=hosp.id,
        patient_id=p2.id,
        doctor_id=doc.id,
        department_id=dept.id,
        room_id=room.id,
        appointment_code="A2",
        service_date=today,
    )
    db_session.add_all([a1, a2])
    await db_session.flush()

    hosp_id = hosp.id
    a2_id = a2.id
    p2_id = p2.id
    doc_id = doc.id
    room_id = room.id

    q1 = QueueEntry(
        hospital_id=hosp_id,
        appointment_id=a1.id,
        patient_id=p1.id,
        doctor_id=doc_id,
        room_id=room_id,
        service_date=today,
        token_number="GM-001",
        token_sequence=1,
        status=QueueStatus.IN_CONSULTATION.value,
    )
    db_session.add(q1)
    await db_session.commit()

    # Duplicate token on same hospital + service_date fails
    q_dup_token = QueueEntry(
        hospital_id=hosp_id,
        appointment_id=a2_id,
        patient_id=p2_id,
        doctor_id=doc_id,
        room_id=None,
        service_date=today,
        token_number="GM-001",
        token_sequence=1,
        status=QueueStatus.WAITING.value,
    )
    db_session.add(q_dup_token)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Second active consultation in same room fails partial unique index
    q_second_active = QueueEntry(
        hospital_id=hosp_id,
        appointment_id=a2_id,
        patient_id=p2_id,
        doctor_id=doc_id,
        room_id=room_id,
        service_date=today,
        token_number="GM-002",
        token_sequence=2,
        status=QueueStatus.CALLED.value,
    )
    db_session.add(q_second_active)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_openapi_schema_exposes_gate1_routes(client: AsyncClient) -> None:
    r = await client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert "/healthz" in paths
    assert "/readyz" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/logout" in paths
    assert "/api/v1/auth/me" in paths
    assert "/api/v1/hospitals" in paths
