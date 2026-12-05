"""
Durable Message Queue, Dramatiq + RabbitMQ Broker, and Transactional Outbox Engine.
Complies with BACKEND_SYSTEM_DESIGN.md (Performance Engine & Reliability Engine).

Queues:
- media.transcode
- media.transcribe
- documents.ingest
- ai.long_tasks
- notifications.sms
- notifications.email
- analytics.reports
- maintenance

In production, uses Dramatiq + RabbitMQ with AsyncIO middleware, exponential backoff retries,
Dead Letter Queues (<queue>.dlq), and PostgreSQL-backed BackgroundJob + OutboxEvent tables.
In test/dev environments where RabbitMQ is not running or TESTING=1, degrades gracefully
to an in-process async fallback while still persisting BackgroundJob & OutboxEvent records.
"""
import asyncio
import logging
import os
import socket
import uuid
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.models.database import async_session
from backend.app.models.models import BackgroundJob, OutboxEvent

logger = logging.getLogger("platform.queue")

# ---------------------------------------------------------------------------
# Canonical Queue Names
# ---------------------------------------------------------------------------
QUEUE_MEDIA_TRANSCODE = "media.transcode"
QUEUE_MEDIA_TRANSCRIBE = "media.transcribe"
QUEUE_DOCUMENTS_INGEST = "documents.ingest"
QUEUE_AI_LONG_TASKS = "ai.long_tasks"
QUEUE_NOTIFICATIONS_SMS = "notifications.sms"
QUEUE_NOTIFICATIONS_EMAIL = "notifications.email"
QUEUE_ANALYTICS_REPORTS = "analytics.reports"
QUEUE_MAINTENANCE = "maintenance"

ALL_QUEUES: Tuple[str, ...] = (
    QUEUE_MEDIA_TRANSCODE,
    QUEUE_MEDIA_TRANSCRIBE,
    QUEUE_DOCUMENTS_INGEST,
    QUEUE_AI_LONG_TASKS,
    QUEUE_NOTIFICATIONS_SMS,
    QUEUE_NOTIFICATIONS_EMAIL,
    QUEUE_ANALYTICS_REPORTS,
    QUEUE_MAINTENANCE,
)

# ---------------------------------------------------------------------------
# Retry & Dead Letter Queue Policy
# ---------------------------------------------------------------------------
DEFAULT_MAX_RETRIES = 5
MIN_BACKOFF_MS = 5_000      # 5s
MAX_BACKOFF_MS = 900_000    # 15m


def compute_backoff_seconds(attempt: int, base_seconds: int = 5, max_seconds: int = 900) -> int:
    """Exponential backoff with cap: 5s, 10s, 20s, 40s, 80s... up to 900s."""
    exp = max(0, attempt - 1)
    return min(max_seconds, base_seconds * (2 ** exp))


def get_dlq_name(queue_name: str) -> str:
    return f"{queue_name}.dlq"


def get_queue_arguments(queue_name: str) -> Dict[str, Any]:
    """RabbitMQ queue arguments wiring Dead Letter Exchange / Queue."""
    return {
        "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": get_dlq_name(queue_name),
    }


# ---------------------------------------------------------------------------
# Broker Initialization & Graceful Degradation
# ---------------------------------------------------------------------------
_broker = None
_active_mode: Optional[str] = None
_task_handlers: Dict[str, Callable[..., Awaitable[Any]]] = {}
_dramatiq_actors: Dict[str, Any] = {}
_background_async_tasks: set = set()


def _is_testing_env() -> bool:
    return bool(
        settings.TESTING
        or os.getenv("TESTING", "0") in ("1", "true", "True")
        or settings.ENVIRONMENT == "test"
    )


