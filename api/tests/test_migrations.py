"""The Alembic migration must produce exactly the schema the models describe."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from memorare.db import Base

API_DIR = Path(__file__).resolve().parent.parent


def _diff(url: str) -> list[Any]:
    def compare(conn: Connection) -> list[Any]:
        return list(compare_metadata(MigrationContext.configure(conn), Base.metadata))

    async def run() -> list[Any]:
        engine = create_async_engine(url)
        try:
            async with engine.connect() as conn:
                return await conn.run_sync(compare)
        finally:
            await engine.dispose()

    return asyncio.run(run())


@pytest.mark.parametrize("backend", ["sqlite", "postgresql"])
def test_migrations_match_models(tmp_path: Path, backend: str) -> None:
    url = (
        f"sqlite+aiosqlite:///{tmp_path / 'migrated.db'}"
        if backend == "sqlite"
        else os.environ.get("MEMORARE_TEST_DATABASE_URL")
    )
    if url is None:
        pytest.skip("set MEMORARE_TEST_DATABASE_URL to check PostgreSQL")
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", url)

    command.upgrade(config, "head")
    try:
        assert _diff(url) == []
    finally:
        command.downgrade(config, "base")
