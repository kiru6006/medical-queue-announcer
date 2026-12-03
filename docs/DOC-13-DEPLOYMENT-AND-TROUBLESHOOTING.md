# DOC-13: Deployment, TV Integration & Troubleshooting Guide

## 1. Local Full-Stack Setup (Docker Compose + PostgreSQL 16)

```bash
cp .env.example .env
docker compose up -d postgres
docker compose run --rm backend uv run alembic upgrade head
docker compose run --rm backend uv run python /app/../scripts/seed_demo_data.py
docker compose up -d
```

Verify health:
- `curl http://localhost:8000/healthz` -> `{"status":"ok"}`
- `curl http://localhost:8000/readyz` -> `{"status":"ready","database":"ok"}`

## 2. Bare-Metal / Local Dev Setup

```bash
# Backend (Python 3.12 + uv)
cd backend
uv sync --frozen --python 3.12
export DATABASE_URL="postgresql+asyncpg://medicall:medicall_dev_password@localhost:5432/medicall_queue"
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

# Staff Web
cd frontend/staff-web && npm ci && npm run dev

# TV Display
cd frontend/tv-display && npm ci && npm run dev
```

## 3. Television & Speaker Integration Options

- **Option A (HDMI Laptop -> TV)**: Open `http://<clinic-server>:5174` (or HTTPS reverse proxy URL) on the secondary TV screen, enter pairing code, click **Enable Audio**, press `F11` for fullscreen.
- **Option B (Smart TV Browser)**: Open the display URL, pair device, click **Enable Audio**, and verify Web Speech API support. If Smart TV browser lacks TTS voices, designate an HDMI mini-PC or reception workstation as primary audio device and set the Smart TV as visual-only (`is_primary_audio=false`).
- **Option C (Dedicated Mini-PC / Raspberry Pi Kiosk)**: Launch Chromium in kiosk mode (`--kiosk --autoplay-policy=no-user-gesture-required`) pointing to the clinic TV URL. Never pass device tokens in URL query parameters.
- **Option D (Multiple Waiting Areas)**: Register one display per TV, assign rooms and `audio_zone_id`, and designate **exactly one** `is_primary_audio=true` display per audio zone (enforced by PostgreSQL partial unique index).

## 4. Backup & Restore Verification

```bash
./scripts/backup_pg.sh ./backups
./scripts/verify_restore.sh ./backups/medicall_<timestamp>.dump
```

## 5. Troubleshooting Matrix

| Symptom | Cause | Resolution |
|---|---|---|
| TV shows `DISCONNECTED` | LAN/server outage or revoked device token | Check clinic server `/readyz`; if revoked, issue new pairing code in admin console |
| No audio on TV | Browser autoplay blocked or device is not primary audio | Click **Enable Audio** on TV; verify `is_primary_audio=true`; use Doctor Console **Speak Locally (Fallback)** |
| `409 ROOM_OCCUPIED` on Call Next | Another patient is still `CALLED` or `IN_CONSULTATION` in that room | Complete active consultation, mark No-Show, Hold, or Undo Call first |
| `409 DOCTOR_UNAVAILABLE` | Doctor status is `ON_BREAK`, `UNAVAILABLE`, or `CONSULTATION_CLOSED` | Update doctor availability to `AVAILABLE` or transfer waiting patients |
| `423 ACCOUNT_LOCKED` on login | 5 consecutive failed logins | Wait 15 minutes or reset via Hospital Admin |
| `403 CSRF_INVALID` | Missing/stale `X-CSRF-Token` header | Reload page or re-login to refresh session and CSRF cookies |
