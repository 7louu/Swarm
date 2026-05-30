import os

os.environ.setdefault("SWARM_DATABASE_URL", "postgresql+asyncpg://test:test@localhost:55432/swarm_test")
os.environ.setdefault("SWARM_REDIS_HOST", "localhost")
os.environ.setdefault("SWARM_REDIS_PORT", "56379")
os.environ.setdefault("SWARM_REDIS_PASSWORD", "testpassword")
os.environ.setdefault("SWARM_QDRANT_HOST", "localhost")
os.environ.setdefault("SWARM_QDRANT_PORT", "56333")
os.environ.setdefault("SWARM_SMTP_HOST", "")
os.environ.setdefault("SWARM_SMTP_USERNAME", "")
os.environ.setdefault("SWARM_SMTP_PASSWORD", "")
os.environ.setdefault("SWARM_LOCAL_LLM_BACKEND", "fake")
os.environ.setdefault("SWARM_AUTH_REQUIRE_EMAIL_VERIFICATION", "false")

import asyncio
import sys
from pathlib import Path
from typing import AsyncIterator

import pytest
import pytest_asyncio
from alembic.config import Config as AlembicConfig
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel

from alembic import command
from swarm.api.auth.config import get_auth_config
from swarm.api.auth.security import create_access_token, hash_password
from swarm.database.models.user import AuthProvider, User, UserRole

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DATABASE_URL = os.environ["SWARM_DATABASE_URL"]


@pytest.fixture(scope="session")
def event_loop_policy():
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


FEATURE_FLAG_SEEDS = [
    ("agent_tech_support", "Enable the tech support agent"),
    ("agent_sales", "Enable the sales agent"),
    ("agent_project_manager", "Enable the project manager agent"),
    ("agent_marketing", "Enable the marketing agent"),
]


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _migrate_database():
    engine = create_async_engine(DATABASE_URL, future=True)
    async with engine.begin() as conn:
        await conn.exec_driver_sql("DROP SCHEMA public CASCADE")
        await conn.exec_driver_sql("CREATE SCHEMA public")
    await engine.dispose()

    cfg = AlembicConfig(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", DATABASE_URL)
    await asyncio.to_thread(command.upgrade, cfg, "head")
    yield


@pytest_asyncio.fixture(scope="session")
async def _engine():
    engine = create_async_engine(DATABASE_URL, future=True)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(_engine) -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(_engine, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest_asyncio.fixture(autouse=True)
async def _reset_state(_engine):
    yield
    async with _engine.begin() as conn:
        tables = [t for t in SQLModel.metadata.sorted_tables if t.name != "alembic_version"]
        names = ", ".join(f'"{t.name}"' for t in tables)
        await conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
        for key, description in FEATURE_FLAG_SEEDS:
            await conn.execute(
                text(
                    "INSERT INTO feature_flag (key, enabled, description) "
                    "VALUES (:k, true, :d) ON CONFLICT (key) DO NOTHING"
                ),
                {"k": key, "d": description},
            )

    import redis.asyncio as redis_asyncio

    client = redis_asyncio.Redis(
        host=os.environ.get("SWARM_REDIS_HOST", "localhost"),
        port=int(os.environ.get("SWARM_REDIS_PORT", "56379")),
        password=os.environ.get("SWARM_REDIS_PASSWORD", "testpassword"),
    )
    try:
        await client.flushdb()
    finally:
        await client.aclose()


@pytest_asyncio.fixture
async def app_instance():
    from swarm.api.routes.main import app

    async with LifespanManager(app, startup_timeout=120) as manager:
        yield manager.app


@pytest_asyncio.fixture
async def client(app_instance) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def _make_user(db_session: AsyncSession, *, email: str, role: UserRole, password: str = "Password123!") -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        display_name=email.split("@")[0],
        role=role,
        is_active=True,
        email_verified=True,
        auth_provider=AuthProvider.LOCAL,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def user(db_session: AsyncSession) -> User:
    return await _make_user(db_session, email="user@example.com", role=UserRole.USER)


@pytest_asyncio.fixture
async def admin(db_session: AsyncSession) -> User:
    return await _make_user(db_session, email="admin@example.com", role=UserRole.ADMIN)


@pytest_asyncio.fixture
async def platform_admin(db_session: AsyncSession) -> User:
    return await _make_user(db_session, email="super@example.com", role=UserRole.PLATFORM_ADMIN)


def authenticate(client: AsyncClient, user: User) -> AsyncClient:
    token = create_access_token(str(user.id), user.role.value)
    client.cookies.set(get_auth_config().cookie_name, token)
    return client


@pytest_asyncio.fixture
async def user_client(app_instance, user: User) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield authenticate(ac, user)


@pytest_asyncio.fixture
async def admin_client(app_instance, admin: User) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield authenticate(ac, admin)


@pytest_asyncio.fixture
async def platform_admin_client(app_instance, platform_admin: User) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield authenticate(ac, platform_admin)
