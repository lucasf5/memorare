"""Dashboard statistics."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from memorare.models import Card, ReviewLog
from memorare.routers.deps import CurrentUser, Now, Session
from memorare.schemas import Stats
from memorare.services.stats import HISTORY_DAYS, build_stats

router = APIRouter(prefix="/api", tags=["stats"])


@router.get("/stats")
async def stats(
    user: CurrentUser,
    session: Session,
    now: Now,
    tz: Annotated[
        str, Query(max_length=64, description="Fuso IANA do estudante, ex.: America/Sao_Paulo")
    ] = "UTC",
    deck_id: int | None = None,
) -> Stats:
    """Reviews of the last 30 days, retention, cards by state and a 14-day forecast."""
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Fuso horário desconhecido.") from exc
    since = now - timedelta(days=HISTORY_DAYS + 1)
    review_q = select(ReviewLog.reviewed_at, ReviewLog.grade, ReviewLog.state_before).where(
        ReviewLog.user_id == user.id, ReviewLog.reviewed_at >= since
    )
    card_q = select(Card.state, Card.due).where(Card.user_id == user.id)
    if deck_id is not None:
        review_q = review_q.join(Card, Card.id == ReviewLog.card_id).where(Card.deck_id == deck_id)
        card_q = card_q.where(Card.deck_id == deck_id)
    reviews = [(r.reviewed_at, r.grade, r.state_before) for r in (await session.execute(review_q)).all()]
    cards = [(c.state, c.due) for c in (await session.execute(card_q)).all()]
    first_day = (now.astimezone(zone) - timedelta(days=HISTORY_DAYS - 1)).date()
    recent = [r for r in reviews if r[0].astimezone(zone).date() >= first_day]
    return build_stats(recent, cards, now, zone)
