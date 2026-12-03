import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.domain.enums import DoctorAvailability, QueueStatus, RoleCode
from app.models import (
    ConsultationRoom,
    Department,
    Doctor,
    Hospital,
    Role,
    User,
    UserRole,
)


async def _seed_gate4(db: AsyncSession) -> dict[str, object]:
    roles: dict[RoleCode, Role] = {}
    for rc in RoleCode:
        r = Role(code=rc.value, name=rc.value)
        db.add(r)
        roles[rc] = r

    hosp = Hospital(code="G4-HOSP", name="Gate 4 Fictional Hospital")
    db.add(hosp)
    await db.flush()

    dept = Department(hospital_id=hosp.id, code="GM", name="General", token_prefix="GM")
    r1 = ConsultationRoom(hospital_id=hosp.id, room_number="Room 01", name="Room 01")
    r2 = ConsultationRoom(hospital_id=hosp.id, room_number="Room 02", name="Room 02")
    db.add_all([dept, r1, r2])
    await db.flush()

    doc1 = Doctor(
        hospital_id=hosp.id,
        department_id=dept.id,
        default_room_id=r1.id,
        doctor_code="D1",
        full_name="Dr. Alpha",
        token_prefix="GM",
    )
    doc2 = Doctor(
        hospital_id=hosp.id,
        department_id=dept.id,
        default_room_id=r2.id,
        doctor_code="D2",
        full_name="Dr. Beta",
        token_prefix="GB",
    )
    db.add_all([doc1, doc2])

    pw = hash_password("Gate4Pass!2026")
    for username, role in [
        ("g4_admin", RoleCode.HOSPITAL_ADMIN),
        ("g4_nurse", RoleCode.NURSE),
        ("g4_reception", RoleCode.RECEPTIONIST),
        ("g4_doctor", RoleCode.DOCTOR),
        ("g4_auditor", RoleCode.AUDITOR),
    ]:
        u = User(
            hospital_id=hosp.id,
            username=username,
            email=f"{username}@test.local",
            full_name=username,
            password_hash=pw,
        )
        db.add(u)
        await db.flush()
        db.add(UserRole(user_id=u.id, role_id=roles[role].id))

    await db.commit()
    return {"doc1": doc1, "doc2": doc2, "r1": r1}


async def _login(client: AsyncClient, username: str) -> dict[str, str]:
    r = await client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": "Gate4Pass!2026"}
    )
    assert r.status_code == 200
    return {"X-CSRF-Token": str(r.json()["csrf_token"])}


@pytest.mark.asyncio
async def test_gate4_role_matrix_priority_transfer_availability_reports_and_alerts(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    ctx = await _seed_gate4(db_session)
    doc1: Doctor = ctx["doc1"]  # type: ignore[assignment]
    doc2: Doctor = ctx["doc2"]  # type: ignore[assignment]

    # Reception registers patient and checks in
    h_rec = await _login(client, "g4_reception")
    p = (
        await client.post(
            "/api/v1/patients", headers=h_rec, json={"full_name": "Fictional Ops Patient"}
        )
    ).json()
    appt = (
        await client.post(
            "/api/v1/appointments",
            headers=h_rec,
            json={
                "patient_id": p["id"],
                "doctor_id": str(doc1.id),
                "appointment_type": "WALK_IN",
                "check_in_immediately": True,
            },
        )
    ).json()
    entry_id = appt["queue_entry_id"]

    # Receptionist CANNOT override clinical priority (403)
    r_forbid_prio = await client.post(
        f"/api/v1/queue-entries/{entry_id}/priority",
        headers=h_rec,
        json={"priority_level": 5, "reason": "Attempted override"},
    )
    assert r_forbid_prio.status_code == 403

    # Nurse CAN override priority with mandatory reason
    h_nurse = await _login(client, "g4_nurse")
    r_prio = await client.post(
        f"/api/v1/queue-entries/{entry_id}/priority",
        headers=h_nurse,
        json={"priority_level": 5, "reason": "Elderly patient assistance"},
    )
    assert r_prio.status_code == 200
    assert r_prio.json()["priority_level"] == 5
    original_checkin = r_prio.json()["checked_in_at"]

    # Hold -> Requeue
    r_hold = await client.post(
        f"/api/v1/queue-entries/{entry_id}/hold",
        headers=h_nurse,
        json={"reason": "Lab slip pending"},
    )
    assert r_hold.status_code == 200
    assert r_hold.json()["status"] == QueueStatus.ON_HOLD.value

    r_req = await client.post(
        f"/api/v1/queue-entries/{entry_id}/requeue", headers=h_nurse, json={}
    )
    assert r_req.status_code == 200
    assert r_req.json()["status"] == QueueStatus.WAITING.value

    # Doctor 1 goes ON_BREAK -> call-next blocked 409 + operational alert raised
    h_doc = await _login(client, "g4_doctor")
    r_break = await client.patch(
        f"/api/v1/doctors/{doc1.id}/availability",
        headers=h_doc,
        json={"availability_status": DoctorAvailability.ON_BREAK.value},
    )
    assert r_break.status_code == 200
    assert (
        await client.post(f"/api/v1/queues/{doc1.id}/call-next", headers=h_doc, json={})
    ).status_code == 409

    r_alerts = await client.get("/api/v1/alerts")
    assert r_alerts.status_code == 200
    alert_cats = [a["category"] for a in r_alerts.json()]
    assert "DOCTOR_UNAVAILABLE_WITH_WAITING" in alert_cats
    alert_key = r_alerts.json()[0]["alert_key"]

    # Switch back to Nurse session to transfer patient & resolve alert
    h_nurse = await _login(client, "g4_nurse")

    # Transfer patient from doc1 -> doc2 preserves exact original checked_in_at
    r_xfer = await client.post(
        f"/api/v1/queue-entries/{entry_id}/transfer",
        headers=h_nurse,
        json={"target_doctor_id": str(doc2.id), "reason": "Dr. Alpha on break"},
    )
    assert r_xfer.status_code == 200
    assert r_xfer.json()["doctor_id"] == str(doc2.id)
    assert r_xfer.json()["checked_in_at"] == original_checkin

    # Resolve alert (audited)
    r_res = await client.post(
        f"/api/v1/alerts/{alert_key}/resolve",
        headers=h_nurse,
        json={"resolution_note": "Transferred waiting patients to Dr. Beta"},
    )
    assert r_res.status_code == 200
    assert r_res.json()["status"] == "RESOLVED"

    # Auditor can read reports (200), cannot export CSV (403)
    await _login(client, "g4_auditor")
    r_rep = await client.get("/api/v1/reports/summary")
    assert r_rep.status_code == 200
    assert r_rep.json()["total_appointments"] == 1
    assert r_rep.json()["waiting_count"] == 1
    assert (await client.get("/api/v1/reports/export.csv")).status_code == 403

    # Admin CAN export CSV report
    await _login(client, "g4_admin")
    r_csv = await client.get("/api/v1/reports/export.csv")
    assert r_csv.status_code == 200
    assert "total_appointments,1" in r_csv.text
