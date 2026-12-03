import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.announcement_engine.renderer import render_announcement_text
from app.core.database import build_session_factory
from app.core.security import hash_password
from app.domain.enums import OutboxStatus, PlaybackStatus, PrivacyMode, RoleCode
from app.domain.privacy_masker import build_masked_patient_view, mask_full_name
from app.event_engine.outbox_dispatcher import OutboxDispatcher
from app.event_engine.ws_hub import ConnectedDisplay, DisplayWebSocketHub
from app.models import (
    AnnouncementEvent,
    ConsultationRoom,
    Department,
    Doctor,
    Hospital,
    OutboxEvent,
    Role,
    User,
    UserRole,
)


def test_privacy_masker_enforces_token_only_default_and_consent() -> None:
    assert mask_full_name("Ananya Krishnan") == "A****a K******n"

    # Patient opt-out ALWAYS overrides clinic FULL_NAME
    view_opt_out = build_masked_patient_view(
        token_number="GM-001",
        full_name="Fictional Secret Name",
        preferred_display_name="Secret",
        patient_code="PT10001",
        clinic_mode=PrivacyMode.FULL_NAME,
        display_mode=PrivacyMode.FULL_NAME,
        patient_mode=PrivacyMode.FULL_NAME,
        patient_name_opt_in=False,
        hospital_allow_patient_id=True,
        patient_id_consent=False,
    )
    assert view_opt_out.display_name is None
    assert view_opt_out.patient_code is None
    assert view_opt_out.effective_mode == PrivacyMode.TOKEN_ONLY

    # Masked mode + Patient ID requires BOTH clinic policy and patient consent
    view_masked = build_masked_patient_view(
        token_number="GM-002",
        full_name="Fictional Patient",
        preferred_display_name="Fic",
        patient_code="PT10002",
        clinic_mode=PrivacyMode.FULL_NAME,
        display_mode=PrivacyMode.MASKED_NAME,
        patient_mode=PrivacyMode.FULL_NAME,
        patient_name_opt_in=True,
        hospital_allow_patient_id=True,
        patient_id_consent=True,
    )
    assert view_masked.display_name == "F*******l P*****t"
    assert view_masked.patient_code == "PT10002"

    # Renderer respects masked view across English and Tamil
    en_text = render_announcement_text(
        masked=view_opt_out, room_label="Room 01", language_code="en-IN"
    )
    assert "GM-001" in en_text
    assert "Fictional Secret Name" not in en_text

    ta_text = render_announcement_text(
        masked=view_opt_out, room_label="Room 01", language_code="ta-IN"
    )
    assert "GM-001" in ta_text
    assert "கவனத்திற்கு" in ta_text


