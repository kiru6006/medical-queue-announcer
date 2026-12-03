import io

import pytest
from httpx import AsyncClient
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.domain.enums import QueueStatus, RoleCode
from app.models import (
    AuditEvent,
    ConsultationRoom,
    Department,
    Doctor,
    Hospital,
    Role,
    User,
    UserRole,
)


async def _seed_clinic_context(db: AsyncSession) -> dict[str, object]:
    roles: dict[RoleCode, Role] = {}
    for rc in RoleCode:
        r = Role(code=rc.value, name=rc.value)
        db.add(r)
        roles[rc] = r

    hosp = Hospital(code="G2-HOSP", name="Gate 2 Fictional Clinic")
    db.add(hosp)
    await db.flush()

    dept = Department(hospital_id=hosp.id, code="GM", name="General Medicine", token_prefix="GM")
    room = ConsultationRoom(hospital_id=hosp.id, room_number="Room 01", name="Room 01")
    db.add_all([dept, room])
    await db.flush()

    doc = Doctor(
        hospital_id=hosp.id,
        department_id=dept.id,
        default_room_id=room.id,
        doctor_code="DR-01",
        full_name="Dr. Gate Two",
        token_prefix="GM",
    )
    db.add(doc)

    pw = hash_password("Gate2Pass!2026")
    admin_u = User(
        hospital_id=hosp.id,
        username="g2_admin",
        email="g2_admin@test.local",
        full_name="Gate2 Admin",
        password_hash=pw,
    )
    doc_u = User(
        hospital_id=hosp.id,
        username="g2_doctor",
        email="g2_doctor@test.local",
        full_name="Dr. Gate Two",
        password_hash=pw,
    )
    db.add_all([admin_u, doc_u])
    await db.flush()

    db.add(UserRole(user_id=admin_u.id, role_id=roles[RoleCode.HOSPITAL_ADMIN].id))
    db.add(UserRole(user_id=doc_u.id, role_id=roles[RoleCode.DOCTOR].id))
    await db.commit()
    return {"hospital": hosp, "doctor": doc, "room": room}


async def _login(client: AsyncClient, username: str) -> str:
    r = await client.post(
        "/api/v1/auth/login", json={"identifier": username, "password": "Gate2Pass!2026"}
    )
    assert r.status_code == 200
    return str(r.json()["csrf_token"])


