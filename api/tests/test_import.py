from __future__ import annotations

from httpx import AsyncClient

from memorare.services.csv_import import parse_cards
from tests.conftest import make_deck, signup


def test_parse_with_header_semicolon_and_tags() -> None:
    raw = "frente;verso;tags\naqua;água;latim|subst\n;vazio;\n\nsó uma coluna\n".encode()
    result = parse_cards(raw)
    assert [(c.front, c.back, c.tags) for c in result.cards] == [("aqua", "água", ["latim", "subst"])]
    assert [row for row, _ in result.errors] == [3, 5]


def test_parse_without_header_uses_spreadsheet_row_numbers() -> None:
    result = parse_cards(b"a,b\n,b\n")
    assert len(result.cards) == 1
    assert result.errors[0][0] == 2


def test_parse_rejects_non_utf8() -> None:
    result = parse_cards("água".encode("latin-1"))
    assert result.cards == []
    assert result.errors[0][0] == 0


def test_parse_handles_bom_and_quotes() -> None:
    result = parse_cards('﻿front,back\n"carpe, diem","aproveita o dia"\n'.encode())
    assert result.cards[0].front == "carpe, diem"


async def test_import_endpoint_saves_valid_rows(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    csv = "front,back,tags\naqua,água,latim\nbellum,guerra,\n,sem frente,\n".encode()
    response = await client.post(
        f"/api/decks/{deck_id}/import", files={"file": ("cards.csv", csv, "text/csv")}, headers=h
    )
    assert response.status_code == 200
    body = response.json()
    assert body["imported"] == 2
    assert body["errors"] == [{"row": 4, "message": "Frente e verso não podem ficar vazios."}]
    deck = (await client.get(f"/api/decks/{deck_id}", headers=h)).json()
    assert deck["total"] == 2


async def test_import_rejects_huge_files(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    big = b"a,b\n" * (600 * 1024)
    response = await client.post(
        f"/api/decks/{deck_id}/import", files={"file": ("big.csv", big, "text/csv")}, headers=h
    )
    assert response.status_code == 413
