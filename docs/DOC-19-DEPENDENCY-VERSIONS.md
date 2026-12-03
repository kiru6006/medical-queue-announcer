# DOC-19: Pinned Dependency Versions

All versions below are exact-pinned targets per [medical-SPEC.md](../medical-SPEC.md). Lockfiles (`backend/uv.lock`, `frontend/staff-web/package-lock.json`, `frontend/tv-display/package-lock.json`) will be generated and committed in Gate 1.

> Note: AG Grid Community is used strictly without any Enterprise packages or features.

## 1. Runtime & Tooling

| Tool | Pinned Version | Notes |
|---|---|---|
| Python | `3.12.16` | Verified on local host via `uv` (`/usr/local/opt/python@3.12`) |
| PostgreSQL | `16.8` | Primary database (`postgres:16.8-alpine` in Docker) |
| Node.js | `24.11.1` (LTS-compatible; verified on local host) | Frontend builds & Playwright |
| npm | `11.6.2` | Frontend lockfiles |
| uv | Latest stable (`>=0.6.x` on host) | Python dependency & lockfile manager |

## 2. Backend (`backend/pyproject.toml`)

### Runtime Dependencies

| Package | Pinned Version | Purpose |
|---|---|---|
| `fastapi` | `0.115.12` | REST & WebSocket API framework |
| `uvicorn[standard]` | `0.34.0` | ASGI server |
| `pydantic` | `2.10.6` | Request/response schema validation |
| `pydantic-settings` | `2.8.1` | Typed environment configuration |
| `sqlalchemy[asyncio]` | `2.0.39` | Async ORM & core SQL |
| `asyncpg` | `0.30.0` | Async PostgreSQL driver |
| `alembic` | `1.15.1` | Database schema migrations |
| `argon2-cffi` | `23.1.0` | Password & credential hashing |
| `openpyxl` | `3.1.5` | Excel `.xlsx` import/export |
| `python-multipart` | `0.0.20` | File upload parsing |
| `itsdangerous` | `2.2.0` | Signed session & CSRF tokens |
| `opentelemetry-api` | `1.31.1` | Distributed tracing API |
| `opentelemetry-sdk` | `1.31.1` | Distributed tracing SDK |
| `opentelemetry-instrumentation-fastapi` | `0.52b1` | FastAPI OTel instrumentation |
| `opentelemetry-instrumentation-sqlalchemy` | `0.52b1` | SQLAlchemy OTel instrumentation |
| `prometheus-client` | `0.21.1` | `/metrics` endpoint |
| `structlog` | `25.2.0` | Structured JSON logging (PHI-redacted) |

### Dev & Test Dependencies

| Package | Pinned Version | Purpose |
|---|---|---|
| `pytest` | `8.3.5` | Test runner |
| `pytest-asyncio` | `0.25.3` | Async test support |
| `httpx` | `0.28.1` | Async ASGI test client |
| `testcontainers[postgres]` | `4.9.2` | Real PostgreSQL 16 integration tests |
| `locust` | `2.33.2` | Pilot load testing (Gate 5) |
| `ruff` | `0.11.2` | Linter & formatter |
| `mypy` | `1.15.0` | Static type checking |
| `aiosqlite` | `0.21.0` | Local async unit-test fallback when PG/Docker absent |

## 3. Frontend — Staff Web (`frontend/staff-web/package.json`)

### Runtime Dependencies

| Package | Pinned Version | Purpose |
|---|---|---|
| `react` | `19.0.0` | UI library |
| `react-dom` | `19.0.0` | DOM renderer |
| `react-router-dom` | `7.4.0` | Lazy client routing |
| `@tanstack/react-query` | `5.69.0` | Server state & caching |
| `zustand` | `5.0.3` | Local UI state only |
| `react-hook-form` | `7.54.2` | Form state management |
| `@hookform/resolvers` | `4.1.3` | Zod resolver for RHF |
| `zod` | `3.24.2` | Client schema validation |
| `@mui/material` | `6.4.8` | Staff UI component library |
| `@mui/icons-material` | `6.4.8` | Staff UI icons |
| `@emotion/react` | `11.14.0` | MUI styling engine |
| `@emotion/styled` | `11.14.0` | MUI styled engine |
| `ag-grid-community` | `33.2.1` | Data tables (Community only) |
| `ag-grid-react` | `33.2.1` | React wrapper for AG Grid Community |
| `openapi-fetch` | `0.13.5` | Typed REST client |

### Dev & Test Dependencies

| Package | Pinned Version | Purpose |
|---|---|---|
| `typescript` | `5.8.2` | Strict TypeScript |
| `vite` | `6.2.3` | Dev server & bundler |
| `@vitejs/plugin-react` | `4.3.4` | React Fast Refresh |
| `openapi-typescript` | `7.6.1` | OpenAPI -> TS type generation |
| `vitest` | `3.0.9` | Unit/component tests |
| `@testing-library/react` | `16.2.0` | Component testing |
| `@testing-library/jest-dom` | `6.6.3` | DOM assertions |
| `@testing-library/user-event` | `14.6.1` | User interaction simulation |
| `jsdom` | `26.0.0` | DOM test environment |
| `@playwright/test` | `1.51.1` | Multi-context E2E tests |
| `eslint` | `9.23.0` | Linting |

## 4. Frontend — TV Display (`frontend/tv-display/package.json`)

Minimal standalone build: zero UI component libraries, zero admin dependencies.

| Package | Pinned Version | Purpose |
|---|---|---|
| `react` | `19.0.0` | UI renderer |
| `react-dom` | `19.0.0` | DOM renderer |
| `typescript` | `5.8.2` | Strict TypeScript (dev) |
| `vite` | `6.2.3` | Bundler (dev) |
| `@vitejs/plugin-react` | `4.3.4` | React plugin (dev) |
| `vitest` | `3.0.9` | Unit tests (dev) |
| `jsdom` | `26.0.0` | Test DOM (dev) |

## 5. Version Update Policy

- Any version bump required during `uv lock` or `npm install` (e.g., peer-dependency resolution or security patch) MUST be updated in this file and recorded in the gate report before proceeding.
