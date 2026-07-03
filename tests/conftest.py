import asyncio
import uuid
from urllib.parse import SplitResult, urlsplit, urlunsplit

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.db import Base, get_db
from app.core.security import hash_password
from app.domains.auth.models import PasswordResetToken, RefreshToken  # noqa: F401
from app.domains.departments.models import Department
from app.domains.roles.models import Role
from app.domains.users.models import User, user_roles  # noqa: F401
from app.main import app


def _split_db_name(url: str, db_name: str) -> str:
    parts: SplitResult = urlsplit(url)
    return urlunsplit(parts._replace(path=f"/{db_name}"))


_original_parts = urlsplit(settings.DATABASE_URL)
_TEST_DB_NAME = f"{_original_parts.path.lstrip('/')}_test"
TEST_DATABASE_URL = _split_db_name(settings.DATABASE_URL, _TEST_DB_NAME)
_ADMIN_DATABASE_URL = _split_db_name(settings.DATABASE_URL, "postgres")


def _asyncpg_dsn(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def _setup_test_database() -> None:
    conn = await asyncpg.connect(_asyncpg_dsn(_ADMIN_DATABASE_URL))
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{_TEST_DB_NAME}"')
        await conn.execute(f'CREATE DATABASE "{_TEST_DB_NAME}"')
    finally:
        await conn.close()

    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    asyncio.run(_setup_test_database())


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL)
    connection = await engine.connect()
    transaction = await connection.begin()
    session_factory = async_sessionmaker(
        bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    session = session_factory()

    yield session

    await session.close()
    await transaction.rollback()
    await connection.close()
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session):
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def department(db_session) -> Department:
    dept = Department(name=f"Dept-{uuid.uuid4().hex[:8]}")
    db_session.add(dept)
    await db_session.commit()
    await db_session.refresh(dept)
    return dept


@pytest_asyncio.fixture
async def admin_role(db_session) -> Role:
    role = Role(name="admin", description="Administrator")
    db_session.add(role)
    await db_session.commit()
    await db_session.refresh(role)
    return role


@pytest_asyncio.fixture
async def admin_user(db_session, department, admin_role) -> User:
    user = User(
        email="admin@example.com",
        full_name="Admin Test",
        hashed_password=hash_password("AdminPass1!"),
        department_id=department.id,
        must_change_password=False,
        roles=[admin_role],
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user