def _is_rabbitmq_reachable(amqp_url: str, timeout: float = 0.5) -> bool:
    try:
        parsed = urlparse(amqp_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 5672
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def init_broker(force_reinit: bool = False) -> Tuple[Optional[Any], str]:
    """
    Initializes Dramatiq broker with AsyncIO and Retries middleware.
    Returns (broker, mode) where mode is 'rabbitmq' or 'in_process'.
    """
    global _broker, _active_mode
    if _active_mode is not None and not force_reinit:
        return _broker, _active_mode

    backend_pref = (getattr(settings, "QUEUE_BACKEND", "auto") or "auto").lower()
    if _is_testing_env() or backend_pref == "in_process":
        _broker = None
        _active_mode = "in_process"
        return _broker, _active_mode

    try:
        import dramatiq
        from dramatiq.brokers.rabbitmq import RabbitmqBroker
        from dramatiq.middleware import AsyncIO, Retries

        amqp_url = getattr(settings, "RABBITMQ_URL", "amqp://guest:guest@localhost:5672//")
        if backend_pref == "auto" and settings.ENVIRONMENT != "production":
            if not _is_rabbitmq_reachable(amqp_url, timeout=0.5):
                logger.info("RabbitMQ not reachable in %s mode; using in_process queue fallback.", settings.ENVIRONMENT)
                _broker = None
                _active_mode = "in_process"
                return _broker, _active_mode

        broker = RabbitmqBroker(
            url=amqp_url,
            middleware=[
                AsyncIO(),
                Retries(
                    max_retries=DEFAULT_MAX_RETRIES,
                    min_backoff=MIN_BACKOFF_MS,
                    max_backoff=MAX_BACKOFF_MS,
                ),
            ],
        )
        dramatiq.set_broker(broker)
        _broker = broker
        _active_mode = "rabbitmq"
        logger.info("Initialized Dramatiq RabbitmqBroker (%s).", amqp_url.split("@")[-1])
        return _broker, _active_mode
    except Exception as exc:
        if settings.ENVIRONMENT == "production" and backend_pref == "rabbitmq":
            logger.error("Failed to initialize RabbitMQ broker in production: %s", exc)
        else:
            logger.info("Dramatiq/RabbitMQ unavailable (%s); using in_process queue fallback.", exc)
        _broker = None
        _active_mode = "in_process"
        return _broker, _active_mode


def get_active_queue_mode() -> str:
    _, mode = init_broker()
    return mode


def register_task_handler(
    task_name: str,
    queue_name: str,
    fn: Callable[..., Awaitable[Any]],
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> None:
    """Registers an async task handler and binds a Dramatiq actor if available."""
    if queue_name not in ALL_QUEUES:
        raise ValueError(f"Unknown queue name: {queue_name}")
    _task_handlers[task_name] = fn

    broker, mode = init_broker()
    if mode == "rabbitmq" and broker is not None:
        try:
            import dramatiq

            @dramatiq.actor(
                actor_name=task_name,
                queue_name=queue_name,
                max_retries=max_retries,
                min_backoff=MIN_BACKOFF_MS,
                max_backoff=MAX_BACKOFF_MS,
            )
            async def _dramatiq_actor(job_id: Optional[str] = None, **kwargs: Any) -> Any:
                return await execute_job_with_tracking(job_id=job_id, task_name=task_name, payload=kwargs)

            _dramatiq_actors[task_name] = _dramatiq_actor
        except Exception as exc:
            logger.warning("Could not bind Dramatiq actor for %s: %s", task_name, exc)


def get_registered_tasks() -> Dict[str, Callable[..., Awaitable[Any]]]:
    return dict(_task_handlers)


# ---------------------------------------------------------------------------
# Job Execution & Tracking (Retry + Backoff + DLQ)
# ---------------------------------------------------------------------------
async def execute_job_with_tracking(
    job_id: Optional[str],
    task_name: str,
    payload: Dict[str, Any],
) -> Any:
    """
    Executes a registered async task handler and updates BackgroundJob state
    (running -> completed, or failed/dlq with exponential backoff metadata).
    """
    handler = _task_handlers.get(task_name)
    if not handler:
        raise ValueError(f"No handler registered for task '{task_name}'")

    if job_id:
        try:
            async with async_session() as db:
                res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                job = res.scalar_one_or_none()
                if job:
                    job.status = "running"
                    job.started_at = datetime.utcnow()
                    job.attempts = (job.attempts or 0) + 1
                    await db.commit()
        except Exception as track_err:
            logger.warning("Failed to mark job %s running: %s", job_id, track_err)

    try:
        result = await handler(**payload)
        if job_id:
            try:
                async with async_session() as db:
                    res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                    job = res.scalar_one_or_none()
                    if job:
                        job.status = "completed"
                        job.completed_at = datetime.utcnow()
                        job.last_error = None
                        job.result_json = result if isinstance(result, (dict, list)) else {"result": str(result)}
                        await db.commit()
            except Exception as track_err:
                logger.warning("Failed to mark job %s completed: %s", job_id, track_err)
        return result
    except Exception as exc:
        if job_id:
            try:
                async with async_session() as db:
                    res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                    job = res.scalar_one_or_none()
                    if job:
                        attempts = job.attempts or 1
                        max_retries = job.max_retries or DEFAULT_MAX_RETRIES
                        job.last_error = str(exc)[:2000]
                        if attempts >= max_retries:
                            job.status = "dlq"
                            job.next_retry_at = None
                        else:
                            job.status = "failed"
                            job.next_retry_at = datetime.utcnow() + timedelta(
                                seconds=compute_backoff_seconds(attempts)
                            )
                        await db.commit()
            except Exception as track_err:
                logger.warning("Failed to mark job %s failed: %s", job_id, track_err)
        raise


def _schedule_in_process(job_id: Optional[str], task_name: str, payload: Dict[str, Any]) -> None:
    """Schedules in-process async execution without blocking the HTTP response."""
    async def _runner():
        try:
            await execute_job_with_tracking(job_id=job_id, task_name=task_name, payload=payload)
        except Exception as exc:
            logger.error("In-process background job %s (%s) failed: %s", job_id, task_name, exc)

    try:
        loop = asyncio.get_running_loop()
        task = loop.create_task(_runner())
        _background_async_tasks.add(task)
        task.add_done_callback(_background_async_tasks.discard)
    except RuntimeError:
        logger.debug("No running event loop for in-process job %s (%s); kept pending in DB.", job_id, task_name)


def _dispatch_now(
    mode: str,
    job_id: Optional[str],
    task_name: str,
    payload: Dict[str, Any],
) -> None:
    if mode == "rabbitmq" and task_name in _dramatiq_actors:
        actor = _dramatiq_actors[task_name]
        actor.send_with_options(kwargs={**payload, "job_id": job_id})
    else:
        track_id = None if _is_testing_env() else job_id
        _schedule_in_process(job_id=track_id, task_name=task_name, payload=payload)


def _on_after_commit(sync_session: Any) -> None:
    pending = sync_session.info.pop("_pending_queue_dispatches", [])
    for item in pending:
        try:
            _dispatch_now(
                mode=item["mode"],
                job_id=item["job_id"],
                task_name=item["task_name"],
                payload=item["payload"],
            )
        except Exception as exc:
            logger.error("Post-commit queue dispatch failed for %s (%s): %s", item.get("job_id"), item.get("task_name"), exc)


def _on_after_rollback(sync_session: Any) -> None:
    sync_session.info.pop("_pending_queue_dispatches", None)


def _ensure_session_dispatch_hooks(db: AsyncSession) -> None:
    sync_sess = db.sync_session
    if not sync_sess.info.get("_queue_hooks_attached"):
        event.listen(sync_sess, "after_commit", _on_after_commit)
        event.listen(sync_sess, "after_rollback", _on_after_rollback)
        sync_sess.info["_queue_hooks_attached"] = True


# ---------------------------------------------------------------------------
# Unified Enqueue API
# ---------------------------------------------------------------------------
async def enqueue_job(
    db: Optional[AsyncSession],
    queue_name: str,
    task_name: str,
    payload: Dict[str, Any],
    idempotency_key: Optional[str] = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
    correlation_id: Optional[str] = None,
    execute_inline: bool = False,
) -> Dict[str, Any]:
    """
    Persists a BackgroundJob record (enforcing idempotency_key uniqueness) and
    dispatches it to Dramatiq/RabbitMQ or in-process fallback.
    """
    if queue_name not in ALL_QUEUES:
        raise ValueError(f"Invalid queue '{queue_name}'. Must be one of {ALL_QUEUES}")
    if task_name not in _task_handlers:
        raise ValueError(f"Unknown task '{task_name}'")

    job_id = f"job-{uuid.uuid4().hex[:12]}"
    deduplicated = False
    job_dict: Dict[str, Any] = {
        "id": job_id,
        "job_id": job_id,
        "queue_name": queue_name,
        "task_name": task_name,
        "idempotency_key": idempotency_key,
        "payload": payload,
        "status": "pending",
        "attempts": 0,
        "max_retries": max_retries,
        "correlation_id": correlation_id,
    }

    if db is not None:
        if idempotency_key:
            existing_res = await db.execute(
                select(BackgroundJob).where(BackgroundJob.idempotency_key == idempotency_key)
            )
            existing = existing_res.scalar_one_or_none()
            if existing:
                data = existing.to_dict()
                data["deduplicated"] = True
                data["mode"] = get_active_queue_mode()
                return data

        job_row = BackgroundJob(
            id=job_id,
            queue_name=queue_name,
            task_name=task_name,
            idempotency_key=idempotency_key,
            payload_json=payload,
            status="pending",
            attempts=0,
            max_retries=max_retries,
            correlation_id=correlation_id,
            created_at=datetime.utcnow(),
        )
        try:
            async with db.begin_nested():
                db.add(job_row)
                await db.flush()
            job_dict = job_row.to_dict()
        except IntegrityError:
            if idempotency_key:
                existing_res = await db.execute(
                    select(BackgroundJob).where(BackgroundJob.idempotency_key == idempotency_key)
                )
                existing = existing_res.scalar_one_or_none()
                if existing:
                    data = existing.to_dict()
                    data["deduplicated"] = True
                    data["mode"] = get_active_queue_mode()
                    return data
            raise

    mode = get_active_queue_mode()
    if execute_inline:
        await execute_job_with_tracking(job_id=None if db is not None else job_id, task_name=task_name, payload=payload)
    elif db is not None and db.in_transaction():
        _ensure_session_dispatch_hooks(db)
        db.sync_session.info.setdefault("_pending_queue_dispatches", []).append(
            {
                "mode": mode,
                "job_id": job_id,
                "task_name": task_name,
                "payload": payload,
            }
        )
    else:
        _dispatch_now(mode=mode, job_id=job_id, task_name=task_name, payload=payload)

    job_dict["deduplicated"] = deduplicated
    job_dict["mode"] = mode
    return job_dict


# ---------------------------------------------------------------------------
# Transactional Outbox Publisher
# ---------------------------------------------------------------------------
class OutboxPublisher:
    """
    Implements the Transactional Outbox pattern:
    1. Domain endpoints (e.g. payment verify) write an OutboxEvent in the SAME DB transaction.
    2. OutboxPublisher relays pending events to RabbitMQ / BackgroundJobs idempotently.
    """

    EVENT_ROUTE_MAP: Dict[str, Tuple[str, str]] = {
        "order.paid": (QUEUE_ANALYTICS_REPORTS, "process_order_paid_side_effects"),
    }

    @staticmethod
    async def record_event(
        db: AsyncSession,
        event_type: str,
        aggregate_type: str,
        aggregate_id: str,
        payload: Dict[str, Any],
        idempotency_key: str,
    ) -> OutboxEvent:
        existing_res = await db.execute(
            select(OutboxEvent).where(OutboxEvent.idempotency_key == idempotency_key)
        )
        existing = existing_res.scalar_one_or_none()
        if existing:
            return existing

        event = OutboxEvent(
            id=f"outbox-{uuid.uuid4().hex[:12]}",
            event_type=event_type,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            idempotency_key=idempotency_key,
            payload_json=payload,
            status="pending",
            attempts=0,
            created_at=datetime.utcnow(),
        )
        db.add(event)
        await db.flush()
        return event

    @classmethod
    async def publish_pending(cls, db: AsyncSession, limit: int = 50) -> Dict[str, Any]:
        res = await db.execute(
            select(OutboxEvent)
            .where(OutboxEvent.status == "pending")
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
        )
        events = res.scalars().all()
        published_count = 0
        failed_count = 0

        for ev in events:
            route = cls.EVENT_ROUTE_MAP.get(ev.event_type)
            if not route:
                ev.status = "dlq"
                ev.last_error = f"No route configured for event_type '{ev.event_type}'"
                failed_count += 1
                continue

            queue_name, task_name = route
            try:
                await enqueue_job(
                    db=db,
                    queue_name=queue_name,
                    task_name=task_name,
                    payload=ev.payload_json or {},
                    idempotency_key=f"outbox:{ev.idempotency_key}",
                    correlation_id=ev.id,
                )
                ev.status = "published"
                ev.published_at = datetime.utcnow()
                ev.last_error = None
                published_count += 1
            except Exception as exc:
                ev.attempts = (ev.attempts or 0) + 1
                ev.last_error = str(exc)[:2000]
                if ev.attempts >= DEFAULT_MAX_RETRIES:
                    ev.status = "dlq"
                failed_count += 1

        await db.commit()
        return {"published": published_count, "failed": failed_count, "scanned": len(events)}
