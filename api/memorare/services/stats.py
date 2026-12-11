"""Study statistics computed from review logs and card schedules."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from memorare.scheduler import Grade, State
from memorare.schemas import DayCount, Stats

HISTORY_DAYS = 30
FORECAST_DAYS = 14


def build_stats(
    reviews: Sequence[tuple[datetime, int, int]],
    cards: Sequence[tuple[int, datetime]],
    now: datetime,
    tz: ZoneInfo,
) -> Stats:
    """Aggregate reviews and cards into the dashboard numbers.

    ``reviews`` are ``(reviewed_at, grade, state_before)`` within the last
    30 days; ``cards`` are ``(state, due)``. Days follow the learner's time
    zone, so "today" means today where they are.
    """
    today = now.astimezone(tz).date()
    first = today - timedelta(days=HISTORY_DAYS - 1)

    per_day = Counter(r[0].astimezone(tz).date() for r in reviews)
    reviews_by_day = [_day(first + timedelta(days=i), per_day) for i in range(HISTORY_DAYS)]

    mature = [r for r in reviews if r[2] == State.REVIEW]
    retention = (sum(1 for r in mature if r[1] != Grade.AGAIN) / len(mature)) if mature else None

    due_per_day: Counter[date] = Counter()
    for state, due in cards:
        if state == State.NEW:
            continue
        due_per_day[max(due.astimezone(tz).date(), today)] += 1
    forecast = [_day(today + timedelta(days=i), due_per_day) for i in range(FORECAST_DAYS)]

    states = Counter(State(c[0]).name.lower() for c in cards)
    return Stats(
        reviews_by_day=reviews_by_day,
        forecast=forecast,
        retention=retention,
        reviews_30d=len(reviews),
        cards_by_state={s.name.lower(): states.get(s.name.lower(), 0) for s in State},
        total_cards=len(cards),
    )


def _day(d: date, counts: Counter[date]) -> DayCount:
    return DayCount(date=d.isoformat(), count=counts.get(d, 0))
