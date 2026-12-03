# Medicall Queue

Database-driven, real-time patient queue management, voice announcement, and live television display system for clinics and multi-doctor outpatient departments.

## Requirements & Specifications

- Functional Baseline: [medical-queue-BRD.md](medical-queue-BRD.md)
- Engineering Spec & Gates: [medical-SPEC.md](medical-SPEC.md)
- Requirements Traceability: [docs/requirements/TRACEABILITY.md](docs/requirements/TRACEABILITY.md)
- Security Threat Model (STRIDE): [docs/DOC-11-SECURITY-THREAT-MODEL.md](docs/DOC-11-SECURITY-THREAT-MODEL.md)
- User Manual: [docs/DOC-12-USER-MANUAL.md](docs/DOC-12-USER-MANUAL.md)
- Deployment & Troubleshooting: [docs/DOC-13-DEPLOYMENT-AND-TROUBLESHOOTING.md](docs/DOC-13-DEPLOYMENT-AND-TROUBLESHOOTING.md)
- Implementation Status, DoD & Manual Tests: [docs/DOC-14-IMPLEMENTATION-STATUS-AND-DOD.md](docs/DOC-14-IMPLEMENTATION-STATUS-AND-DOD.md)
- Pinned Dependency Versions: [docs/DOC-19-DEPENDENCY-VERSIONS.md](docs/DOC-19-DEPENDENCY-VERSIONS.md)

## Approved Architecture Decisions (ADR-0001)

| Area | Decision |
|---|---|
| **Database** | PostgreSQL 16 (source of truth), SQLAlchemy 2.x async + `asyncpg`, Alembic migrations, transactional outbox |
| **Backend** | Python 3.12 (`uv` lockfile), FastAPI, Pydantic v2, Argon2, OpenTelemetry, `prometheus-client` |
| **Frontend** | Separate builds & auth scopes: `frontend/staff-web` (React, TS strict, Vite, MUI, AG Grid Community, TanStack Query, Zustand, RHF+Zod, `openapi-fetch`) and `frontend/tv-display` (minimal React + TS Vite, zero component library) |
| **Real-time** | Authenticated, Origin-validated WebSocket hub with per-room/per-zone sequence numbers, snapshot+cursor sync, heartbeat |
| **Staff Auth** | Session cookies + CSRF protection, backend-enforced RBAC across 8 roles |
| **Privacy Defaults** | `TOKEN_ONLY` default display/announcement mode; server-side masking before payload leaves backend; Patient-ID off by default (policy + consent gated); zero PHI in logs/metrics/fixtures |
| **Redis** | Optional (in-process outbox dispatcher default) |
| **Timezone** | `Asia/Kolkata` default; daily token reset at `00:00` local time without deleting history |

## Target Monorepo Layout

```text
├── backend/              # FastAPI layered app (api -> application -> domain -> repositories)
├── frontend/
│   ├── staff-web/        # Staff operations console
│   └── tv-display/       # Standalone read-only TV display + TTS audio client
├── packages/
│   └── api-client/       # Generated OpenAPI TypeScript types & client
├── docs/                 # TRACEABILITY.md and DOC-01..DOC-19
├── scripts/              # Fictional seed data, backup/restore, dev utilities
├── docker/               # Container build files
├── docker-compose.yml    # PostgreSQL 16 + services
└── .env.example
```

## Build Gates Status

- [x] **Phase 0**: Repo initialization, traceability matrix, dependency version pinning
- [x] **Gate 1**: Foundation (monorepo scaffold, PostgreSQL schema/migrations, auth, RBAC, OpenAPI/TS client)
- [x] **Gate 2**: Core queue workflow (patients, CSV/XLSX import/export, atomic tokens, state machine, idempotency, Reception & Doctor UIs, CI Postgres 16 + GitHub Pages workflows)
- [x] **Gate 3**: Live TV & audio (backend privacy masker, transactional outbox dispatcher + restart recovery, WS hub, device pairing, masked snapshot, TV layouts A/B/C/E/G, serialized per-zone TTS queue, staff speaker fallback)
- [x] **Gate 4**: Operational features (priority overrides with reason codes, hold/no-show/requeue/transfer, doctor availability, TV layouts D/F, Nurse Console, SQL reports + CSV export, live operational alerts)
- [x] **Gate 5**: Security, reliability & observability (STRIDE `DOC-11`, security headers, rate limiter, append-only audit hash chain + PG trigger, OpenTelemetry, PHI-free `/metrics`, PG backup/restore/verify scripts, Locust load profile)
- [x] **Gate 6**: Pilot preparation (user manual `DOC-12`, deployment/TV/troubleshooting `DOC-13`, DoD readiness & required manual tests checklist `DOC-14`)
