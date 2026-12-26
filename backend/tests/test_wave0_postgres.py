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


def test_all_alembic_revisions_fit_postgresql_varchar32():
    import contextlib
    import io
    import re
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(os.path.abspath("backend/alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", "postgresql://user:pass@localhost:5432/hayat_db")
    scripts = ScriptDirectory.from_config(cfg)
    for rev in scripts.walk_revisions():
        assert len(rev.revision) <= 32, f"Revision ID exceeds VARCHAR(32): {rev.revision} ({len(rev.revision)} chars)"

    up_buf = io.StringIO()
    with contextlib.redirect_stdout(up_buf):
        command.upgrade(cfg, "head", sql=True)
    up_sql = up_buf.getvalue()
    versions = re.findall(r"version_num\s*=\s*'([^']+)'", up_sql) + re.findall(r"VALUES\s*\('([^']+)'\)", up_sql)
    assert versions, "Expected Alembic version_num statements in offline PostgreSQL SQL"
    for v in versions:
        assert len(v) <= 32, f"SQL version_num exceeds VARCHAR(32): {v} ({len(v)} chars)"
