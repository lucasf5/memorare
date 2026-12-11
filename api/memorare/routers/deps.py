"""Shared FastAPI dependencies: database session, current user, scheduler, clock."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from memorare.config import Settings
from memorare.db import Database
from memorare.models import User
from memorare.scheduler import Parameters, Scheduler
from memorare.security import read_token

_bearer = HTTPBearer(auto_error=False)


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    database: Database = request.app.state.db
    async with database.sessions() as session:
        yield session


def get_now() -> datetime:
    """The clock, injectable so tests can travel in time."""
    return datetime.now(UTC)


def get_scheduler(settings: Annotated[Settings, Depends(get_settings)]) -> Scheduler:
    return Scheduler(Parameters(desired_retention=settings.desired_retention))


async def get_current_user(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """The user of a valid bearer token; 401 otherwise."""
    user_id = read_token(credentials.credentials, settings.jwt_secret) if credentials else None
    user = await session.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sessão inválida ou expirada.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


Session = Annotated[AsyncSession, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]
Now = Annotated[datetime, Depends(get_now)]
SchedulerDep = Annotated[Scheduler, Depends(get_scheduler)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
