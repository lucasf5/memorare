from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from httpx import AsyncClient

from memorare.scheduler import Grade, State
from memorare.services.stats import FORECAST_DAYS, HISTORY_DAYS, build_stats
from tests.conftest import Clock, make_card, make_deck, signup

NOW = datetime(2026, 3, 2, 12, 0, tzinfo=UTC)


def test_build_stats_counts_days_retention_and_forecast() -> None:
    reviews = [
        (NOW - timedelta(hours=1), Grade.GOOD, State.REVIEW),
        (NOW - timedelta(hours=2), Grade.AGAIN, State.REVIEW),
        (NOW - timedelta(days=2), Grade.GOOD, State.NEW),
    ]
    cards = [
        (State.NEW, NOW),
        (State.REVIEW, NOW - timedelta(days=3)),
        (State.REVIEW, NOW + timedelta(days=2)),
        (State.LEARNING, NOW + timedelta(minutes=5)),
    ]
    s = build_stats(reviews, cards, NOW, ZoneInfo("UTC"))
    assert len(s.reviews_by_day) == HISTORY_DAYS
    assert s.reviews_by_day[-1].count == 2
    assert s.reviews_by_day[-3].count == 1
    assert s.retention == 0.5
    assert len(s.forecast) == FORECAST_DAYS
    assert s.forecast[0].count == 2
    assert s.forecast[2].count == 1
    assert s.cards_by_state == {"new": 1, "learning": 1, "review": 2, "relearning": 0}


def test_build_stats_uses_the_learner_time_zone() -> None:
    late_night = datetime(2026, 3, 2, 1, 30, tzinfo=UTC)
    s = build_stats([(late_night, Grade.GOOD, State.NEW)], [], NOW, ZoneInfo("America/Fortaleza"))
    assert s.reviews_by_day[-2].date == "2026-03-01"
    assert s.reviews_by_day[-2].count == 1


def test_build_stats_without_reviews_has_no_retention() -> None:
    assert build_stats([], [], NOW, ZoneInfo("UTC")).retention is None


async def test_stats_endpoint(client: AsyncClient, clock: Clock) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    card_id = await make_card(client, h, deck_id)
    await make_card(client, h, deck_id, "b")
    await client.post("/api/study/review", json={"card_id": card_id, "grade": 3}, headers=h)
    stats = (await client.get("/api/stats", params={"tz": "America/Sao_Paulo"}, headers=h)).json()
    assert stats["reviews_30d"] == 1
    assert stats["total_cards"] == 2
    assert stats["cards_by_state"]["new"] == 1
    bad_tz = await client.get("/api/stats", params={"tz": "Lua/Base"}, headers=h)
    assert bad_tz.status_code == 422


async def test_health(client: AsyncClient) -> None:
    assert (await client.get("/api/health")).json() == {"status": "ok"}
