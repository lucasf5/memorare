from __future__ import annotations

from httpx import AsyncClient

from tests.conftest import make_card, make_deck, signup


async def test_deck_crud_with_counts(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    await make_card(client, h, deck_id)
    await make_card(client, h, deck_id, "liber")
    deck = (await client.get(f"/api/decks/{deck_id}", headers=h)).json()
    assert (deck["total"], deck["due"], deck["new"]) == (2, 2, 2)
    renamed = await client.patch(f"/api/decks/{deck_id}", json={"name": "Latim I"}, headers=h)
    assert renamed.json()["name"] == "Latim I"
    assert (await client.delete(f"/api/decks/{deck_id}", headers=h)).status_code == 204
    assert (await client.get("/api/decks", headers=h)).json() == []


async def test_card_crud_search_and_tags(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    created = await client.post(
        f"/api/decks/{deck_id}/cards",
        json={"front": "Veritas", "back": "verdade", "tags": ["Latim", "latim", "subst"]},
        headers=h,
    )
    card = created.json()
    assert card["tags"] == ["latim", "subst"]
    assert card["state"] == 0
    await make_card(client, h, deck_id, "bellum")
    found = (await client.get(f"/api/decks/{deck_id}/cards", params={"q": "verit"}, headers=h)).json()
    assert [c["front"] for c in found] == ["Veritas"]
    edited = await client.patch(f"/api/cards/{card['id']}", json={"back": "a verdade"}, headers=h)
    assert edited.json()["back"] == "a verdade"
    assert (await client.delete(f"/api/cards/{card['id']}", headers=h)).status_code == 204


async def test_blank_card_sides_are_rejected(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    bad = await client.post(f"/api/decks/{deck_id}/cards", json={"front": "  ", "back": "x"}, headers=h)
    assert bad.status_code == 422


async def test_users_cannot_see_or_touch_each_other(client: AsyncClient) -> None:
    ana = await signup(client, "ana@example.com")
    bia = await signup(client, "bia@example.com")
    deck_id = await make_deck(client, ana)
    card_id = await make_card(client, ana, deck_id)

    assert (await client.get("/api/decks", headers=bia)).json() == []
    assert (await client.get(f"/api/decks/{deck_id}", headers=bia)).status_code == 404
    assert (await client.get(f"/api/decks/{deck_id}/cards", headers=bia)).status_code == 404
    assert (await client.patch(f"/api/decks/{deck_id}", json={"name": "x"}, headers=bia)).status_code == 404
    assert (await client.delete(f"/api/decks/{deck_id}", headers=bia)).status_code == 404
    csv = {"file": ("cards.csv", b"aqua,agua\n", "text/csv")}
    assert (await client.post(f"/api/decks/{deck_id}/import", files=csv, headers=bia)).status_code == 404
    assert (await client.patch(f"/api/cards/{card_id}", json={"back": "x"}, headers=bia)).status_code == 404
    assert (await client.delete(f"/api/cards/{card_id}", headers=bia)).status_code == 404
    assert (
        await client.post(f"/api/decks/{deck_id}/cards", json={"front": "a", "back": "b"}, headers=bia)
    ).status_code == 404
    assert (
        await client.post("/api/study/review", json={"card_id": card_id, "grade": 3}, headers=bia)
    ).status_code == 404
    queue = (await client.get("/api/study/queue", headers=bia)).json()
    assert queue["items"] == []
    stats = (await client.get("/api/stats", headers=bia)).json()
    assert stats["total_cards"] == 0
    cards = (await client.get(f"/api/decks/{deck_id}/cards", headers=ana)).json()
    assert [(c["front"], c["back"]) for c in cards] == [("aqua", "água")]


async def test_deleting_a_deck_removes_its_cards_and_reviews(client: AsyncClient) -> None:
    headers = await signup(client)
    deck_id = await make_deck(client, headers)
    card_id = await make_card(client, headers, deck_id)
    await client.post("/api/study/review", json={"card_id": card_id, "grade": 3}, headers=headers)

    assert (await client.delete(f"/api/decks/{deck_id}", headers=headers)).status_code == 204

    assert (
        await client.patch(f"/api/cards/{card_id}", json={"back": "x"}, headers=headers)
    ).status_code == 404
    assert (await client.get("/api/study/queue", headers=headers)).json()["remaining"] == 0
    stats = (await client.get("/api/stats", headers=headers)).json()
    assert stats["total_cards"] == 0
    assert stats["reviews_30d"] == 0
