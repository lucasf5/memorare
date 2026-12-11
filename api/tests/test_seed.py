from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select

from memorare.db import Database
from memorare.models import Card, ReviewLog, User
from memorare.scheduler import State
from memorare.seed import HISTORY_DAYS, SAMPLE, seed

NOW = datetime(2026, 3, 2, 12, 0, tzinfo=UTC)


async def test_seed_creates_a_demo_account_with_history(database: Database) -> None:
    await seed(database, now=NOW)

    async with database.sessions() as session:
        cards = list(await session.scalars(select(Card)))
        logs = list(await session.scalars(select(ReviewLog)))

    assert len(cards) == len(SAMPLE)
    assert logs
    assert all(NOW - timedelta(days=HISTORY_DAYS + 1) < log.reviewed_at < NOW for log in logs)
    assert any(card.state == State.NEW for card in cards)
    assert any(card.state == State.REVIEW for card in cards)
    assert {log.reviewed_at.date() for log in logs} >= {(NOW - timedelta(days=1)).date()}


async def _grades(database: Database) -> list[tuple[int, int]]:
    async with database.sessions() as session:
        logs = await session.scalars(select(ReviewLog).order_by(ReviewLog.id))
        return [(log.card_id, log.grade) for log in logs]


async def test_seed_is_idempotent(database: Database) -> None:
    await seed(database, now=NOW)
    first = await _grades(database)

    await seed(database, now=NOW)

    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(User)) == 1
    assert await _grades(database) == first


async def test_seed_history_is_the_same_on_every_install(database: Database, tmp_path: Path) -> None:
    other = Database(f"sqlite+aiosqlite:///{tmp_path / 'other.db'}")
    await other.create_all()
    try:
        await seed(database, now=NOW)
        await seed(other, now=NOW)
        assert await _grades(other) == await _grades(database)
    finally:
        await other.dispose()
