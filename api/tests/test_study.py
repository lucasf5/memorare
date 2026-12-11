from __future__ import annotations

from httpx import AsyncClient

from tests.conftest import Clock, make_card, make_deck, signup


async def test_queue_shows_due_cards_with_increasing_intervals(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    for front in ("a", "b", "c"):
        await make_card(client, h, deck_id, front)
    queue = (await client.get("/api/study/queue", params={"limit": 2}, headers=h)).json()
    assert queue["remaining"] == 3
    assert len(queue["items"]) == 2
    iv = queue["items"][0]["intervals"]
    assert iv["again"] <= iv["hard"] <= iv["good"] <= iv["easy"]
    assert iv["easy"] >= 86400


async def test_queue_filters_by_deck(client: AsyncClient) -> None:
    h = await signup(client)
    first = await make_deck(client, h, "A")
    second = await make_deck(client, h, "B")
    await make_card(client, h, first)
    await make_card(client, h, second)
    queue = (await client.get("/api/study/queue", params={"deck_id": second}, headers=h)).json()
    assert [i["card"]["deck_id"] for i in queue["items"]] == [second]


async def test_review_reschedules_and_leaves_queue(client: AsyncClient, clock: Clock) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    card_id = await make_card(client, h, deck_id)
    reviewed = await client.post("/api/study/review", json={"card_id": card_id, "grade": 4}, headers=h)
    assert reviewed.status_code == 200
    card = reviewed.json()["card"]
    assert card["state"] == 2
    assert card["reps"] == 1
    assert (await client.get("/api/study/queue", headers=h)).json()["remaining"] == 0
    clock.advance(days=60)
    assert (await client.get("/api/study/queue", headers=h)).json()["remaining"] == 1


async def test_again_keeps_card_in_learning_minutes_away(client: AsyncClient, clock: Clock) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    card_id = await make_card(client, h, deck_id)
    await client.post("/api/study/review", json={"card_id": card_id, "grade": 1}, headers=h)
    assert (await client.get("/api/study/queue", headers=h)).json()["remaining"] == 0
    clock.advance(minutes=2)
    assert (await client.get("/api/study/queue", headers=h)).json()["remaining"] == 1


async def test_invalid_grade_is_rejected(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    card_id = await make_card(client, h, deck_id)
    response = await client.post("/api/study/review", json={"card_id": card_id, "grade": 7}, headers=h)
    assert response.status_code == 422


async def test_undo_restores_the_previous_schedule(client: AsyncClient) -> None:
    h = await signup(client)
    deck_id = await make_deck(client, h)
    card_id = await make_card(client, h, deck_id)
    before = (await client.get(f"/api/decks/{deck_id}/cards", headers=h)).json()[0]
    await client.post("/api/study/review", json={"card_id": card_id, "grade": 3}, headers=h)
    undone = await client.post("/api/study/undo", headers=h)
    assert undone.status_code == 200
    restored = undone.json()
    assert (restored["state"], restored["reps"], restored["due"]) == (
        before["state"],
        before["reps"],
        before["due"],
    )
    assert (await client.post("/api/study/undo", headers=h)).status_code == 404


async def test_undo_only_touches_own_reviews(client: AsyncClient) -> None:
    ana = await signup(client, "ana@example.com")
    bia = await signup(client, "bia@example.com")
    deck_id = await make_deck(client, ana)
    card_id = await make_card(client, ana, deck_id)
    await client.post("/api/study/review", json={"card_id": card_id, "grade": 3}, headers=ana)
    assert (await client.post("/api/study/undo", headers=bia)).status_code == 404
