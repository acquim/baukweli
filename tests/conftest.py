"""Pytest configuration and fixtures."""

import asyncio
import uuid
from collections.abc import AsyncGenerator, Generator
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY as PG_ARRAY
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_async_session
from src.main import app

# Test database URLs (using SQLite for unit tests)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"
TEST_DATABASE_URL_SYNC = "sqlite:///:memory:"


# --- SQLite compatibility: compile PostgreSQL types as SQLite equivalents ---
from sqlalchemy.ext.compiler import compiles


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(element, compiler, **kw):
    return "JSON"


@compiles(PG_ARRAY, "sqlite")
def _compile_pg_array_sqlite(element, compiler, **kw):
    return "TEXT"


@compiles(sa.ARRAY, "sqlite")
def _compile_array_sqlite(element, compiler, **kw):
    return "TEXT"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def async_session() -> AsyncGenerator[AsyncSession, None]:
    """Create async database session for testing."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


# Alias for instructions compatibility
@pytest_asyncio.fixture
async def session(async_session: AsyncSession) -> AsyncGenerator[AsyncSession, None]:
    """Alias for async_session."""
    yield async_session


@pytest.fixture
def test_app():
    """Return the FastAPI app instance for testing."""
    return app


@pytest_asyncio.fixture
async def client(async_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create async HTTP client for API testing (no auth override)."""

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_async_session] = override_get_session

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def test_org(async_session: AsyncSession):
    """Create a test organization."""
    from src.models.organization import Organization

    org = Organization(
        id=uuid.UUID("00000000-0000-4000-a000-000000000099"),
        name="Test Organization",
        slug="test-org",
    )
    async_session.add(org)
    await async_session.flush()
    return org


@pytest_asyncio.fixture
async def test_user(async_session: AsyncSession, test_org):
    """Create a test user."""
    from src.models.user import User, UserRole

    user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000098"),
        auth0_sub="test|user123",
        email="test@example.com",
        name="Test User",
        role=UserRole.ADMIN,
        org_id=test_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    # Attach org relationship
    user.organization = test_org
    return user


@pytest_asyncio.fixture
async def auth_client(
    async_session: AsyncSession, test_user
) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client with auth dependency overridden."""
    from src.core.auth import get_current_user

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    async def override_get_current_user():
        return test_user

    app.dependency_overrides[get_async_session] = override_get_session
    app.dependency_overrides[get_current_user] = override_get_current_user

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_async_session, None)


@pytest_asyncio.fixture
async def viewer_user(async_session: AsyncSession, test_org):
    """Create a test user with VIEWER role."""
    from src.models.user import User, UserRole

    user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000090"),
        auth0_sub="test|viewer",
        email="viewer@example.com",
        name="Viewer User",
        role=UserRole.VIEWER,
        org_id=test_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = test_org
    return user


@pytest_asyncio.fixture
async def inspector_user(async_session: AsyncSession, test_org):
    """Create a test user with CARETAKER role."""
    from src.models.user import User, UserRole

    user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000091"),
        auth0_sub="test|inspector",
        email="inspector@example.com",
        name="Inspector User",
        role=UserRole.CARETAKER,
        org_id=test_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = test_org
    return user


@pytest_asyncio.fixture
async def manager_user(async_session: AsyncSession, test_org):
    """Create a test user with PM role."""
    from src.models.user import User, UserRole

    user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000092"),
        auth0_sub="test|manager",
        email="manager@example.com",
        name="Manager User",
        role=UserRole.PM,
        org_id=test_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = test_org
    return user


@pytest_asyncio.fixture
async def auditor_user(async_session: AsyncSession, test_org):
    """Create a test user with AUDITOR role."""
    from src.models.user import User, UserRole

    user = User(
        id=uuid.UUID("00000000-0000-4000-a000-000000000093"),
        auth0_sub="test|auditor",
        email="auditor@example.com",
        name="Auditor User",
        role=UserRole.AUDITOR,
        org_id=test_org.id,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    user.organization = test_org
    return user


@pytest_asyncio.fixture
async def make_auth_client(async_session: AsyncSession):
    """Factory fixture: creates an AsyncClient with auth overridden for a given user."""
    from src.core.auth import get_current_user

    clients: list[AsyncClient] = []

    async def _make(user):
        async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
            yield async_session

        async def override_get_current_user():
            return user

        app.dependency_overrides[get_async_session] = override_get_session
        app.dependency_overrides[get_current_user] = override_get_current_user

        ac = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        )
        clients.append(ac)
        return ac

    yield _make

    # Cleanup: close all clients and remove overrides
    for ac in clients:
        await ac.aclose()
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(get_async_session, None)


@pytest_asyncio.fixture
async def scim_token(async_session: AsyncSession, test_org):
    """Create a SCIM token for the test organization.

    Returns a dict with 'raw' (plaintext) and 'model' (ScimToken).
    """
    from src.core.scim_auth import generate_token, hash_token
    from src.models.scim_token import ScimToken

    raw_token = generate_token()
    token = ScimToken(
        org_id=test_org.id,
        token_hash=hash_token(raw_token),
        description="Test SCIM token",
        is_active=True,
    )
    async_session.add(token)
    await async_session.flush()
    return {"raw": raw_token, "model": token}


@pytest_asyncio.fixture
async def scim_client(
    async_session: AsyncSession, scim_token
) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client with SCIM Bearer token header (no JWT auth override)."""

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_async_session] = override_get_session

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": f"Bearer {scim_token['raw']}"},
    ) as ac:
        yield ac

    app.dependency_overrides.pop(get_async_session, None)


