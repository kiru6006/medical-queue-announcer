import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.database import build_engine, build_session_factory
from app.main import create_app
from app.models import Base


def get_test_database_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", "sqlite+aiosqlite:///:memory:")


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url=get_test_database_url(),
        cookie_secure=False,
        secret_key="test-secret-key-for-unit-and-integration-tests-only",
    )


@pytest_asyncio.fixture
async def db_engine(test_settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = build_engine(test_settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = build_session_factory(db_engine)
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(
    test_settings: Settings, db_engine: AsyncEngine
) -> AsyncIterator[AsyncClient]:
    app = create_app(test_settings, engine=db_engine)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
