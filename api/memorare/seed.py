"""Create a demo account with a sample deck and four weeks of study: ``memorare-seed``."""

from __future__ import annotations

import asyncio
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from memorare.config import get_settings
from memorare.db import Database
from memorare.models import Card, Deck, ReviewLog, User
from memorare.scheduler import Grade, Scheduler, State
from memorare.security import hash_password

DEMO_EMAIL = "demo@memorare.dev"
DEMO_PASSWORD = "memorare-demo"  # noqa: S105 - public demo account

SAMPLE: list[tuple[str, str, str]] = [
    ("amicus", "amigo", "latim substantivo"),
    ("aqua", "água", "latim substantivo"),
    ("bellum", "guerra", "latim substantivo"),
    ("liber", "livro (substantivo); livre (adjetivo)", "latim"),
    ("tempus", "tempo", "latim substantivo"),
    ("veritas", "verdade", "latim substantivo"),
    ("virtus", "coragem, excelência, virtude", "latim substantivo"),
    ("animus", "espírito, ânimo, mente", "latim substantivo"),
    ("amare", "amar", "latim verbo"),
    ("videre", "ver", "latim verbo"),
    ("dicere", "dizer", "latim verbo"),
    ("scribere", "escrever", "latim verbo"),
    ("carpe diem", "aproveita o dia (Horácio, Odes I.11)", "latim expressão"),
    ("memento mori", "lembra-te de que vais morrer", "latim expressão"),
    ("cogito, ergo sum", "penso, logo existo (Descartes)", "latim expressão filosofia"),
    (
        'Quem disse "só sei que nada sei"?',
        "Sócrates, segundo a tradição a partir da Apologia de Platão",
        "filosofia",
    ),
    ("O que é a ataraxia para Epicuro?", "A ausência de perturbação na alma", "filosofia"),
    (
        "Dicotomia do controle (Epicteto)",
        "Separar o que depende de nós (juízos, escolhas) do que não depende",
        "filosofia",
    ),
    ("Conatus (Espinosa)", "O esforço de cada coisa para perseverar no seu ser", "filosofia"),
    (
        "Imperativo categórico (Kant)",
        "Age só segundo a máxima que possas querer que se torne lei universal",
        "filosofia",
    ),
    ("Navalha de Ockham", "Não multiplicar entidades além do necessário", "filosofia"),
    ("Tábula rasa (Locke)", "A mente nasce sem ideias inatas; tudo vem da experiência", "filosofia"),
    (
        "Mito da caverna",
        "Alegoria de Platão (República VII) sobre sair das aparências para o conhecimento",
        "filosofia",
    ),
    (
        "Eudaimonia (Aristóteles)",
        "A vida boa, florescimento: atividade da alma segundo a virtude",
        "filosofia",
    ),
    ("Panta rhei", "Tudo flui: fórmula atribuída à doutrina de Heráclito", "filosofia"),
    ("Que sais-je?", '"Que sei eu?", lema cético de Montaigne', "filosofia"),
    ("Vontade de potência", "Conceito de Nietzsche para a força que busca expandir-se", "filosofia"),
    ("Sapere aude", "Ousa saber: lema do Esclarecimento segundo Kant", "latim filosofia"),
    ("Dasein (Heidegger)", "O ser-aí: o modo de ser do humano, que se pergunta pelo ser", "filosofia"),
    ("A banalidade do mal", "Expressão de Hannah Arendt ao relatar o julgamento de Eichmann", "filosofia"),
]


HISTORY_DAYS = 28
NEW_PER_DAY = 1
SESSION_LIMIT = 60

GRADE_WEIGHTS: dict[bool, tuple[int, int, int, int]] = {
    True: (20, 20, 50, 10),
    False: (8, 12, 65, 15),
}


def _pick_grade(rng: random.Random, is_new: bool) -> Grade:
    weights = GRADE_WEIGHTS[is_new]
    return Grade(rng.choices([1, 2, 3, 4], weights=weights)[0])


async def simulate_history(
    session: AsyncSession,
    user: User,
    cards: list[Card],
    now: datetime,
    scheduler: Scheduler | None = None,
    seed_value: int = 7,
) -> None:
    """Replay one short session per day so the demo dashboard has real data.

    Each day introduces a few new cards and reviews whatever the scheduler made
    due, with a fixed random seed so the demo is the same on every install.
    """
    rng = random.Random(seed_value)  # noqa: S311 - demo data, not security
    scheduler = scheduler or Scheduler()
    unseen = list(cards)
    for days_ago in range(HISTORY_DAYS, 0, -1):
        moment = (now - timedelta(days=days_ago)).replace(hour=19, minute=0, second=0, microsecond=0)
        started = [c for c in cards if c not in unseen]
        for card in unseen[:NEW_PER_DAY]:
            started.append(card)
            unseen.remove(card)
        end = moment + timedelta(minutes=30)
        for _ in range(SESSION_LIMIT):
            due = [c for c in started if c.due <= moment]
            if not due:
                pending = [c.due for c in started if c.due <= end]
                if not pending:
                    break
                moment = min(pending)
                continue
            card = min(due, key=lambda c: c.due)
            grade = _pick_grade(rng, card.state == State.NEW)
            log = ReviewLog(
                user_id=user.id,
                card_id=card.id,
                grade=int(grade),
                state_before=card.state,
                reviewed_at=moment,
                previous=card.snapshot(),
            )
            result = scheduler.review(card.schedule(), grade, moment)
            card.apply(result)
            log.scheduled_days = result.scheduled_days
            session.add(log)
            moment += timedelta(seconds=rng.randint(8, 40))


async def seed(database: Database, now: datetime | None = None) -> None:
    """Idempotent: does nothing if the demo user already exists."""
    async with database.sessions() as session:
        if await session.scalar(select(User.id).where(User.email == DEMO_EMAIL)) is not None:
            return
        now = now or datetime.now(UTC)
        user = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
        session.add(user)
        await session.flush()
        deck = Deck(
            user_id=user.id,
            name="Latim e filosofia",
            description="Vocabulário e conceitos para começar.",
            created_at=now - timedelta(days=HISTORY_DAYS),
        )
        session.add(deck)
        await session.flush()
        cards = [
            Card(
                user_id=user.id,
                deck_id=deck.id,
                front=front,
                back=back,
                tags=tags.split(),
                due=now - timedelta(days=HISTORY_DAYS),
                created_at=now - timedelta(days=HISTORY_DAYS),
            )
            for front, back, tags in SAMPLE
        ]
        session.add_all(cards)
        await session.flush()
        await simulate_history(session, user, cards, now)
        await session.commit()


def main() -> None:
    database = Database(get_settings().database_url)

    async def run() -> None:
        await seed(database)
        await database.dispose()

    asyncio.run(run())
    print(f"Conta de demonstração: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
