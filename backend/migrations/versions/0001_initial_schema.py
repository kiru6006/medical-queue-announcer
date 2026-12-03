"""Initial Medicall Queue schema with constraints and partial unique indexes.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON_COL = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "hospitals",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("default_privacy_mode", sa.String(32), nullable=False, server_default="TOKEN_ONLY"),
        sa.Column("default_announcement_mode", sa.String(32), nullable=False, server_default="TOKEN_ONLY"),
        sa.Column("allow_patient_id_on_display", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "departments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("token_prefix", sa.String(12), nullable=False, server_default="GN"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "code", name="uq_departments_hospital_code"),
    )
    op.create_index("ix_departments_hospital_id", "departments", ["hospital_id"])

    op.create_table(
        "waiting_areas",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "code", name="uq_waiting_areas_hospital_code"),
    )
    op.create_index("ix_waiting_areas_hospital_id", "waiting_areas", ["hospital_id"])

    op.create_table(
        "audio_zones",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("waiting_area_id", sa.Uuid(as_uuid=True), sa.ForeignKey("waiting_areas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("fencing_epoch", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "code", name="uq_audio_zones_hospital_code"),
    )
    op.create_index("ix_audio_zones_hospital_id", "audio_zones", ["hospital_id"])

    op.create_table(
        "consultation_rooms",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("waiting_area_id", sa.Uuid(as_uuid=True), sa.ForeignKey("waiting_areas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("audio_zone_id", sa.Uuid(as_uuid=True), sa.ForeignKey("audio_zones.id", ondelete="SET NULL"), nullable=True),
        sa.Column("room_number", sa.String(32), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "room_number", name="uq_rooms_hospital_number"),
    )
    op.create_index("ix_rooms_hospital_department", "consultation_rooms", ["hospital_id", "department_id"])

    op.create_table(
        "app_settings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("setting_key", sa.String(100), nullable=False),
        sa.Column("setting_value", JSON_COL, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "setting_key", name="uq_app_settings_hospital_key"),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("username", sa.String(100), nullable=False),
        sa.Column("email", sa.String(200), nullable=False, unique=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "username", name="uq_users_hospital_username"),
    )
    op.create_index("ix_users_hospital_id", "users", ["hospital_id"])

    op.create_table(
        "user_roles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role_id", sa.Uuid(as_uuid=True), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"])

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])

    op.create_table(
        "patients",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("patient_code", sa.String(40), nullable=False),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("preferred_display_name", sa.String(120), nullable=True),
        sa.Column("preferred_pronunciation", sa.String(200), nullable=True),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(24), nullable=True),
        sa.Column("mobile_number", sa.String(32), nullable=True),
        sa.Column("preferred_language", sa.String(16), nullable=False, server_default="en-IN"),
        sa.Column("name_announcement_opt_in", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("patient_id_display_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("privacy_preference", sa.String(32), nullable=False, server_default="TOKEN_ONLY"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "patient_code", name="uq_patients_hospital_code"),
    )
    op.create_index("ix_patients_hospital_name", "patients", ["hospital_id", "full_name"])

    op.create_table(
        "doctors",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), sa.ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("default_room_id", sa.Uuid(as_uuid=True), sa.ForeignKey("consultation_rooms.id", ondelete="SET NULL"), nullable=True),
        sa.Column("doctor_code", sa.String(32), nullable=False),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("specialization", sa.String(150), nullable=False, server_default=""),
        sa.Column("token_prefix", sa.String(12), nullable=False, server_default="DR"),
        sa.Column("availability_status", sa.String(32), nullable=False, server_default="AVAILABLE"),
        sa.Column("auto_call_next", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "doctor_code", name="uq_doctors_hospital_code"),
    )
    op.create_index("ix_doctors_hospital_dept", "doctors", ["hospital_id", "department_id"])

    op.create_table(
        "doctor_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("doctor_id", sa.Uuid(as_uuid=True), sa.ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("room_id", sa.Uuid(as_uuid=True), sa.ForeignKey("consultation_rooms.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="AVAILABLE"),
        sa.Column("is_paused", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_doctor_sessions_hospital_date", "doctor_sessions", ["hospital_id", "service_date"])
    op.create_index("ix_doctor_sessions_doctor_id", "doctor_sessions", ["doctor_id"])

    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), sa.ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("doctor_id", sa.Uuid(as_uuid=True), sa.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), sa.ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("room_id", sa.Uuid(as_uuid=True), sa.ForeignKey("consultation_rooms.id", ondelete="SET NULL"), nullable=True),
        sa.Column("appointment_code", sa.String(40), nullable=False),
        sa.Column("appointment_type", sa.String(24), nullable=False, server_default="SCHEDULED"),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("scheduled_time", sa.Time(), nullable=True),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="SCHEDULED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "appointment_code", name="uq_appointments_hospital_code"),
    )
    op.create_index("ix_appointments_hospital_date", "appointments", ["hospital_id", "service_date"])
    op.create_index("ix_appointments_doctor_date", "appointments", ["doctor_id", "service_date"])

    op.create_table(
        "queue_counters",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("queue_scope", sa.String(64), nullable=False),
        sa.Column("token_prefix", sa.String(12), nullable=False),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("last_sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "queue_scope", "service_date", name="uq_queue_counters_scope_date"),
    )

    op.create_table(
        "queue_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("appointment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("appointments.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("patient_id", sa.Uuid(as_uuid=True), sa.ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("doctor_id", sa.Uuid(as_uuid=True), sa.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("room_id", sa.Uuid(as_uuid=True), sa.ForeignKey("consultation_rooms.id", ondelete="SET NULL"), nullable=True),
        sa.Column("service_date", sa.Date(), nullable=False),
        sa.Column("token_number", sa.String(32), nullable=False),
        sa.Column("token_sequence", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="WAITING"),
        sa.Column("priority_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("priority_reason", sa.String(255), nullable=True),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consultation_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consultation_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recall_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "service_date", "token_number", name="uq_queue_entries_hospital_date_token"),
    )
    op.create_index(
        "uq_queue_entries_one_active_per_room",
        "queue_entries",
        ["room_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('CALLED', 'IN_CONSULTATION') AND room_id IS NOT NULL"),
        sqlite_where=sa.text("status IN ('CALLED', 'IN_CONSULTATION') AND room_id IS NOT NULL"),
    )
    op.create_index("ix_queue_entries_hospital_date_status", "queue_entries", ["hospital_id", "service_date", "status"])
    op.create_index("ix_queue_entries_doctor_date_status", "queue_entries", ["doctor_id", "service_date", "status"])

    op.create_table(
        "queue_status_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("queue_entry_id", sa.Uuid(as_uuid=True), sa.ForeignKey("queue_entries.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_queue_status_history_entry_id", "queue_status_history", ["queue_entry_id"])
    op.create_index("ix_queue_status_history_hospital_created", "queue_status_history", ["hospital_id", "created_at"])

    op.create_table(
        "display_devices",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("waiting_area_id", sa.Uuid(as_uuid=True), sa.ForeignKey("waiting_areas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("audio_zone_id", sa.Uuid(as_uuid=True), sa.ForeignKey("audio_zones.id", ondelete="SET NULL"), nullable=True),
        sa.Column("display_code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("layout_mode", sa.String(32), nullable=False, server_default="LAYOUT_A"),
        sa.Column("privacy_mode", sa.String(32), nullable=False, server_default="TOKEN_ONLY"),
        sa.Column("is_primary_audio", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("audio_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("pairing_code_hash", sa.String(64), nullable=True),
        sa.Column("pairing_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("credential_hash", sa.String(64), nullable=True, unique=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="OFFLINE"),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(255), nullable=True),
        sa.Column("browser_info", JSON_COL, nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "display_code", name="uq_display_devices_hospital_code"),
    )
    op.create_index(
        "uq_display_devices_one_primary_audio_per_zone",
        "display_devices",
        ["audio_zone_id"],
        unique=True,
        postgresql_where=sa.text("is_primary_audio = true AND audio_zone_id IS NOT NULL AND revoked_at IS NULL"),
        sqlite_where=sa.text("is_primary_audio = 1 AND audio_zone_id IS NOT NULL AND revoked_at IS NULL"),
    )
    op.create_index("ix_display_devices_hospital_id", "display_devices", ["hospital_id"])

    op.create_table(
        "display_assignments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("display_device_id", sa.Uuid(as_uuid=True), sa.ForeignKey("display_devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("room_id", sa.Uuid(as_uuid=True), sa.ForeignKey("consultation_rooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("display_device_id", "room_id", name="uq_display_assignments_pair"),
    )
    op.create_index("ix_display_assignments_room_id", "display_assignments", ["room_id"])

    op.create_table(
        "announcement_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("language_code", sa.String(16), nullable=False),
        sa.Column("mode", sa.String(32), nullable=False, server_default="TOKEN_ONLY"),
        sa.Column("template_text", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "language_code", "mode", name="uq_announcement_templates_hosp_lang_mode"),
    )

    op.create_table(
        "announcement_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("queue_entry_id", sa.Uuid(as_uuid=True), sa.ForeignKey("queue_entries.id", ondelete="CASCADE"), nullable=False),
        sa.Column("audio_zone_id", sa.Uuid(as_uuid=True), sa.ForeignKey("audio_zones.id", ondelete="SET NULL"), nullable=True),
        sa.Column("zone_sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("language_code", sa.String(16), nullable=False, server_default="en-IN"),
        sa.Column("announcement_mode", sa.String(32), nullable=False, server_default="TOKEN_ONLY"),
        sa.Column("rendered_text", sa.Text(), nullable=False),
        sa.Column("is_recall", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_announcement_events_hospital_created", "announcement_events", ["hospital_id", "created_at"])
    op.create_index("ix_announcement_events_zone_seq", "announcement_events", ["audio_zone_id", "zone_sequence"])

    op.create_table(
        "announcement_playbacks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("announcement_event_id", sa.Uuid(as_uuid=True), sa.ForeignKey("announcement_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("display_device_id", sa.Uuid(as_uuid=True), sa.ForeignKey("display_devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("announcement_event_id", "display_device_id", name="uq_announcement_playbacks_event_device"),
    )

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("scope_type", sa.String(32), nullable=False),
        sa.Column("scope_id", sa.String(64), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("payload", JSON_COL, nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_outbox_events_status_created", "outbox_events", ["status", "created_at"])
    op.create_index("ix_outbox_events_scope", "outbox_events", ["hospital_id", "scope_type", "scope_id"])

    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("endpoint", sa.String(128), nullable=False),
        sa.Column("request_fingerprint", sa.String(64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_body", JSON_COL, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hospital_id", "idempotency_key", "endpoint", name="uq_idempotency_keys_scope"),
    )
    op.create_index("ix_idempotency_keys_expires_at", "idempotency_keys", ["expires_at"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hospital_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_role", sa.String(40), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("outcome", sa.String(24), nullable=False, server_default="SUCCESS"),
        sa.Column("metadata_json", JSON_COL, nullable=False),
        sa.Column("prev_hash", sa.String(64), nullable=True),
        sa.Column("entry_hash", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_hospital_created", "audit_events", ["hospital_id", "created_at"])
    op.create_index("ix_audit_events_action", "audit_events", ["action"])


def downgrade() -> None:
    for table in [
        "audit_events",
        "idempotency_keys",
        "outbox_events",
        "announcement_playbacks",
        "announcement_events",
        "announcement_templates",
        "display_assignments",
        "display_devices",
        "queue_status_history",
        "queue_entries",
        "queue_counters",
        "appointments",
        "doctor_sessions",
        "doctors",
        "patients",
        "user_sessions",
        "user_roles",
        "users",
        "app_settings",
        "consultation_rooms",
        "audio_zones",
        "waiting_areas",
        "departments",
        "roles",
        "hospitals",
    ]:
        op.drop_table(table)
