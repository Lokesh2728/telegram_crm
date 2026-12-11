"""Pytest configuration, fixtures, and mocks."""

import asyncio
import os
import shutil
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.core.database import get_db_session
from app.main import create_application
from app.managers.telegram_client_manager import TelegramClientManager, get_telegram_client_manager
from app.models.base import Base

TEST_SESSION_DIR = Path("./tests/test_sessions")


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Create test application settings with in-memory SQLite."""
    return Settings(
        APP_ENV="testing",
        DEBUG=True,
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        TELEGRAM_API_ID=123456,
        TELEGRAM_API_HASH="0123456789abcdef0123456789abcdef",
        SESSION_STORAGE_DIR=str(TEST_SESSION_DIR),
        RATE_LIMIT_LOGIN_PER_MINUTE=20,
    )


@pytest_asyncio.fixture
async def test_db_engine(test_settings: Settings):
    """Create test SQLite async engine with all tables."""
    engine = create_async_engine(
        test_settings.DATABASE_URL,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated database session per test."""
    session_maker = async_sessionmaker(
        bind=test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_maker() as session:
        yield session
        await session.rollback()


@pytest.fixture
def mock_telethon_user():
    """Mock Telethon User instance."""
    user = MagicMock()
    user.id = 987654321
    user.first_name = "Test"
    user.last_name = "TelegramUser"
    user.username = "test_telegram_user"
    user.phone = "+12025550143"
    return user


@pytest.fixture
def mock_sent_code():
    """Mock Telethon SentCode response."""
    code = MagicMock()
    code.phone_code_hash = "mock_hash_123456"
    code.timeout = 120
    code.type = MagicMock()
    return code


@pytest_asyncio.fixture
async def mock_client_manager(test_settings: Settings, mock_sent_code, mock_telethon_user):
    """Create a TelegramClientManager with mocked Telethon client."""
    TEST_SESSION_DIR.mkdir(parents=True, exist_ok=True)
    manager = TelegramClientManager(settings=test_settings)

    # Helper to create a pre-configured mock client
    mock_client = AsyncMock()
    mock_client.is_connected = MagicMock(return_value=True)
    mock_client.is_user_authorized = AsyncMock(return_value=False)
    mock_client.connect = AsyncMock()
    mock_client.disconnect = AsyncMock()
    mock_client.send_code_request = AsyncMock(return_value=mock_sent_code)
    mock_client.sign_in = AsyncMock(return_value=mock_telethon_user)
    mock_client.get_me = AsyncMock(return_value=mock_telethon_user)

    manager._mock_client = mock_client

    # Override get_or_create_client to return mock
    async def fake_get_or_create(phone: str, session_name: Any = None):
        manager._clients[phone] = mock_client
        return mock_client

    manager.get_or_create_client = fake_get_or_create  # type: ignore

    yield manager

    await manager.shutdown_all()
    if TEST_SESSION_DIR.exists():
        shutil.rmtree(TEST_SESSION_DIR, ignore_errors=True)


@pytest_asyncio.fixture
async def async_client(
    db_session: AsyncSession,
    mock_client_manager: TelegramClientManager,
) -> AsyncGenerator[AsyncClient, None]:
    """Test HTTP client with dependency overrides for DB and TelegramClientManager."""
    app = create_application()

    async def override_get_db():
        yield db_session

    def override_client_manager():
        return mock_client_manager

    app.dependency_overrides[get_db_session] = override_get_db
    app.dependency_overrides[get_telegram_client_manager] = override_client_manager

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()

