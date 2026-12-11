"""Properties of the FSRS-5 scheduler."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from memorare.scheduler.fsrs import (
    DEFAULT_WEIGHTS,
    CardState,
    Grade,
    Parameters,
    Scheduler,
    State,
    forget_stability,
    initial_difficulty,
    initial_stability,
    interval_days,
    next_difficulty,
    recall_stability,
    retrievability,
)

NOW = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)
W = DEFAULT_WEIGHTS


def graduated(scheduler: Scheduler, grade: Grade = Grade.GOOD) -> CardState:
    """A card taken from new to review with two Good answers."""
    card = scheduler.review(CardState(), Grade.GOOD, NOW)
    card = scheduler.review(card, Grade.GOOD, NOW + timedelta(minutes=10))
    assert card.state == State.REVIEW
    return card


# ---- formulas -----------------------------------------------------------------


def test_retrievability_is_one_right_after_review() -> None:
    assert retrievability(0, 5) == pytest.approx(1.0)


def test_retrievability_is_ninety_percent_at_stability() -> None:
    for s in (0.5, 3, 42, 400):
        assert retrievability(s, s) == pytest.approx(0.9)


def test_retrievability_decreases_over_time() -> None:
    values = [retrievability(t, 10) for t in range(0, 200, 10)]
    assert values == sorted(values, reverse=True)


def test_retrievability_handles_zero_stability() -> None:
    assert retrievability(3, 0) == 0.0


def test_interval_matches_stability_at_default_retention() -> None:
    assert interval_days(10, Parameters()) == 10
    assert interval_days(100, Parameters()) == 100


def test_higher_retention_means_shorter_intervals() -> None:
    assert interval_days(30, Parameters(desired_retention=0.95)) < interval_days(30, Parameters())


def test_interval_is_bounded() -> None:
    params = Parameters(maximum_interval_days=365)
    assert interval_days(0.01, params) == 1
    assert interval_days(10_000, params) == 365


def test_initial_stability_grows_with_grade() -> None:
    values = [initial_stability(g, W) for g in Grade]
    assert values == sorted(values)


def test_initial_difficulty_falls_with_grade_and_stays_in_range() -> None:
    values = [initial_difficulty(g, W) for g in Grade]
    assert values == sorted(values, reverse=True)
    assert all(1 <= v <= 10 for v in values)


@pytest.mark.parametrize("d", [1.0, 5.0, 9.5])
def test_difficulty_moves_with_grade(d: float) -> None:
    again, good, easy = (next_difficulty(d, g, W) for g in (Grade.AGAIN, Grade.GOOD, Grade.EASY))
    assert again >= good >= easy
    assert all(1 <= v <= 10 for v in (again, good, easy))


def test_recall_grows_stability_and_easy_beats_good_beats_hard() -> None:
    s, d, r = 10.0, 5.0, 0.85
    hard, good, easy = (recall_stability(d, s, r, g, W) for g in (Grade.HARD, Grade.GOOD, Grade.EASY))
    assert s < hard < good < easy


def test_recall_grows_more_when_memory_had_faded() -> None:
    assert recall_stability(5, 10, 0.7, Grade.GOOD, W) > recall_stability(5, 10, 0.95, Grade.GOOD, W)


def test_recall_grows_more_for_easy_cards() -> None:
    assert recall_stability(2, 10, 0.9, Grade.GOOD, W) > recall_stability(9, 10, 0.9, Grade.GOOD, W)


@pytest.mark.parametrize("s", [0.5, 5, 50, 500])
def test_lapse_never_increases_stability(s: float) -> None:
    assert forget_stability(5, s, 0.8, W) <= s


# ---- parameters -----------------------------------------------------------------


def test_parameters_validate_weights_and_retention() -> None:
    with pytest.raises(ValueError, match="weights"):
        Parameters(weights=(1.0, 2.0))
    with pytest.raises(ValueError, match="retention"):
        Parameters(desired_retention=0.5)


# ---- scheduling ------------------------------------------------------------------


def test_new_card_again_enters_first_learning_step() -> None:
    card = Scheduler().review(CardState(), Grade.AGAIN, NOW)
    assert card.state == State.LEARNING
    assert card.due == NOW + timedelta(minutes=1)
    assert card.reps == 1


def test_new_card_good_walks_learning_steps_then_graduates() -> None:
    s = Scheduler()
    first = s.review(CardState(), Grade.GOOD, NOW)
    assert first.state == State.LEARNING
    assert first.due == NOW + timedelta(minutes=10)
    second = s.review(first, Grade.GOOD, NOW + timedelta(minutes=10))
    assert second.state == State.REVIEW
    assert second.scheduled_days >= 1


def test_new_card_easy_graduates_immediately() -> None:
    card = Scheduler().review(CardState(), Grade.EASY, NOW)
    assert card.state == State.REVIEW
    assert card.scheduled_days >= 1


def test_hard_on_first_step_waits_between_steps() -> None:
    card = Scheduler().review(CardState(), Grade.HARD, NOW)
    assert card.due is not None
    assert NOW + timedelta(minutes=1) < card.due < NOW + timedelta(minutes=10)


def test_good_reviews_on_time_make_intervals_grow() -> None:
    s = Scheduler()
    card = graduated(s)
    intervals = []
    for _ in range(6):
        assert card.due is not None
        card = s.review(card, Grade.GOOD, card.due)
        intervals.append(card.scheduled_days)
    assert intervals == sorted(intervals)
    assert intervals[-1] > intervals[0] * 4


def test_lapse_goes_to_relearning_and_counts() -> None:
    s = Scheduler()
    card = graduated(s)
    assert card.due is not None
    lapsed = s.review(card, Grade.AGAIN, card.due)
    assert lapsed.state == State.RELEARNING
    assert lapsed.lapses == 1
    assert lapsed.stability <= card.stability
    assert lapsed.due == card.due + timedelta(minutes=10)


def test_relearning_good_returns_to_review() -> None:
    s = Scheduler()
    card = graduated(s)
    assert card.due is not None
    lapsed = s.review(card, Grade.AGAIN, card.due)
    assert lapsed.due is not None
    back = s.review(lapsed, Grade.GOOD, lapsed.due)
    assert back.state == State.REVIEW


def test_review_is_deterministic() -> None:
    s = Scheduler()
    a = s.review(graduated(s), Grade.HARD, NOW + timedelta(days=4))
    b = s.review(graduated(s), Grade.HARD, NOW + timedelta(days=4))
    assert a == b


def test_review_does_not_mutate_input() -> None:
    card = CardState()
    Scheduler().review(card, Grade.GOOD, NOW)
    assert card == CardState()


def test_preview_orders_review_intervals() -> None:
    s = Scheduler()
    card = graduated(s)
    assert card.due is not None
    for delay in (0, 3, 30):
        outcomes = s.preview(card, card.due + timedelta(days=delay))
        hard, good, easy = (outcomes[g].scheduled_days for g in (Grade.HARD, Grade.GOOD, Grade.EASY))
        assert hard <= good < easy
        assert outcomes[Grade.AGAIN].state == State.RELEARNING


def test_preview_covers_every_grade_for_new_cards() -> None:
    outcomes = Scheduler().preview(CardState(), NOW)
    assert set(outcomes) == set(Grade)
    dues = [outcomes[g].due for g in Grade]
    assert all(d is not None for d in dues)


def test_overdue_review_gets_bigger_boost() -> None:
    s = Scheduler()
    card = graduated(s)
    assert card.due is not None
    on_time = s.review(card, Grade.GOOD, card.due)
    late = s.review(card, Grade.GOOD, card.due + timedelta(days=20))
    assert late.stability > on_time.stability
