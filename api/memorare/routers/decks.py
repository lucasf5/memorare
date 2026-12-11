"""Decks and their cards, always scoped to the current user."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from sqlalchemy import case, func, or_, select

from memorare.models import Card, Deck
from memorare.routers.deps import CurrentUser, Now, Session
from memorare.scheduler import State
from memorare.schemas import (
    CardIn,
    CardOut,
    CardPatch,
    DeckIn,
    DeckOut,
    DeckPatch,
    ImportResult,
    ImportRowError,
)
from memorare.services.csv_import import parse_cards

router = APIRouter(prefix="/api", tags=["decks"])

MAX_UPLOAD = 2 * 1024 * 1024


async def _own_deck(session: Session, user_id: int, deck_id: int) -> Deck:
    deck = await session.scalar(select(Deck).where(Deck.id == deck_id, Deck.user_id == user_id))
    if deck is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Baralho não encontrado.")
    return deck


async def _own_card(session: Session, user_id: int, card_id: int) -> Card:
    card = await session.scalar(select(Card).where(Card.id == card_id, Card.user_id == user_id))
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cartão não encontrado.")
    return card


async def _deck_out(session: Session, deck: Deck, now: Now) -> DeckOut:
    total, due, new = (
        await session.execute(
            select(
                func.count(Card.id),
                func.coalesce(func.sum(case((Card.due <= now, 1), else_=0)), 0),
                func.coalesce(func.sum(case((Card.state == State.NEW, 1), else_=0)), 0),
            ).where(Card.deck_id == deck.id)
        )
    ).one()
    return DeckOut(
        id=deck.id, name=deck.name, description=deck.description,
        total=total, due=due, new=new, created_at=deck.created_at,
    )  # fmt: skip


@router.get("/decks")
async def list_decks(user: CurrentUser, session: Session, now: Now) -> list[DeckOut]:
    decks = (
        await session.scalars(select(Deck).where(Deck.user_id == user.id).order_by(Deck.created_at))
    ).all()
    return [await _deck_out(session, d, now) for d in decks]


@router.post("/decks", status_code=status.HTTP_201_CREATED)
async def create_deck(body: DeckIn, user: CurrentUser, session: Session, now: Now) -> DeckOut:
    deck = Deck(user_id=user.id, name=body.name, description=body.description, created_at=now)
    session.add(deck)
    await session.commit()
    return await _deck_out(session, deck, now)


@router.get("/decks/{deck_id}")
async def get_deck(deck_id: int, user: CurrentUser, session: Session, now: Now) -> DeckOut:
    return await _deck_out(session, await _own_deck(session, user.id, deck_id), now)


@router.patch("/decks/{deck_id}")
async def update_deck(
    deck_id: int, body: DeckPatch, user: CurrentUser, session: Session, now: Now
) -> DeckOut:
    deck = await _own_deck(session, user.id, deck_id)
    if body.name is not None:
        deck.name = body.name
    if body.description is not None:
        deck.description = body.description
    await session.commit()
    return await _deck_out(session, deck, now)


@router.delete("/decks/{deck_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deck(deck_id: int, user: CurrentUser, session: Session) -> None:
    await session.delete(await _own_deck(session, user.id, deck_id))
    await session.commit()


@router.get("/decks/{deck_id}/cards")
async def list_cards(
    deck_id: int,
    user: CurrentUser,
    session: Session,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[CardOut]:
    """Cards of a deck, newest first; ``q`` searches front and back."""
    await _own_deck(session, user.id, deck_id)
    query = select(Card).where(Card.deck_id == deck_id, Card.user_id == user.id)
    if q:
        pattern = f"%{q.lower()}%"
        query = query.where(or_(func.lower(Card.front).like(pattern), func.lower(Card.back).like(pattern)))
    cards = (await session.scalars(query.order_by(Card.created_at.desc(), Card.id.desc()))).all()
    return [CardOut.model_validate(c) for c in cards]


@router.post("/decks/{deck_id}/cards", status_code=status.HTTP_201_CREATED)
async def create_card(deck_id: int, body: CardIn, user: CurrentUser, session: Session, now: Now) -> CardOut:
    await _own_deck(session, user.id, deck_id)
    card = Card(
        user_id=user.id,
        deck_id=deck_id,
        front=body.front,
        back=body.back,
        tags=body.tags,
        due=now,
        created_at=now,
    )
    session.add(card)
    await session.commit()
    return CardOut.model_validate(card)


@router.patch("/cards/{card_id}")
async def update_card(card_id: int, body: CardPatch, user: CurrentUser, session: Session) -> CardOut:
    card = await _own_card(session, user.id, card_id)
    for field in ("front", "back", "tags"):
        value = getattr(body, field)
        if value is not None:
            setattr(card, field, value)
    await session.commit()
    return CardOut.model_validate(card)


@router.delete("/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_card(card_id: int, user: CurrentUser, session: Session) -> None:
    await session.delete(await _own_card(session, user.id, card_id))
    await session.commit()


@router.post("/decks/{deck_id}/import")
async def import_cards(
    deck_id: int, user: CurrentUser, session: Session, now: Now, file: Annotated[UploadFile, File()]
) -> ImportResult:
    """Import a CSV. Valid rows are saved; invalid rows come back as errors."""
    await _own_deck(session, user.id, deck_id)
    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Arquivo maior que 2 MB.")
    parsed = parse_cards(raw)
    for c in parsed.cards:
        session.add(
            Card(
                user_id=user.id,
                deck_id=deck_id,
                front=c.front,
                back=c.back,
                tags=c.tags,
                due=now,
                created_at=now,
            )
        )
    await session.commit()
    return ImportResult(
        imported=len(parsed.cards),
        errors=[ImportRowError(row=row, message=msg) for row, msg in parsed.errors],
    )
