"""Async SQLAlchemy database engine, session management, and safe migrations."""

import ssl
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def normalize_async_database_url(database_url: str) -> str:
    """Ensure PostgreSQL URLs use the postgresql+asyncpg driver."""
    url = database_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url[len("postgresql://") :]
    return url


def create_engine_and_sessionmaker(
    database_url: str,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Create an async SQLAlchemy engine (PostgreSQL/asyncpg or SQLite/aiosqlite)."""
    url = normalize_async_database_url(database_url)
    kwargs: dict[str, Any] = {"echo": False, "future": True}

    if url.startswith("postgresql+asyncpg://"):
        connect_args: dict[str, Any] = {
            "timeout": 15,
            "command_timeout": 30,
            "statement_cache_size": 0,
        }
        if "localhost" not in url and "127.0.0.1" not in url:
            connect_args["ssl"] = "require"
        kwargs.update(
            {
                "pool_size": 3,
                "max_overflow": 4,
                "pool_timeout": 20,
                "pool_pre_ping": True,
                "pool_recycle": 240,
                "pool_use_lifo": True,
                "connect_args": connect_args,
            }
        )

    engine = create_async_engine(url, **kwargs)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_factory


async def _ensure_sqlite_columns(engine: AsyncEngine) -> None:
    """Add any newly introduced columns to existing SQLite tables without data loss."""
    if not str(engine.url).startswith("sqlite"):
        return

    async with engine.begin() as conn:
        for table_name, table in Base.metadata.tables.items():
            res = await conn.execute(text(f"PRAGMA table_info({table_name})"))
            existing_cols = {row[1] for row in res.fetchall()}
            if not existing_cols:
                continue
            for col in table.columns:
                if col.name not in existing_cols:
                    col_type = col.type.compile(dialect=engine.dialect)
                    await conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col.name} {col_type} NULL")
                    )


async def init_db(engine: AsyncEngine) -> None:
    """Create all database tables if missing and apply non-destructive SQLite column updates."""
    from app.db import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _ensure_sqlite_columns(engine)


async def get_session_iter(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Yield an AsyncSession for FastAPI dependencies."""
    async with session_factory() as session:
        yield session


async def get_runtime_session_iter(
    session_factory: async_sessionmaker[AsyncSession],
    ctx: Any,
) -> AsyncIterator[AsyncSession]:
    """Opt-in FastAPI session helper binding a validated RuntimeActorContext."""
    from app.db.runtime_context import scoped_runtime_session

    async with scoped_runtime_session(session_factory, ctx) as session:
        yield session
