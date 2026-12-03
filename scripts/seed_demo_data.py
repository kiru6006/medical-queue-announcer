"""Seed fictional demonstration data for local development only.

Never runs in production or when DEMO_SEED_ENABLED is false.
All patient and staff names are strictly fictional (zero PHI).
"""

import asyncio
import sys
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import build_engine, build_session_factory
from app.core.security import hash_password
from app.domain.enums import AppointmentType, RoleCode
from app.models import (
    Appointment,
    AudioZone,
    ConsultationRoom,
    Department,
    DisplayDevice,
    Doctor,
    Hospital,
    Patient,
    Role,
    User,
    UserRole,
    WaitingArea,
)

DEMO_PASSWORD = "DemoPass!2026"

DEMO_ACCOUNTS: list[tuple[str, str, str, RoleCode]] = [
    ("superadmin", "superadmin@demo.medicall.local", "Demo Super Admin", RoleCode.SUPER_ADMIN),
    ("hospitaladmin", "admin@demo.medicall.local", "Demo Hospital Admin", RoleCode.HOSPITAL_ADMIN),
    ("reception", "reception@demo.medicall.local", "Demo Receptionist", RoleCode.RECEPTIONIST),
    ("dr.anand", "dr.anand@demo.medicall.local", "Dr. Anand Demo", RoleCode.DOCTOR),
    ("nurse.meera", "nurse@demo.medicall.local", "Nurse Meera Demo", RoleCode.NURSE),
    ("operator", "operator@demo.medicall.local", "Queue Operator Demo", RoleCode.QUEUE_OPERATOR),
    ("auditor", "auditor@demo.medicall.local", "Auditor Demo", RoleCode.AUDITOR),
]

DEPARTMENTS = [
    ("GM", "General Medicine", "GM"),
    ("CD", "Cardiology", "CD"),
    ("DT", "Dermatology", "DT"),
]

DOCTORS = [
    ("DOC-01", "Dr. Anand Demo", "General Medicine", "GM", 0),
    ("DOC-02", "Dr. Kavya Demo", "General Medicine", "GM", 0),
    ("DOC-03", "Dr. Priya Demo", "Cardiology", "CD", 1),
    ("DOC-04", "Dr. Karthik Demo", "Cardiology", "CD", 1),
    ("DOC-05", "Dr. Kumar Demo", "Dermatology", "DT", 2),
]

LANGUAGES = ["en-IN", "ta-IN", "kn-IN", "hi-IN", "te-IN", "ml-IN"]


async def seed() -> None:
    settings = get_settings()
    if settings.is_production or not settings.demo_seed_enabled:
        raise RuntimeError("Demo seeding is disabled in production or DEMO_SEED_ENABLED=false")

    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)

    async with session_factory() as session:
        existing = await session.execute(select(Hospital).where(Hospital.code == "DEMO-HOSP-01"))
        if existing.scalar_one_or_none() is not None:
            print("Demo hospital DEMO-HOSP-01 already seeded; skipping.")
            await engine.dispose()
            return

        role_map: dict[RoleCode, Role] = {}
        for rc in RoleCode:
            r_res = await session.execute(select(Role).where(Role.code == rc.value))
            role_obj = r_res.scalar_one_or_none()
            if role_obj is None:
                role_obj = Role(code=rc.value, name=rc.value.replace("_", " ").title())
                session.add(role_obj)
            role_map[rc] = role_obj
        await session.flush()

        hospital = Hospital(
            code="DEMO-HOSP-01",
            name="Medicall Demo Outpatient Clinic (Fictional)",
            timezone="Asia/Kolkata",
        )
        session.add(hospital)
        await session.flush()

        depts: list[Department] = []
        areas: list[WaitingArea] = []
        zones: list[AudioZone] = []
        for idx, (code, name, prefix) in enumerate(DEPARTMENTS, start=1):
            dept = Department(
                hospital_id=hospital.id, code=code, name=name, token_prefix=prefix
            )
            session.add(dept)
            await session.flush()
            depts.append(dept)

            area = WaitingArea(
                hospital_id=hospital.id,
                department_id=dept.id,
                code=f"WA-0{idx}",
                name=f"Waiting Area {idx} ({name})",
            )
            session.add(area)
            await session.flush()
            areas.append(area)

            zone = AudioZone(
                hospital_id=hospital.id,
                waiting_area_id=area.id,
                code=f"AZ-0{idx}",
                name=f"Audio Zone {idx} ({name})",
            )
            session.add(zone)
            await session.flush()
            zones.append(zone)

            display = DisplayDevice(
                hospital_id=hospital.id,
                department_id=dept.id,
                waiting_area_id=area.id,
                audio_zone_id=zone.id,
                display_code=f"TV-0{idx}",
                name=f"Waiting TV {idx} ({name})",
                is_primary_audio=True,
            )
            session.add(display)

        rooms: list[ConsultationRoom] = []
        for idx in range(1, 6):
            dept_idx = 0 if idx <= 2 else (1 if idx <= 4 else 2)
            room = ConsultationRoom(
                hospital_id=hospital.id,
                department_id=depts[dept_idx].id,
                waiting_area_id=areas[dept_idx].id,
                audio_zone_id=zones[dept_idx].id,
                room_number=f"Room 0{idx}",
                name=f"Consultation Room 0{idx}",
            )
            session.add(room)
            rooms.append(room)
        await session.flush()

        pw_hash = hash_password(DEMO_PASSWORD)
        doctor_user_id = None
        for username, email, full_name, role_code in DEMO_ACCOUNTS:
            user = User(
                hospital_id=hospital.id,
                username=username,
                email=email,
                full_name=full_name,
                password_hash=pw_hash,
            )
            session.add(user)
            await session.flush()
            session.add(UserRole(user_id=user.id, role_id=role_map[role_code].id))
            if username == "dr.anand":
                doctor_user_id = user.id

        doctors: list[Doctor] = []
        for idx, (doc_code, full_name, spec, prefix, dept_idx) in enumerate(DOCTORS):
            doc = Doctor(
                hospital_id=hospital.id,
                department_id=depts[dept_idx].id,
                user_id=doctor_user_id if idx == 0 else None,
                default_room_id=rooms[idx].id,
                doctor_code=doc_code,
                full_name=full_name,
                specialization=spec,
                token_prefix=prefix,
            )
            session.add(doc)
            doctors.append(doc)
        await session.flush()

        today = date.today()
        for idx in range(1, 51):
            patient = Patient(
                hospital_id=hospital.id,
                patient_code=f"PT{10000 + idx}",
                full_name=f"Fictional Patient {idx:02d}",
                preferred_display_name=f"Patient {idx:02d}",
                age=20 + (idx % 55),
                gender="F" if idx % 2 == 0 else "M",
                preferred_language=LANGUAGES[idx % len(LANGUAGES)],
                name_announcement_opt_in=False,
            )
            session.add(patient)
            await session.flush()

            doc = doctors[(idx - 1) % len(doctors)]
            appt = Appointment(
                hospital_id=hospital.id,
                patient_id=patient.id,
                doctor_id=doc.id,
                department_id=doc.department_id,
                room_id=doc.default_room_id,
                appointment_code=f"APT{today.strftime('%Y%m%d')}{idx:04d}",
                appointment_type=(
                    AppointmentType.WALK_IN.value
                    if idx % 5 == 0
                    else AppointmentType.SCHEDULED.value
                ),
                service_date=today,
                scheduled_time=time(hour=9 + (idx // 10), minute=(idx % 6) * 10),
            )
            session.add(appt)

        await session.commit()
        print("Seeded fictional demo data successfully for DEMO-HOSP-01.")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
