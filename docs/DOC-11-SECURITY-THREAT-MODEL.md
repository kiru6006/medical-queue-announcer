# DOC-11: STRIDE Security Threat Model

Scope: Medicall Queue (`backend`, `frontend/staff-web`, `frontend/tv-display`, PostgreSQL 16).

| STRIDE Category | Threat Scenario | Implemented Mitigation | Verification |
|---|---|---|---|
| **Spoofing** | Stolen or guessed staff password | Argon2id password hashing, 5-attempt lockout (`423`), server-side revocable `HttpOnly` session cookies | `test_auth_login_me_csrf_logout_and_lockout` |
| **Spoofing** | Rogue TV display impersonating another clinic/room | Short-lived hashed pairing code -> SHA-256 hashed revocable device credential; snapshot identity derived strictly from `X-Device-Token` header; zero tokens in URLs; Origin-validated WS | `test_display_pairing_masked_snapshot_heartbeat_ack_and_revoke` |
| **Tampering** | Cross-site request forgery on staff mutations | Double-submit / session-bound `X-CSRF-Token` required on all non-GET mutations | `test_auth_login_me_csrf_logout_and_lockout` |
| **Tampering** | Altering or deleting audit history | Cryptographic SHA-256 hash chaining (`prev_hash` -> `entry_hash`) + PostgreSQL `BEFORE UPDATE OR DELETE` trigger (`0002_audit_append_only.py`) | `test_audit_hash_chain_and_tamper_detection` |
| **Tampering** | CSV/Excel formula injection on patient/report exports | Leading `=`, `+`, `-`, `@`, `\t`, `\r` cells neutralized via `sanitize_spreadsheet_cell` | `test_csv_formula_injection_neutralization` |
| **Repudiation** | Disputed priority overrides, illegal transition attempts, or call undos | Immutable `audit_events` written with actor user ID, role, entity, outcome, timestamp, and chain hash | `test_core_queue_lifecycle_recall_undo_and_illegal_transition_audit` |
| **Information Disclosure** | Full patient name or Patient ID exposed on waiting-room TV | Backend-only `privacy_masker.py`; `TOKEN_ONLY` default; patient opt-out overrides clinic; Patient-ID requires clinic policy + patient consent; zero PHI in `/metrics` labels | `test_privacy_masker_enforces_token_only_default_and_consent`, `test_metrics_zero_phi` |
| **Information Disclosure** | Cross-clinic data access in multi-clinic deployment | Server-side `hospital_id` scoping + `enforce_hospital_scope` on all endpoints | `test_rbac_and_clinic_isolation` |
| **Denial of Service** | Flood of login, API, or WebSocket frames | Sliding-window `RateLimitMiddleware` (`429`), WS 4 KB max message size & per-minute frame limit, `Idempotency-Key` deduplication | `test_rate_limiter_and_security_headers` |
| **Elevation of Privilege** | Receptionist/Doctor/Auditor invoking admin or clinical priority actions | Server-side 8-role RBAC matrix (`app/domain/rbac.py`); separate `staff-web` and `tv-display` builds/auth scopes | `test_gate4_role_matrix_priority_transfer_availability_reports_and_alerts` |

## Residual Operational Requirements (Pre-Production)
- Terminate TLS 1.3 (HTTPS/WSS) at clinic reverse proxy with `COOKIE_SECURE=true` and `APP_ENV=production`.
- Restrict PostgreSQL DB role used by app so it has no `DROP TRIGGER` or superuser privileges.
- Complete legal/privacy review (India DPDP Act & Rules) before enabling non-`TOKEN_ONLY` display modes.
