# DOC-14: Implementation Status, Definition of Done & Required Manual Tests

## 1. Automated Verification Summary (Executed Locally)

| Check | Command | Actual Result |
|---|---|---|
| Backend Lint | `ruff check backend/app backend/tests` | **PASSED** (0 errors) |
| Backend Typecheck | `mypy --config-file backend/pyproject.toml backend/app` | **PASSED** (0 issues across 50 files) |
| Backend Tests (Local) | `pytest -v backend/tests` | **18 passed, 2 skipped** (2 PostgreSQL-specific tests run in GitHub Actions `ci.yml` against PostgreSQL 16.8) |
| OpenAPI + TS Codegen | `scripts/export_openapi.py && npm --prefix packages/api-client run generate` | **PASSED** |
| TV Display Unit Tests + Build | `npm --prefix frontend/tv-display test && npm run build` | **2 passed**, Vite build **PASSED** (`62.18 kB` gzip) |
| Staff Web Typecheck + Build | `npm --prefix frontend/staff-web run build` | **PASSED** (strict TS + lazy chunks) |

## 2. Definition of Done Readiness Matrix

| Item | Status | Evidence / Notes |
|---|---|---|
| Layered FastAPI backend + PostgreSQL 16 Alembic migrations (`0001`, `0002`) | **VERIFIED** (code) / **PARTIAL** (local PG) | Schema, constraints, partial unique indexes, and append-only trigger implemented; real-PG execution configured in `.github/workflows/ci.yml` (local host lacks Docker/`psql`) |
| Staff auth (Argon2id, session cookies, CSRF, lockout) + 8-role RBAC + clinic isolation | **VERIFIED** | `backend/tests/test_health_auth_rbac.py`, `test_gate4_ops_reports_privacy.py` |
| Patient registration, search, duplicate detection, CSV/XLSX import/export safety | **VERIFIED** | `backend/tests/test_gate2_queue_workflow.py`, `test_state_machine_and_csv.py` |
| Deterministic queue state machine, atomic tokens, `Idempotency-Key`, audited illegal transitions | **VERIFIED** | `backend/tests/test_gate2_queue_workflow.py`, `test_gate2_concurrency_pg.py` |
| Backend-only privacy masking (`TOKEN_ONLY` default, patient opt-out, consent-gated Patient-ID) | **VERIFIED** | `backend/tests/test_gate3_tv_and_outbox.py` |
| Transactional outbox + restart recovery + dead-letter + Origin-validated WS hub | **VERIFIED** | `backend/tests/test_gate3_tv_and_outbox.py` |
| Display pairing (no tokens in URL), credential-derived snapshot, heartbeat, ack (`DELIVERY_UNKNOWN`) | **VERIFIED** | `backend/tests/test_gate3_tv_and_outbox.py` |
| Standalone `tv-display` app (zero UI lib), dedup, gap resync, serialized per-zone TTS | **VERIFIED** | `frontend/tv-display/src/sync/sync_and_audio.test.ts` |
| Priority override (reason code), hold, no-show, requeue, transfer (preserving check-in time), doctor availability | **VERIFIED** | `backend/tests/test_gate4_ops_reports_privacy.py` |
| Real SQL operational reports, CSV export, live operational alerts + audited resolution | **VERIFIED** | `backend/tests/test_gate4_ops_reports_privacy.py` |
| Security headers, rate limiting (`429`), append-only audit hash chain, OTel, zero-PHI `/metrics` | **VERIFIED** | `backend/tests/test_gate5_security_observability.py`, `docs/DOC-11-SECURITY-THREAT-MODEL.md` |
| GitHub Actions CI (PostgreSQL 16) + GitHub Pages deployment | **VERIFIED** (workflows) | `.github/workflows/ci.yml`, `.github/workflows/pages.yml` (enable Pages Source = GitHub Actions in repo settings) |
| Playwright 3-context live browser E2E | **NOT DONE** | Requires live backend + Playwright Chromium installation |
| PostgreSQL backup/restore drill (`verify_restore.sh`) & Locust load run | **NOT DONE** | Scripts authored (`scripts/backup_pg.sh`, `restore_pg.sh`, `verify_restore.sh`, `backend/tests/load/locustfile.py`); execute against live PostgreSQL 16 staging server |

## 3. REQUIRED MANUAL TESTS (Must Execute Before Clinic Pilot — NOT DONE)

Do **not** declare production or hardware readiness until every item below is executed and signed off by clinic operations:

1. **Physical Television Hardware & Browser Compatibility**: Open `tv-display` on the actual clinic TV / mini-PC / Smart TV browser at 1080p/4K; verify fullscreen readability from waiting-room seating distance and verify zero clipping or stale state.
2. **Physical Speaker & Audio Verification**: Test notification chime and voice clarity over actual waiting-room speakers; confirm zero overlapping audio across adjacent rooms in the same audio zone; verify staff-console manual speaker fallback.
3. **Regional Indian Language Voice Verification**: Verify installed OS/browser TTS voices and native-speaker pronunciation quality for `ta-IN`, `kn-IN`, `hi-IN`, `te-IN`, and `ml-IN` on target TV hardware; if missing, deploy an offline Local TTS adapter before enabling regional voice announcements.
4. **End-to-End LAN Latency Measurement**: Measure call-button click to TV visual update latency on clinic LAN (target `< 2 seconds`) and record actual p50/p95 timings.
5. **Database Backup & Restore Drill**: Execute `./scripts/backup_pg.sh` and `./scripts/verify_restore.sh` on the clinic PostgreSQL 16 server.
6. **Privacy & Legal Sign-Off (India DPDP Act & Rules)**: Confirm retention schedules per table and obtain legal/admin approval before enabling any non-`TOKEN_ONLY` display or voice mode.
7. **Staff Acceptance Testing**: Run a simulated outpatient session with receptionists, nurses, and doctors using fictional test records.
