"""Shared fixtures: an isolated app per test with a controllable clock."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from memorare.config import Settings
from memorare.db import Base, Database
from memorare.main import create_app
from memorare.routers.deps import get_now


class Clock:
    """A clock tests can move forward."""

    def __init__(self) -> None:
        self.now = datetime(2026, 3, 2, 12, 0, tzinfo=UTC)

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


@pytest.fixture
def clock() -> Clock:
    return Clock()


TEST_DATABASE_URL = os.environ.get("MEMORARE_TEST_DATABASE_URL")
"""Run the suite against PostgreSQL by pointing this at an empty database."""


@pytest.fixture
async def database(tmp_path: Path) -> AsyncIterator[Database]:
    db = Database(TEST_DATABASE_URL or f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    await db.create_all()
    yield db
    if TEST_DATABASE_URL:
        async with db.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await db.dispose()


@pytest.fixture
async def client(database: Database, clock: Clock) -> AsyncIterator[AsyncClient]:
    settings = Settings(
        database_url="sqlite+aiosqlite://",
        jwt_secret="test-secret-with-at-least-32-bytes!!",
        log_level="WARNING",
    )
    app = create_app(settings, database)
    app.state.settings = settings
    app.state.db = database
    app.dependency_overrides[get_now] = lambda: clock.now
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http


async def signup(client: AsyncClient, email: str = "ana@example.com") -> dict[str, str]:
    """Register a user and return the Authorization header."""
    response = await client.post("/api/auth/register", json={"email": email, "password": "senha-segura-1"})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def make_deck(client: AsyncClient, headers: dict[str, str], name: str = "Latim") -> int:
    response = await client.post("/api/decks", json={"name": name}, headers=headers)
    assert response.status_code == 201, response.text
    deck_id: int = response.json()["id"]
    return deck_id


async def make_card(client: AsyncClient, headers: dict[str, str], deck_id: int, front: str = "aqua") -> int:
    response = await client.post(
        f"/api/decks/{deck_id}/cards", json={"front": front, "back": "água"}, headers=headers
    )
    assert response.status_code == 201, response.text
    card_id: int = response.json()["id"]
    return card_id