@pytest.mark.asyncio
async def test_patient_registration_xlsx_import_and_csv_export_safety(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _seed_clinic_context(db_session)
    csrf = await _login(client, "g2_admin")
    headers = {"X-CSRF-Token": csrf}

    # Register patient with formula-like name to test export sanitization
    r_p1 = await client.post(
        "/api/v1/patients",
        headers={**headers, "Idempotency-Key": "reg-p1"},
        json={"patient_code": "PT-001", "full_name": "=CMD|' /C calc'!A0", "age": 35},
    )
    assert r_p1.status_code == 201
    p1_id = r_p1.json()["id"]

    # Idempotent retry returns same patient without duplicate error
    r_p1_retry = await client.post(
        "/api/v1/patients",
        headers={**headers, "Idempotency-Key": "reg-p1"},
        json={"patient_code": "PT-001", "full_name": "=CMD|' /C calc'!A0", "age": 35},
    )
    assert r_p1_retry.status_code == 201
    assert r_p1_retry.json()["id"] == p1_id

    # Same Idempotency-Key with different payload -> 409 conflict
    r_p1_conflict = await client.post(
        "/api/v1/patients",
        headers={**headers, "Idempotency-Key": "reg-p1"},
        json={"patient_code": "PT-999", "full_name": "Different Person", "age": 40},
    )
    assert r_p1_conflict.status_code == 409
    assert r_p1_conflict.json()["error"]["code"] == "IDEMPOTENCY_KEY_CONFLICT"

    # XLSX import preview: 1 valid, 1 duplicate (PT-001), 1 invalid (short name)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["patient_code", "full_name", "age", "gender", "preferred_language"])
    ws.append(["PT-002", "Fictional Import Valid", 42, "F", "ta-IN"])
    ws.append(["PT-001", "Attempted Overwrite", 50, "M", "en-IN"])
    ws.append(["PT-003", "X", 25, "M", "en-IN"])
    buf = io.BytesIO()
    wb.save(buf)

    r_prev = await client.post(
        "/api/v1/patients/import/preview",
        headers=headers,
        files={
            "file": (
                "patients.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()
    assert prev["valid_count"] == 1
    assert prev["duplicate_count"] == 1
    assert prev["invalid_count"] == 1

    # Confirm import skips existing PT-001 without silent overwrite
    r_conf = await client.post(
        "/api/v1/patients/import/confirm",
        headers=headers,
        json={
            "rows": [
                {"patient_code": "PT-002", "full_name": "Fictional Import Valid", "age": 42},
                {"patient_code": "PT-001", "full_name": "Attempted Overwrite", "age": 50},
            ]
        },
    )
    assert r_conf.status_code == 200
    assert r_conf.json()["inserted_count"] == 1
    assert r_conf.json()["skipped_duplicate_count"] == 1

    # Export CSV neutralizes formula injection
    r_exp = await client.get("/api/v1/patients/export.csv")
    assert r_exp.status_code == 200
    assert "'=CMD|' /C calc'!A0" in r_exp.text


@pytest.mark.asyncio
async def test_core_queue_lifecycle_recall_undo_and_illegal_transition_audit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    ctx = await _seed_clinic_context(db_session)
    doctor: Doctor = ctx["doctor"]  # type: ignore[assignment]
    room: ConsultationRoom = ctx["room"]  # type: ignore[assignment]

    # Reception/Admin registers 2 patients and checks them in
    csrf_admin = await _login(client, "g2_admin")
    h_admin = {"X-CSRF-Token": csrf_admin}

    p1 = (
        await client.post(
            "/api/v1/patients", headers=h_admin, json={"full_name": "Fictional Queue One"}
        )
    ).json()
    p2 = (
        await client.post(
            "/api/v1/patients", headers=h_admin, json={"full_name": "Fictional Queue Two"}
        )
    ).json()

    a1 = (
        await client.post(
            "/api/v1/appointments",
            headers={**h_admin, "Idempotency-Key": "walkin-1"},
            json={
                "patient_id": p1["id"],
                "doctor_id": str(doctor.id),
                "appointment_type": "WALK_IN",
                "check_in_immediately": True,
            },
        )
    ).json()
    a2 = (
        await client.post(
            "/api/v1/appointments",
            headers=h_admin,
            json={
                "patient_id": p2["id"],
                "doctor_id": str(doctor.id),
                "appointment_type": "WALK_IN",
                "check_in_immediately": True,
            },
        )
    ).json()

    assert a1["token_number"] == "GM-001"
    assert a2["token_number"] == "GM-002"
    entry1_id = a1["queue_entry_id"]
    entry2_id = a2["queue_entry_id"]

    # Switch to Doctor account for consultation actions
    csrf_doc = await _login(client, "g2_doctor")
    h_doc = {"X-CSRF-Token": csrf_doc}

    # Illegal transition: WAITING -> COMPLETED returns 409 and writes AuditEvent
    r_illegal = await client.post(
        f"/api/v1/queue-entries/{entry1_id}/complete", headers=h_doc, json={}
    )
    assert r_illegal.status_code == 409
    assert r_illegal.json()["error"]["code"] == "ILLEGAL_STATE_TRANSITION"

    audits = (
        await db_session.execute(
            select(AuditEvent).where(AuditEvent.action == "queue.transition.illegal")
        )
    ).scalars().all()
    assert len(audits) == 1

    # Call Next calls GM-001
    r_call1 = await client.post(
        f"/api/v1/queues/{doctor.id}/call-next",
        headers={**h_doc, "Idempotency-Key": "call-next-1"},
        json={"room_id": str(room.id)},
    )
    assert r_call1.status_code == 200
    assert r_call1.json()["token_number"] == "GM-001"
    assert r_call1.json()["status"] == QueueStatus.CALLED.value

    # Calling second patient into same occupied room fails 409 ROOM_OCCUPIED
    r_conflict_room = await client.post(
        f"/api/v1/queue-entries/{entry2_id}/call",
        headers=h_doc,
        json={"room_id": str(room.id)},
    )
    assert r_conflict_room.status_code == 409
    assert r_conflict_room.json()["error"]["code"] == "ROOM_OCCUPIED"

    # Recall creates new announcement without changing queue status
    r_recall = await client.post(
        f"/api/v1/queue-entries/{entry1_id}/recall", headers=h_doc
    )
    assert r_recall.status_code == 200
    assert r_recall.json()["queue_entry"]["status"] == QueueStatus.CALLED.value
    assert r_recall.json()["queue_entry"]["recall_count"] == 1
    assert "GM-001" in r_recall.json()["rendered_text"]

    # Undo returns CALLED -> WAITING (audited)
    r_undo = await client.post(
        f"/api/v1/queue-entries/{entry1_id}/undo",
        headers=h_doc,
        json={"reason": "Called prematurely"},
    )
    assert r_undo.status_code == 200
    assert r_undo.json()["status"] == QueueStatus.WAITING.value

    # Re-call GM-001, start consultation, then complete + call_next (auto-calls GM-002)
    assert (
        await client.post(f"/api/v1/queues/{doctor.id}/call-next", headers=h_doc, json={})
    ).status_code == 200
    r_start = await client.post(
        f"/api/v1/queue-entries/{entry1_id}/start", headers=h_doc
    )
    assert r_start.status_code == 200
    assert r_start.json()["status"] == QueueStatus.IN_CONSULTATION.value

    r_complete = await client.post(
        f"/api/v1/queue-entries/{entry1_id}/complete",
        headers=h_doc,
        json={"call_next": True},
    )
    assert r_complete.status_code == 200
    assert r_complete.json()["completed_entry"]["status"] == QueueStatus.COMPLETED.value
    assert r_complete.json()["next_called_entry"]["token_number"] == "GM-002"
    assert r_complete.json()["next_called_entry"]["status"] == QueueStatus.CALLED.value
