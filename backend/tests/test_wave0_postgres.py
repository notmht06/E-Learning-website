# -*- coding: utf-8 -*-
"""Wave 0 regression tests for PostgreSQL 16 async engine compatibility."""
import asyncio
import os
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import AsyncAdaptedQueuePool, NullPool, QueuePool

from backend.app.models.database import build_async_engine_kwargs


def test_async_engine_postgresql_uses_async_adapted_pool_without_argument_error():
    pg_url = "postgresql+asyncpg://audit_user:audit_pass@127.0.0.1:5432/audit_db"
    pg_kwargs = build_async_engine_kwargs(pg_url)
    assert pg_kwargs.get("poolclass") is not QueuePool
    assert "poolclass" not in pg_kwargs

    pg_engine = create_async_engine(pg_url, **pg_kwargs)
    try:
        assert isinstance(pg_engine.sync_engine.pool, AsyncAdaptedQueuePool)
        assert type(pg_engine.sync_engine.pool) is not QueuePool
    finally:
        pg_engine.sync_engine.dispose()

    sqlite_kwargs = build_async_engine_kwargs("sqlite+aiosqlite:///:memory:")
    assert sqlite_kwargs.get("poolclass") is NullPool


def test_live_postgresql_asyncpg_select_one():
    live_url = os.getenv("LIVE_POSTGRES_URL", "").strip()
    if not live_url:
        pytest.skip("LIVE_POSTGRES_URL not set; skipped in SQLite-only runs.")

    async def _run():
        live_engine = create_async_engine(live_url, **build_async_engine_kwargs(live_url))
        try:
            async with live_engine.connect() as conn:
                val = await conn.scalar(text("SELECT 1"))
                assert val == 1
        finally:
            await live_engine.dispose()

    asyncio.run(_run())
