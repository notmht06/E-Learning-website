# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 Item 10 (B-09) regression tests: outbox relay runs in 4GB compose & drains pending events."""
import asyncio
import uuid
from pathlib import Path

from sqlalchemy import select

from backend.app.core.queue import OutboxPublisher
from backend.app.models.database import async_session
from backend.app.models.models import OutboxEvent

ROOT = Path(__file__).resolve().parents[2]


def test_compose_4gb_enables_outbox_relay_and_main_starts_loop():
    compose_src = (ROOT / "docker-compose.4gb.yml").read_text(encoding="utf-8")
    assert "ENABLE_OUTBOX_RELAY:" in compose_src
    assert "OUTBOX_RELAY_INTERVAL_SECONDS:" in compose_src

    main_src = (ROOT / "backend/app/main.py").read_text(encoding="utf-8")
    assert "ENABLE_OUTBOX_RELAY" in main_src
    assert "run_outbox_relay_loop" in main_src


def test_outbox_publisher_drains_order_paid_in_process_mode():
    idem_key = f"ord-paid-b09-{uuid.uuid4().hex[:8]}"

    async def _run():
        async with async_session() as db:
            await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id=f"ORD-{uuid.uuid4().hex[:6]}",
                payload={"order_id": "ORD-B09", "amount": 50000},
                idempotency_key=idem_key,
            )
            await db.commit()

        async with async_session() as db:
            res = await OutboxPublisher.publish_pending(db, limit=50)
            assert res["scanned"] >= 1
            row = (
                await db.execute(select(OutboxEvent).where(OutboxEvent.idempotency_key == idem_key))
            ).scalar_one()
            assert row.status == "published", f"Expected published, got {row.status} ({row.last_error})"

    asyncio.run(_run())
