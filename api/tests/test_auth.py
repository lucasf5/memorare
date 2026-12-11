from __future__ import annotations

from datetime import timedelta

from httpx import AsyncClient

from memorare.security import create_token, hash_password, read_token, verify_password
from tests.conftest import signup

SECRET = "test-secret-with-at-least-32-bytes!!"


def test_password_hash_roundtrip() -> None:
    h = hash_password("correta-horse")
    assert verify_password(h, "correta-horse")
    assert not verify_password(h, "errada")
    assert not verify_password("not-a-hash", "x")


def test_token_roundtrip_and_tampering() -> None:
    token = create_token(7, SECRET, timedelta(minutes=5))
    assert read_token(token, SECRET) == 7
    assert read_token(token, "another-secret-with-at-least-32-bytes") is None
    assert read_token(token + "x", SECRET) is None
    assert read_token(create_token(7, SECRET, timedelta(minutes=-1)), SECRET) is None


async def test_register_login_and_me(client: AsyncClient) -> None:
    headers = await signup(client, "Bia@Example.com")
    me = await client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "bia@example.com"
    login = await client.post(
        "/api/auth/login", json={"email": "bia@example.com", "password": "senha-segura-1"}
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


async def test_duplicate_email_is_rejected(client: AsyncClient) -> None:
    await signup(client)
    again = await client.post(
        "/api/auth/register", json={"email": "ana@example.com", "password": "outra-senha-1"}
    )
    assert again.status_code == 409


async def test_wrong_password_and_unknown_email_look_the_same(client: AsyncClient) -> None:
    await signup(client)
    wrong = await client.post("/api/auth/login", json={"email": "ana@example.com", "password": "errada-123"})
    unknown = await client.post("/api/auth/login", json={"email": "zz@example.com", "password": "errada-123"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_weak_input_is_rejected(client: AsyncClient) -> None:
    short = await client.post("/api/auth/register", json={"email": "ana@example.com", "password": "curta"})
    bad_email = await client.post(
        "/api/auth/register", json={"email": "nao-e-email", "password": "senha-segura-1"}
    )
    assert short.status_code == bad_email.status_code == 422


async def test_protected_routes_require_a_valid_token(client: AsyncClient) -> None:
    assert (await client.get("/api/decks")).status_code == 401
    bad = await client.get("/api/decks", headers={"Authorization": "Bearer lixo"})
    assert bad.status_code == 401
    assert bad.headers["www-authenticate"] == "Bearer"
