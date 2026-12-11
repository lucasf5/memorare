"""Request and response bodies of the HTTP API."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from memorare.scheduler import Grade, State

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Side = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth2 token type, not a secret


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str


class DeckIn(BaseModel):
    name: Name
    description: str = Field(default="", max_length=1000)


class DeckPatch(BaseModel):
    name: Name | None = None
    description: str | None = Field(default=None, max_length=1000)


class DeckOut(BaseModel):
    id: int
    name: str
    description: str
    total: int
    due: int
    new: int
    created_at: datetime


class CardIn(BaseModel):
    front: Side
    back: Side
    tags: list[Tag] = Field(default_factory=list, max_length=20)

    @field_validator("tags")
    @classmethod
    def unique_tags(cls, tags: list[str]) -> list[str]:
        return list(dict.fromkeys(t.lower() for t in tags))


class CardPatch(BaseModel):
    front: Side | None = None
    back: Side | None = None
    tags: list[Tag] | None = Field(default=None, max_length=20)

    @field_validator("tags")
    @classmethod
    def unique_tags(cls, tags: list[str] | None) -> list[str] | None:
        return None if tags is None else list(dict.fromkeys(t.lower() for t in tags))


class CardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    deck_id: int
    front: str
    back: str
    tags: list[str]
    state: State
    due: datetime
    reps: int
    lapses: int
    stability: float
    difficulty: float


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportResult(BaseModel):
    imported: int
    errors: list[ImportRowError]


class Intervals(BaseModel):
    """Seconds until the card is due again for each possible grade."""

    again: int
    hard: int
    good: int
    easy: int


class QueueItem(BaseModel):
    card: CardOut
    intervals: Intervals


class Queue(BaseModel):
    items: list[QueueItem]
    remaining: int


class ReviewIn(BaseModel):
    card_id: int
    grade: Grade


class ReviewOut(BaseModel):
    card: CardOut
    review_id: int


class DayCount(BaseModel):
    date: str
    count: int


class Stats(BaseModel):
    reviews_by_day: list[DayCount]
    forecast: list[DayCount]
    retention: float | None
    reviews_30d: int
    cards_by_state: dict[str, int]
    total_cards: int
