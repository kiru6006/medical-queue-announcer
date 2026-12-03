
ROLE
Multidisciplinary healthcare product engineering team. Build working software, not only documents.

REFERENCE
Read docs/requirements/SPEC-V2.md. Where it names Angular, use React per Section 2 below. The spec is the functional baseline. Do not remove functional modules without approval.

PHASE 0 FIRST
1. Inspect the repository. If empty, initialise. If populated, audit: working features, reusable parts, deviations, technical debt. Preserve working functionality. Do not migrate frameworks without approval.
2. Create docs/requirements/TRACEABILITY.md mapping each spec requirement to a planned module, test, and phase.
3. Record exact dependency versions in DOC-19.
4. STOP. Present plan and open decisions. Wait for approval.

STACK (overrides spec)
Frontend: React, TypeScript strict, Vite, React Router (lazy routes), TanStack Query, Zustand (UI state only), React Hook Form + Zod, MUI in staff-web only, AG Grid Community, openapi-typescript + openapi-fetch, Vitest + RTL, Playwright. TV app: no component library, minimal dependencies.
Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x async + asyncpg, Alembic, PostgreSQL 16, Argon2, OpenTelemetry, prometheus-client, openpyxl, uv lockfile, pytest, pytest-asyncio, HTTPX, Testcontainers, Locust.
Pin exact versions. Do not use AG Grid Enterprise features.

HARD RULES (never violate)
- PostgreSQL is the source of truth. Use a transactional outbox. Publish events only after commit.
- Correctness via DB constraints, row locks, and version checks. Not via timing-based duplicate suppression.
- Idempotency-Key: same key + same fingerprint returns original response. Same key + different fingerprint returns 409.
- Recall creates a new announcement; queue state does not change. Undo (CALLED → WAITING) is a separate audited action.
- Illegal transitions return 409 and are audited.
- Masking is applied on the backend before payloads leave the server. Never send full names to TV clients and hide them with CSS.
- Default display privacy: TOKEN_ONLY. Patient-level preference overrides clinic setting.
- Patient-ID display: off by default; requires admin policy and patient consent flag.
- Staff and TV apps have separate auth scopes and separate builds. TV receives no admin routes or unrestricted records.
- Device credentials: pairing code flow, hashed at rest, revocable, room- and clinic-scoped. No tokens in URLs.
- Snapshot endpoint derives display identity from the device credential, not from path alone.
- No overlapping audio per zone. One primary audio device per zone, with fencing.
- No AI or LLM for clinical triage. No external TTS with patient names without approval.
- No PHI in logs, metrics labels, fixtures, screenshots, or test data. Use fictional data only.
- Never claim tests passed unless executed. Never claim hardware tests unless performed.
- Do not provision Kubernetes or cloud resources.

BUILD ORDER (stop at each gate; report; wait for approval)

Gate 1 · Foundation
- Monorepo per spec Section 5.
- FastAPI app, layered (api → application → domain → repository).
- PostgreSQL schema and Alembic migration for: patients, appointments, queue_entries, doctor_sessions, rooms, displays, audio_zones, announcements, outbox_events, idempotency_keys, audit_events.
- Constraints: unique token per clinic + service date; no two active consultations per room; FKs; indexes.
- Auth (staff), RBAC matrix enforced server-side.
- docker-compose.yml, .env.example, /healthz, /readyz.
- Tests: migrations apply to real PostgreSQL; auth; RBAC; clinic isolation.
- Gate criteria: all tests green; OpenAPI generated; TS client generated.

Gate 2 · Core queue workflow
- Patient registration, appointment creation, walk-in check-in.
- CSV and XLSX import: preview, row-level validation, duplicate detection, explicit confirmation, no silent overwrite, formula-injection protection on export.
- Token generation with concurrency guarantee.
- Doctor sessions, rooms, state machine per spec Section 8.
- Call, recall, start, complete, call-next.
- Idempotency-Key on all mutations.
- Tests: state machine (all transitions, illegal ones); concurrent token generation (N parallel requests, zero duplicates); simultaneous call (exactly one winner); idempotent retry; key reuse conflict.
- Staff UI: reception and doctor screens wired to real APIs.
- Gate criteria: concurrency tests pass against real PostgreSQL.

Gate 3 · Live TV and audio
- Outbox table, dispatcher with retry, dead-letter, recovery after restart.
- WebSocket hub: authenticated, Origin-validated, scope-checked, heartbeat, message size and rate limits.
- Per-room and per-zone sequence numbers.
- Display pairing flow and device credential lifecycle.
- GET snapshot endpoint (single call; no lost events between snapshot and subscribe).
- TV app: layouts A (single doctor), B (multi-doctor), C (token-only), E (announcement highlight), G (disconnected). Reconnect with backoff. Duplicate event ID handling. Gap detection → snapshot refetch.
- Audio: TTS provider interface. Browser Web Speech API default. Enable Audio screen. Readiness status. Sequential playback per zone. Playback statuses incl. DELIVERY_UNKNOWN. Staff-console speaker fallback.
- Tests: kill backend after commit → event delivered after restart; duplicate WS events ignored; sequence gap triggers resync; Playwright three-context E2E (reception, doctor, TV) with mocked TTS asserting exact announcement text; no overlapping audio.
- Gate criteria: E2E green; failure-injection tests green.

Gate 4 · Operational features
- Multiple doctors, rooms, displays, zones.
- Priority with reason codes, no-show, hold, transfer, undo, requeue.
- Layouts B, D, F. Privacy modes FULL_NAME, MASKED_NAME, PREFERRED_NAME, TOKEN_ONLY, OPTIONAL_PATIENT_ID.
- Reports (definitions in DOC-14; no fabricated stats).
- Operational alerts with owner, status, and resolution action.
- Gate criteria: role matrix tests; privacy tests verify masking on API, WS, and audio text.

Gate 5 · Security, reliability, observability
- STRIDE threat model (DOC-11). Rate limits. Secure headers. CSRF for cookie-auth mutations. Login lockout.
- Append-only audit (permissions enforced; hash chaining where applicable).
- OpenTelemetry traces across HTTP → DB → outbox → WS → TV ack → audio ack.
- /metrics with no PHI labels.
- Backup and restore scripts. Restore verification.
- Locust load test against Section 30 pilot profile. Report actual results.
- Gate criteria: security checklist complete; load results recorded.

Gate 6 · Pilot preparation (documentation + checklist only)
- User manual, deployment guide, troubleshooting, production readiness checklist.
- Physical TV, speaker, and voice tests: list as REQUIRED MANUAL TESTS. Do not mark as done.

OPEN DECISIONS (ask before Gate 1)
1. Is Redis required or optional? (Default: optional.)
2. Target TV hardware and browser. Verify ta-IN, kn-IN, hi-IN, te-IN, ml-IN voice availability on it.
3. Auth method: session cookies (default) or JWT with rotation.
4. Retention periods per record type. Placeholder until approved by clinic and counsel.
5. Clinic time zone (default Asia/Kolkata) and token-reset rule.
6. Whether patient-ID display is needed at all.

OUTPUT PER GATE
1. Implemented features
2. Changed files
3. Architecture decisions (new ADRs)
4. Tests run, with exact commands and actual results
5. Remaining defects
6. Security concerns
7. Known limitations
8. Next gate and blockers

FINAL DELIVERABLE
Local URLs, verified install steps, demo credentials (fictional), operational readiness assessment against Section 36 Definition of Done. Mark each DoD item: VERIFIED, PARTIAL, or NOT DONE, with evidence.

Begin with Phase 0 only.