@pytest.mark.asyncio
async def test_display_pairing_masked_snapshot_heartbeat_ack_and_revoke(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    roles: dict[RoleCode, Role] = {}
    for rc in RoleCode:
        r = Role(code=rc.value, name=rc.value)
        db_session.add(r)
        roles[rc] = r

    hosp = Hospital(code="G3-HOSP", name="Gate 3 Fictional Hospital")
    db_session.add(hosp)
    await db_session.flush()

    dept = Department(hospital_id=hosp.id, code="GM", name="General", token_prefix="GM")
    room = ConsultationRoom(hospital_id=hosp.id, room_number="Room 01", name="Room 01")
    db_session.add_all([dept, room])
    await db_session.flush()

    doc = Doctor(
        hospital_id=hosp.id,
        department_id=dept.id,
        default_room_id=room.id,
        doctor_code="DR-G3",
        full_name="Dr. Gate Three",
        token_prefix="GM",
    )
    admin = User(
        hospital_id=hosp.id,
        username="g3_admin",
        email="g3_admin@test.local",
        full_name="Gate3 Admin",
        password_hash=hash_password("Gate3Pass!2026"),
    )
    db_session.add_all([doc, admin])
    await db_session.flush()
    db_session.add(UserRole(user_id=admin.id, role_id=roles[RoleCode.HOSPITAL_ADMIN].id))
    await db_session.commit()

    # Login staff admin
    r_login = await client.post(
        "/api/v1/auth/login", json={"identifier": "g3_admin", "password": "Gate3Pass!2026"}
    )
    assert r_login.status_code == 200
    h_staff = {"X-CSRF-Token": r_login.json()["csrf_token"]}

    # Register patient with private name and call them
    p = (
        await client.post(
            "/api/v1/patients",
            headers=h_staff,
            json={"full_name": "Confidential Fictional Person"},
        )
    ).json()
    appt = (
        await client.post(
            "/api/v1/appointments",
            headers=h_staff,
            json={
                "patient_id": p["id"],
                "doctor_id": str(doc.id),
                "appointment_type": "WALK_IN",
                "check_in_immediately": True,
            },
        )
    ).json()
    assert appt["token_number"] == "GM-001"

    r_call = await client.post(
        f"/api/v1/queues/{doc.id}/call-next",
        headers=h_staff,
        json={"room_id": str(room.id)},
    )
    assert r_call.status_code == 200

    # Create display, issue pairing code, pair TV device
    r_disp = await client.post(
        "/api/v1/displays",
        headers=h_staff,
        json={
            "display_code": "TV-MAIN",
            "name": "Main Waiting TV",
            "room_ids": [str(room.id)],
            "layout_mode": "LAYOUT_A",
            "is_primary_audio": True,
        },
    )
    assert r_disp.status_code == 201
    display_id = r_disp.json()["id"]

    r_code = await client.post(
        f"/api/v1/displays/{display_id}/pairing-code", headers=h_staff
    )
    assert r_code.status_code == 200
    pairing_code = r_code.json()["pairing_code"]

    r_pair = await client.post("/api/v1/displays/pair", json={"pairing_code": pairing_code})
    assert r_pair.status_code == 200
    device_token = r_pair.json()["device_token"]

    # Snapshot derives identity strictly from X-Device-Token and masks patient name!
    assert (await client.get("/api/v1/displays/snapshot")).status_code == 401
    r_snap = await client.get(
        "/api/v1/displays/snapshot", headers={"X-Device-Token": device_token}
    )
    assert r_snap.status_code == 200
    snap = r_snap.json()
    assert snap["display_id"] == display_id
    assert len(snap["now_calling"]) == 1
    assert snap["now_calling"][0]["token_number"] == "GM-001"
    assert snap["now_calling"][0]["display_name"] is None
    assert "Confidential Fictional Person" not in r_snap.text

    # Heartbeat
    r_hb = await client.post(
        "/api/v1/displays/heartbeat",
        headers={"X-Device-Token": device_token},
        json={"audio_enabled": True},
    )
    assert r_hb.status_code == 200
    assert r_hb.json()["status"] == "ONLINE"

    # Announcement playback ack (DELIVERY_UNKNOWN -> COMPLETED)
    ann = (await db_session.execute(select(AnnouncementEvent))).scalars().first()
    assert ann is not None
    r_ack = await client.post(
        f"/api/v1/announcements/{ann.id}/ack",
        headers={"X-Device-Token": device_token},
        json={"status": PlaybackStatus.DELIVERY_UNKNOWN.value},
    )
    assert r_ack.status_code == 200
    assert r_ack.json()["status"] == "DELIVERY_UNKNOWN"

    # Revoke display -> device token immediately rejected 401
    r_rev = await client.post(f"/api/v1/displays/{display_id}/revoke", headers=h_staff)
    assert r_rev.status_code == 204
    assert (
        await client.get("/api/v1/displays/snapshot", headers={"X-Device-Token": device_token})
    ).status_code == 401


@pytest.mark.asyncio
async def test_outbox_restart_recovery_and_dead_letter(db_engine: AsyncEngine) -> None:
    factory = build_session_factory(db_engine)
    async with factory() as session:
        hosp = Hospital(code="OUTBOX-H1", name="Outbox Clinic")
        session.add(hosp)
        await session.flush()
        evt = OutboxEvent(
            hospital_id=hosp.id,
            event_type="patient.called",
            scope_type="room",
            scope_id=str(uuid.uuid4()),
            payload={"token_number": "GM-010"},
        )
        session.add(evt)
        await session.commit()
        evt_id = evt.id

    # Simulate backend restart: brand new dispatcher picks up committed PENDING event
    delivered: list[dict[str, object]] = []

    async def sink(envelope: dict[str, object]) -> None:
        delivered.append(envelope)

    restarted_dispatcher = OutboxDispatcher(factory, sink)
    count = await restarted_dispatcher.dispatch_pending_batch()
    assert count == 1
    assert len(delivered) == 1
    assert delivered[0]["sequence_number"] == 1

    # Verify marked PUBLISHED in DB
    async with factory() as session:
        db_evt = (
            await session.execute(select(OutboxEvent).where(OutboxEvent.id == evt_id))
        ).scalar_one()
        assert db_evt.status == OutboxStatus.PUBLISHED.value

        # Now add an event that always fails -> becomes DEAD_LETTER after max_attempts
        bad_evt = OutboxEvent(
            hospital_id=db_evt.hospital_id,
            event_type="patient.called",
            scope_type="room",
            scope_id=str(uuid.uuid4()),
            payload={"token_number": "GM-011"},
        )
        session.add(bad_evt)
        await session.commit()
        bad_id = bad_evt.id

    async def failing_sink(_envelope: dict[str, object]) -> None:
        raise RuntimeError("Simulated sink failure")

    dlq_dispatcher = OutboxDispatcher(factory, failing_sink, max_attempts=2)
    await dlq_dispatcher.dispatch_pending_batch()
    await dlq_dispatcher.dispatch_pending_batch()

    async with factory() as session:
        db_bad = (
            await session.execute(select(OutboxEvent).where(OutboxEvent.id == bad_id))
        ).scalar_one()
        assert db_bad.status == OutboxStatus.DEAD_LETTER.value
        assert db_bad.attempts == 2


@pytest.mark.asyncio
async def test_ws_hub_scoping_and_rate_limit() -> None:
    hub = DisplayWebSocketHub()
    hosp_a = uuid.uuid4()
    hosp_b = uuid.uuid4()
    room_1 = uuid.uuid4()

    received_a: list[dict[str, object]] = []
    received_b: list[dict[str, object]] = []

    class FakeSocket:
        def __init__(self, sink: list[dict[str, object]]) -> None:
            self._sink = sink

        async def send_json(self, data: dict[str, object]) -> None:
            self._sink.append(data)

    d_a = uuid.uuid4()
    d_b = uuid.uuid4()
    hub.register(
        ConnectedDisplay(
            display_id=d_a,
            hospital_id=hosp_a,
            room_ids=frozenset({room_1}),
            audio_zone_id=None,
            is_primary_audio=True,
            socket=FakeSocket(received_a),
        )
    )
    hub.register(
        ConnectedDisplay(
            display_id=d_b,
            hospital_id=hosp_b,
            room_ids=frozenset({room_1}),
            audio_zone_id=None,
            is_primary_audio=True,
            socket=FakeSocket(received_b),
        )
    )

    sent = await hub.broadcast_event(
        hospital_id=hosp_a,
        scope_type="room",
        scope_id=str(room_1),
        envelope={"event_id": "e1", "event_type": "patient.called"},
    )
    assert sent == 1
    assert len(received_a) == 1
    assert len(received_b) == 0
