# DOC-12: Medicall Queue User Manual

## 1. Local & Hosted URLs

| App | Local Dev URL | GitHub Pages Static URL |
|---|---|---|
| Staff Web Console | `http://localhost:5173` | `https://kiru6006.github.io/medical-queue-announcer/` |
| TV Waiting-Room Display | `http://localhost:5174` | `https://kiru6006.github.io/medical-queue-announcer/tv/` |
| Backend REST & OpenAPI Docs | `http://localhost:8000/docs` | Self-hosted clinic server (required for live API) |

## 2. Fictional Demonstration Accounts (Development Only)

Seeded via `scripts/seed_demo_data.py` when `APP_ENV=development` and `DEMO_SEED_ENABLED=true` (blocked automatically in production).

| Role | Username | Password |
|---|---|---|
| Super Admin | `superadmin` | `DemoPass!2026` |
| Hospital Admin | `hospitaladmin` | `DemoPass!2026` |
| Receptionist | `reception` | `DemoPass!2026` |
| Doctor | `dr.anand` | `DemoPass!2026` |
| Nurse | `nurse.meera` | `DemoPass!2026` |
| Queue Operator | `operator` | `DemoPass!2026` |
| Auditor | `auditor` | `DemoPass!2026` |

## 3. Role Workflows

### Receptionist (`/reception`)
1. Search existing patients by ID, name, or mobile before registering a new patient.
2. Register new patients (default privacy: **Token Only**; patient must explicitly opt in for public name announcements).
3. For bulk appointments, upload `.csv` or `.xlsx` via `POST /api/v1/patients/import/preview`, review invalid/duplicate rows, then explicitly confirm valid rows (existing records are never silently overwritten).
4. Select patient + doctor and click **Check In & Generate Token** to issue an atomic daily consultation token.

### Doctor (`/doctor-console`)
1. Select your doctor queue.
2. Click **Call Next Patient** — locks the room, transitions `WAITING -> CALLED`, creates an announcement event, and pushes live updates to paired TVs.
3. Use **Repeat Announcement** to recall without changing queue status, or **Speak Locally (Fallback)** if waiting-room speakers are unavailable.
4. Use **Undo Call** if called prematurely (`CALLED -> WAITING`, audited).
5. Click **Start Consultation** when the patient enters, then **Complete Consultation** or **Complete & Call Next**.

### Nurse (`/nurse-console`)
1. Select the queue entry and enter a **mandatory reason code** (non-diagnostic operational note).
2. Apply **Priority Override** (`0–10`), **Place On Hold**, **Requeue**, or **Transfer Patient** to another doctor (preserves original check-in timestamp).

### Hospital Admin & Auditor (`/reports`, `/displays`)
1. Review real-time SQL operational metrics (wait time avg/median/P90, consultation duration, no-show & recall rates, offline displays).
2. Investigate and resolve active operational alerts (`POST /api/v1/alerts/{key}/resolve`).
3. Verify audit log hash chain integrity via `GET /api/v1/audit/verify-chain`.
4. Pair waiting-room TVs by generating a 10-minute pairing code (`POST /api/v1/displays/{id}/pairing-code`) and entering it on the TV display screen.
