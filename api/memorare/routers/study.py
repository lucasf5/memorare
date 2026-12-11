"""Study session: the due queue, grading and undo."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from memorare.models import Card, ReviewLog
from memorare.routers.deps import CurrentUser, Now, SchedulerDep, Session
from memorare.scheduler import Grade
from memorare.schemas import CardOut, Intervals, Queue, QueueItem, ReviewIn, ReviewOut

router = APIRouter(prefix="/api/study", tags=["study"])


@router.get("/queue")
async def queue(
    user: CurrentUser,
    session: Session,
    scheduler: SchedulerDep,
    now: Now,
    deck_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Queue:
    """Cards due now, oldest first, each with the interval every grade would give."""
    due = (Card.user_id == user.id, Card.due <= now)
    where = (*due, Card.deck_id == deck_id) if deck_id is not None else due
    cards = (await session.scalars(select(Card).where(*where).order_by(Card.due, Card.id).limit(limit))).all()
    remaining = await session.scalar(select(func.count(Card.id)).where(*where)) or 0
    items = []
    for card in cards:
        outcomes = scheduler.preview(card.schedule(), now)
        secs = {grade: _seconds_until(outcomes[grade].due, now) for grade in Grade}
        intervals = Intervals(
            again=secs[Grade.AGAIN], hard=secs[Grade.HARD], good=secs[Grade.GOOD], easy=secs[Grade.EASY]
        )
        items.append(QueueItem(card=CardOut.model_validate(card), intervals=intervals))
    return Queue(items=items, remaining=remaining)


def _seconds_until(due: datetime | None, now: datetime) -> int:
    return 0 if due is None else max(int((due - now).total_seconds()), 0)


@router.post("/review")
async def review(
    body: ReviewIn, user: CurrentUser, session: Session, scheduler: SchedulerDep, now: Now
) -> ReviewOut:
    """Grade a card: apply FSRS, store the log with a snapshot for undo."""
    card = await session.scalar(select(Card).where(Card.id == body.card_id, Card.user_id == user.id))
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cartão não encontrado.")
    log = ReviewLog(
        user_id=user.id,
        card_id=card.id,
        grade=int(body.grade),
        state_before=card.state,
        reviewed_at=now,
        previous=card.snapshot(),
    )
    result = scheduler.review(card.schedule(), body.grade, now)
    card.apply(result)
    log.scheduled_days = result.scheduled_days
    session.add(log)
    await session.commit()
    return ReviewOut(card=CardOut.model_validate(card), review_id=log.id)


@router.post("/undo")
async def undo(user: CurrentUser, session: Session) -> CardOut:
    """Revert the user's most recent review."""
    log = await session.scalar(
        select(ReviewLog)
        .where(ReviewLog.user_id == user.id)
        .order_by(ReviewLog.reviewed_at.desc(), ReviewLog.id.desc())
        .limit(1)
    )
    if log is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Não há revisão para desfazer.")
    card = await session.get(Card, log.card_id)
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cartão não encontrado.")
    card.restore(log.previous)
    await session.delete(log)
    await session.commit()
    return CardOut.model_validate(card)
