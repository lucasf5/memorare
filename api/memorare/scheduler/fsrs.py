"""FSRS (Free Spaced Repetition Scheduler), version 5.

A pure implementation: no I/O, no clock, no database. Every function takes the
current time explicitly, so the same inputs always give the same schedule and
the whole module can be tested exhaustively.

The model tracks three numbers per card:

* **stability** (S): days until the probability of recall falls to 90%;
* **difficulty** (D): from 1 (easy) to 10 (hard), how much S grows on success;
* **retrievability** (R): the probability of recalling the card *now*,
  derived from S and the days elapsed since the last review.

Intervals are chosen so that R will equal the desired retention (0.9 by
default) on the due date. Formulas and default weights follow the reference
FSRS-5 description by the open-spaced-repetition project.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import IntEnum

DECAY = -0.5
FACTOR = 0.9 ** (1 / DECAY) - 1  # 19/81: makes R(S, S) == 0.9

DEFAULT_WEIGHTS: tuple[float, ...] = (
    0.40255, 1.18385, 3.173, 15.69105, 7.1949, 0.5345, 1.4604, 0.0046, 1.54575, 0.1192,
    1.01925, 1.9395, 0.11, 0.29605, 2.2698, 0.2315, 2.9898, 0.51655, 0.6621,
)  # fmt: skip


class Grade(IntEnum):
    """How well the learner recalled the card."""

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4


class State(IntEnum):
    """Where a card is in its life cycle."""

    NEW = 0
    LEARNING = 1
    REVIEW = 2
    RELEARNING = 3


@dataclass(frozen=True, slots=True)
class Parameters:
    """Tunable knobs of the scheduler."""

    weights: tuple[float, ...] = DEFAULT_WEIGHTS
    desired_retention: float = 0.9
    maximum_interval_days: int = 36500
    learning_steps: tuple[timedelta, ...] = (timedelta(minutes=1), timedelta(minutes=10))
    relearning_steps: tuple[timedelta, ...] = (timedelta(minutes=10),)

    def __post_init__(self) -> None:
        if len(self.weights) != len(DEFAULT_WEIGHTS):
            raise ValueError(f"FSRS-5 needs {len(DEFAULT_WEIGHTS)} weights, got {len(self.weights)}")
        if not 0.7 <= self.desired_retention <= 0.99:
            raise ValueError("desired_retention must be between 0.7 and 0.99")


@dataclass(frozen=True, slots=True)
class CardState:
    """Scheduling data of a card. Immutable: reviews return a new instance."""

    state: State = State.NEW
    stability: float = 0.0
    difficulty: float = 0.0
    due: datetime | None = None
    last_review: datetime | None = None
    step: int = 0
    reps: int = 0
    lapses: int = 0
    scheduled_days: int = 0


# ---- model formulas ---------------------------------------------------------


def retrievability(elapsed_days: float, stability: float) -> float:
    """Probability of recall after ``elapsed_days`` for a memory of ``stability``.

    ``R(t, S) = (1 + FACTOR * t / S) ** DECAY``. It is 1 right after a review,
    exactly 0.9 when ``t == S`` and decays towards 0 as time passes.
    """
    if stability <= 0:
        return 0.0
    return float((1 + FACTOR * max(elapsed_days, 0.0) / stability) ** DECAY)


def interval_days(stability: float, params: Parameters) -> int:
    """Whole days until retrievability reaches the desired retention."""
    raw = stability / FACTOR * (params.desired_retention ** (1 / DECAY) - 1)
    return int(min(max(round(raw), 1), params.maximum_interval_days))


def initial_stability(grade: Grade, w: tuple[float, ...]) -> float:
    """S0: the first four weights are the stability after each first grade."""
    return max(w[grade - 1], 0.1)


def initial_difficulty(grade: Grade, w: tuple[float, ...]) -> float:
    """D0(G) = w4 - e^(w5 * (G - 1)) + 1, clamped to [1, 10]."""
    return _clamp_difficulty(w[4] - math.exp(w[5] * (grade - 1)) + 1)


def next_difficulty(difficulty: float, grade: Grade, w: tuple[float, ...]) -> float:
    """Move D by the grade, damped near 10, then revert slightly towards D0(Easy)."""
    delta = -w[6] * (grade - 3)
    damped = difficulty + delta * (10 - difficulty) / 9
    reverted = w[7] * initial_difficulty(Grade.EASY, w) + (1 - w[7]) * damped
    return _clamp_difficulty(reverted)


def recall_stability(
    difficulty: float, stability: float, r: float, grade: Grade, w: tuple[float, ...]
) -> float:
    """New stability after a successful recall (Hard, Good or Easy).

    Growth is larger for easy cards (low D), for weak memories (low S) and for
    reviews done when the memory was already fading (low R).
    """
    hard_penalty = w[15] if grade == Grade.HARD else 1.0
    easy_bonus = w[16] if grade == Grade.EASY else 1.0
    growth = math.exp(w[8]) * (11 - difficulty) * stability ** -w[9] * (math.exp(w[10] * (1 - r)) - 1)
    return float(stability * (1 + growth * hard_penalty * easy_bonus))


def forget_stability(difficulty: float, stability: float, r: float, w: tuple[float, ...]) -> float:
    """New stability after a lapse (Again). Never higher than before."""
    raw = w[11] * difficulty ** -w[12] * ((stability + 1) ** w[13] - 1) * math.exp(w[14] * (1 - r))
    return float(max(min(raw, stability), 0.1))


def short_term_stability(stability: float, grade: Grade, w: tuple[float, ...]) -> float:
    """Same-day review: S * e^(w17 * (G - 3 + w18))."""
    return max(stability * math.exp(w[17] * (grade - 3 + w[18])), 0.1)


def _clamp_difficulty(value: float) -> float:
    return min(max(value, 1.0), 10.0)


# ---- scheduling ---------------------------------------------------------------


class Scheduler:
    """Applies a grade to a card and decides when it is due again."""

    def __init__(self, params: Parameters | None = None) -> None:
        self.params = params or Parameters()

    def review(self, card: CardState, grade: Grade, now: datetime) -> CardState:
        """Return the card's state after being graded at ``now``."""
        w = self.params.weights
        if card.state == State.NEW:
            stability = initial_stability(grade, w)
            difficulty = initial_difficulty(grade, w)
        else:
            elapsed = _elapsed_days(card.last_review, now)
            difficulty = next_difficulty(card.difficulty, grade, w)
            if elapsed < 1 and card.state in (State.LEARNING, State.RELEARNING):
                stability = short_term_stability(card.stability, grade, w)
            else:
                r = retrievability(elapsed, card.stability)
                stability = (
                    forget_stability(card.difficulty, card.stability, r, w)
                    if grade == Grade.AGAIN
                    else recall_stability(card.difficulty, card.stability, r, grade, w)
                )

        base = replace(card, stability=stability, difficulty=difficulty, last_review=now, reps=card.reps + 1)
        if card.state in (State.NEW, State.LEARNING):
            return self._step(base, grade, now, self.params.learning_steps, State.LEARNING)
        if card.state == State.RELEARNING:
            return self._step(base, grade, now, self.params.relearning_steps, State.RELEARNING)
        if grade == Grade.AGAIN:
            lapsed = replace(base, lapses=card.lapses + 1)
            return self._step(
                lapsed, grade, now, self.params.relearning_steps, State.RELEARNING, entering=True
            )
        return self._graduate(base, now)

    def preview(self, card: CardState, now: datetime) -> dict[Grade, CardState]:
        """The outcome of every grade, for labelling the answer buttons.

        Review intervals are kept in order (Hard <= Good < Easy) so the buttons
        never contradict each other.
        """
        outcomes = {grade: self.review(card, grade, now) for grade in Grade}
        if card.state != State.REVIEW:
            return outcomes
        hard, good, easy = outcomes[Grade.HARD], outcomes[Grade.GOOD], outcomes[Grade.EASY]
        hard_days = min(hard.scheduled_days, good.scheduled_days)
        good_days = max(good.scheduled_days, hard_days + 1)
        easy_days = max(easy.scheduled_days, good_days + 1)
        outcomes[Grade.HARD] = _with_interval(hard, now, hard_days)
        outcomes[Grade.GOOD] = _with_interval(good, now, good_days)
        outcomes[Grade.EASY] = _with_interval(easy, now, easy_days)
        return outcomes

    def _step(
        self,
        card: CardState,
        grade: Grade,
        now: datetime,
        steps: tuple[timedelta, ...],
        state: State,
        *,
        entering: bool = False,
    ) -> CardState:
        """Walk the short learning steps; Easy, or Good on the last step, graduates."""
        if grade == Grade.EASY or not steps:
            return self._graduate(card, now)
        if grade == Grade.AGAIN or entering:
            return replace(card, state=state, step=0, due=now + steps[0], scheduled_days=0)
        if grade == Grade.HARD:
            current = steps[min(card.step, len(steps) - 1)]
            delay = (steps[0] + steps[1]) / 2 if card.step == 0 and len(steps) > 1 else current
            return replace(card, state=state, due=now + delay, scheduled_days=0)
        next_step = card.step + 1
        if next_step >= len(steps):
            return self._graduate(card, now)
        return replace(card, state=state, step=next_step, due=now + steps[next_step], scheduled_days=0)

    def _graduate(self, card: CardState, now: datetime) -> CardState:
        days = interval_days(card.stability, self.params)
        return _with_interval(replace(card, state=State.REVIEW, step=0), now, days)


def _with_interval(card: CardState, now: datetime, days: int) -> CardState:
    return replace(card, scheduled_days=days, due=now + timedelta(days=days))


def _elapsed_days(last_review: datetime | None, now: datetime) -> float:
    if last_review is None:
        return 0.0
    return max((now - last_review).total_seconds() / 86400, 0.0)
