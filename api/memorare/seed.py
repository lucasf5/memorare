"""Create a demo account with a sample deck: ``memorare-seed``."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy import select

from memorare.config import get_settings
from memorare.db import Database
from memorare.models import Card, Deck, User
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


async def seed(database: Database) -> None:
    """Idempotent: does nothing if the demo user already exists."""
    async with database.sessions() as session:
        if await session.scalar(select(User.id).where(User.email == DEMO_EMAIL)) is not None:
            return
        now = datetime.now(UTC)
        user = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
        session.add(user)
        await session.flush()
        deck = Deck(
            user_id=user.id, name="Latim e filosofia", description="Vocabulário e conceitos para começar."
        )
        session.add(deck)
        await session.flush()
        for front, back, tags in SAMPLE:
            session.add(
                Card(user_id=user.id, deck_id=deck.id, front=front, back=back, tags=tags.split(), due=now)
            )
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
