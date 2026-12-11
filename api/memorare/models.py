"""ORM models. Every row that belongs to a learner carries ``user_id``."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from memorare.db import Base, UTCDateTime
from memorare.scheduler import CardState, Grade, State


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class Deck(Base):
    __tablename__ = "decks"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    cards: Mapped[list[Card]] = relationship(
        back_populates="deck", cascade="all, delete-orphan", passive_deletes=True
    )


class Card(Base):
    __tablename__ = "cards"
    __table_args__ = (Index("ix_cards_user_due", "user_id", "due"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    deck_id: Mapped[int] = mapped_column(ForeignKey("decks.id", ondelete="CASCADE"), index=True)
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    state: Mapped[int] = mapped_column(Integer, default=State.NEW)
    stability: Mapped[float] = mapped_column(Float, default=0.0)
    difficulty: Mapped[float] = mapped_column(Float, default=0.0)
    step: Mapped[int] = mapped_column(Integer, default=0)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    scheduled_days: Mapped[int] = mapped_column(Integer, default=0)
    due: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_review: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    deck: Mapped[Deck] = relationship(back_populates="cards")

    def schedule(self) -> CardState:
        """The card's scheduling data as the pure scheduler sees it."""
        return CardState(
            state=State(self.state),
            stability=self.stability,
            difficulty=self.difficulty,
            due=self.due,
            last_review=self.last_review,
            step=self.step,
            reps=self.reps,
            lapses=self.lapses,
            scheduled_days=self.scheduled_days,
        )

    def apply(self, s: CardState) -> None:
        """Copy a scheduler result back onto the row."""
        self.state = int(s.state)
        self.stability = s.stability
        self.difficulty = s.difficulty
        self.step = s.step
        self.reps = s.reps
        self.lapses = s.lapses
        self.scheduled_days = s.scheduled_days
        self.last_review = s.last_review
        if s.due is not None:
            self.due = s.due

    def snapshot(self) -> dict[str, Any]:
        """Serializable copy of the schedule, kept in the review log for undo."""
        return {
            "state": self.state,
            "stability": self.stability,
            "difficulty": self.difficulty,
            "step": self.step,
            "reps": self.reps,
            "lapses": self.lapses,
            "scheduled_days": self.scheduled_days,
            "due": self.due.isoformat(),
            "last_review": self.last_review.isoformat() if self.last_review else None,
        }

    def restore(self, snap: dict[str, Any]) -> None:
        """Undo a review by putting a snapshot back."""
        self.state = int(snap["state"])
        self.stability = float(snap["stability"])
        self.difficulty = float(snap["difficulty"])
        self.step = int(snap["step"])
        self.reps = int(snap["reps"])
        self.lapses = int(snap["lapses"])
        self.scheduled_days = int(snap["scheduled_days"])
        self.due = datetime.fromisoformat(snap["due"])
        last = snap["last_review"]
        self.last_review = datetime.fromisoformat(last) if last else None


class ReviewLog(Base):
    __tablename__ = "review_logs"
    __table_args__ = (Index("ix_review_logs_user_time", "user_id", "reviewed_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.id", ondelete="CASCADE"), index=True)
    grade: Mapped[int] = mapped_column(Integer)
    state_before: Mapped[int] = mapped_column(Integer)
    reviewed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    scheduled_days: Mapped[int] = mapped_column(Integer, default=0)
    previous: Mapped[dict[str, Any]] = mapped_column(JSON)

    @property
    def recalled(self) -> bool:
        return self.grade != Grade.AGAIN
