"""Real PostgreSQL 16 Alembic migration test (upgrade -> downgrade -> upgrade).

Runs against TEST_DATABASE_URL (when set to postgresql+asyncpg://...) or a
Testcontainers PostgreSQL 16 container when Docker is available.
Skips explicitly if neither PostgreSQL nor Docker is present on the host.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _resolve_postgres_url() -> str | None:
    env_url = os.environ.get("TEST_DATABASE_URL", "")
    if env_url.startswith("postgresql"):
        return env_url
    return None


@pytest.mark.postgres
def test_alembic_migrations_apply_to_real_postgresql() -> None:
    pg_url = _resolve_postgres_url()
    if pg_url is not None:
        _run_alembic_roundtrip(pg_url)
        return

    if shutil.which("docker") is None:
        pytest.skip(
            "PostgreSQL/Docker not available on host; set TEST_DATABASE_URL or install Docker"
        )

    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("postgres:16.8-alpine") as pg:
        async_url = pg.get_connection_url().replace("postgresql+psycopg2://", "postgresql+asyncpg://")
        _run_alembic_roundtrip(async_url)


def _run_alembic_roundtrip(database_url: str) -> None:
    env = {**os.environ, "DATABASE_URL": database_url}
    for cmd in [
        ["alembic", "upgrade", "head"],
        ["alembic", "downgrade", "base"],
        ["alembic", "upgrade", "head"],
    ]:
        res = subprocess.run(
            cmd,
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"{cmd} failed:\n{res.stdout}\n{res.stderr}"
