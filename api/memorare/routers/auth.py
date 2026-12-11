"""Registration, login and the current user."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from memorare.models import User
from memorare.routers.deps import CurrentUser, Session, SettingsDep
from memorare.schemas import Credentials, Token, UserOut
from memorare.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: Credentials, session: Session, settings: SettingsDep) -> Token:
    """Create an account and return a token, so the learner starts right away."""
    email = body.email.lower()
    if await session.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma conta com este e-mail.")
    user = User(email=email, password_hash=hash_password(body.password))
    session.add(user)
    await session.commit()
    return Token(
        access_token=create_token(user.id, settings.jwt_secret, timedelta(minutes=settings.jwt_ttl_minutes))
    )


@router.post("/login")
async def login(body: Credentials, session: Session, settings: SettingsDep) -> Token:
    """Same message for unknown e-mail and wrong password, to avoid enumeration."""
    user = await session.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(user.password_hash, body.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    return Token(
        access_token=create_token(user.id, settings.jwt_secret, timedelta(minutes=settings.jwt_ttl_minutes))
    )


@router.get("/me")
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