@pytest.fixture
def sample_immoware24_csv() -> bytes:
    """Sample Immoware24 CSV data."""
    return """Belegnummer;Objektnr;Einheit;Beschreibung;Gewerk;Erstellt am;Status;Adresse;Name;Telefon
12345;OBJ001;WE01;Starke Schimmelbildung hinter dem Kleiderschrank im Schlafzimmer;Sanitaer;15.01.2024 10:30;Offen;Musterstrasse 1, 12345 Berlin;Max Mustermann;+49 30 1234567
12346;OBJ001;WE02;Der Heizkoerper im Bad wird nicht warm, Thermostatventil defekt;Heizung;16.01.2024 14:00;Offen;Musterstrasse 1, 12345 Berlin;Anna Schmidt;0171 9876543
12347;OBJ002;;Feuchtigkeitsschaden an der Fassade durch defekte Dachrinne;Dach;17.01.2024 09:15;In Bearbeitung;Beispielweg 5, 54321 Muenchen;Peter Weber;
""".encode("utf-8")


@pytest.fixture
def sample_haufe_csv() -> bytes:
    """Sample Haufe CSV data."""
    return """Ticket-ID;Objekt-Nr;Einheit-Nr;Beschreibung;Kategorie;Erstellt am;Status;Adresse;Melder;Telefon;E-Mail
H-001;HAU001;W1;Flackerndes Licht im Treppenhaus und lose Steckdose in Wohnung;Elektro;18.01.2024;Neu;Testplatz 10, 80331 Muenchen;Klaus Meier;089 5551234;klaus@example.com
H-002;HAU001;W2;Abwasserrueckstau in Grundleitung, Wasser im Aufzugsschacht;Sanitaer;19.01.2024;Neu;Testplatz 10, 80331 Muenchen;Maria Huber;0172 3334455;maria.huber@test.de
""".encode("utf-8")


@pytest.fixture
def german_test_cases() -> list[dict[str, Any]]:
    """German edge case test data."""
    return [
        {
            "input": "Starke Schimmelbildung hinter dem Kleiderschrank, Mieter droht mit Mietminderung",
            "expected": "LEGAL_MOLD",
            "challenge": "Compound word 'Schimmelbildung' + legal term",
        },
        {
            "input": "Der Heizkörper im Bad wird nicht warm, Thermostatventil scheint defekt zu sein",
            "expected": "MEP_HEATING",
            "challenge": "Technical compounds 'Heizkörper', 'Thermostatventil'",
        },
        {
            "input": "Feuchtigkeitsschaden an der Fassade durch defekte Dachrinne verursacht",
            "expected": "STRUCTURAL_ROOF",
            "challenge": "Root cause (Dachrinne) > symptom location (Fassade)",
        },
        {
            "input": "Flackerndes Licht im Treppenhaus und lose Steckdose im Flur",
            "expected": "MEP_ELECTRIC",
            "challenge": "Multiple keywords 'Flackerndes Licht', 'Steckdose'",
        },
        {
            "input": "Abwasserrückstau in Grundleitung, Wasser steht im Aufzugsschacht",
            "expected": "MEP_PLUMBING",
            "challenge": "Plumbing > Elevator priority (Abwasserrückstau > Aufzugsschacht)",
        },
    ]
