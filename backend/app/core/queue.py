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
import contextvars
import logging
import os
import socket
import uuid
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy import event, func, or_, select, update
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
# Broker Initialization & Fail-Fast Production Policy
# ---------------------------------------------------------------------------
class QueueUnavailableError(RuntimeError):
    """Raised when RabbitMQ broker is required (production / QUEUE_BACKEND=rabbitmq) but unavailable."""


_broker = None
_active_mode: Optional[str] = None
_task_handlers: Dict[str, Callable[..., Awaitable[Any]]] = {}
_task_queues: Dict[str, str] = {}
_task_max_retries: Dict[str, int] = {}
_dramatiq_actors: Dict[str, Any] = {}
_background_async_tasks: set = set()
current_job_id: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("current_job_id", default=None)


def _is_testing_env() -> bool:
    return bool(
        settings.TESTING
        or os.getenv("TESTING", "0") in ("1", "true", "True")
        or settings.ENVIRONMENT == "test"
    )


def _is_rabbitmq_required() -> bool:
    backend_pref = (getattr(settings, "QUEUE_BACKEND", "auto") or "auto").lower()
    if _is_testing_env() or backend_pref == "in_process":
        return False
    return settings.ENVIRONMENT == "production" or backend_pref == "rabbitmq"


def _is_rabbitmq_reachable(amqp_url: str, timeout: float = 0.5) -> bool:
    if not amqp_url:
        return False
    try:
        parsed = urlparse(amqp_url)
        host = parsed.hostname
        if not host:
            return False
        port = parsed.port or (5671 if parsed.scheme == "amqps" else 5672)
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def _declare_rabbitmq_queues_with_dlq(amqp_url: str) -> None:
    """Declares each canonical queue and its <queue>.dlq with x-dead-letter-routing-key via pika."""
    try:
        import pika

        conn = pika.BlockingConnection(pika.URLParameters(amqp_url))
        try:
            channel = conn.channel()
            for q_name in ALL_QUEUES:
                dlq_name = get_dlq_name(q_name)
                channel.queue_declare(queue=dlq_name, durable=True)
                channel.queue_declare(
                    queue=q_name,
                    durable=True,
                    arguments=get_queue_arguments(q_name),
                )
        finally:
            if getattr(conn, "is_open", True):
                try:
                    conn.close()
                except Exception:
                    pass
    except Exception as exc:
        if _is_rabbitmq_required():
            logger.error("Failed to pre-declare RabbitMQ DLQ topology: %s", exc)
            raise QueueUnavailableError(f"Failed to declare RabbitMQ DLQ topology: {exc}") from exc
        logger.warning("Could not pre-declare RabbitMQ DLQ topology: %s", exc)


def init_broker(force_reinit: bool = False) -> Tuple[Optional[Any], str]:
    """
    Initializes Dramatiq broker with AsyncIO and Retries middleware.
    Returns (broker, mode) where mode is 'rabbitmq' or 'in_process'.
    In production or QUEUE_BACKEND=rabbitmq, fails fast with QueueUnavailableError
    instead of falling back to in-process execution.
    """
    global _broker, _active_mode
    if _active_mode is not None and not force_reinit:
        return _broker, _active_mode

    backend_pref = (getattr(settings, "QUEUE_BACKEND", "auto") or "auto").lower()
    if _is_testing_env() or backend_pref == "in_process":
        _broker = None
        _active_mode = "in_process"
        _dramatiq_actors.clear()
        return _broker, _active_mode

    require_rabbitmq = _is_rabbitmq_required()
    amqp_url = getattr(settings, "RABBITMQ_URL", None) or "amqp://guest:guest@localhost:5672/%2F"

    try:
        import dramatiq
        from dramatiq.brokers.rabbitmq import RabbitmqBroker
        from dramatiq.middleware import AsyncIO, Retries

        if not _is_rabbitmq_reachable(amqp_url, timeout=1.0 if require_rabbitmq else 0.5):
            if require_rabbitmq:
                raise QueueUnavailableError(
                    f"RabbitMQ is unreachable in {settings.ENVIRONMENT} mode (QUEUE_BACKEND={backend_pref})."
                )
            logger.info("RabbitMQ not reachable in %s mode; using in_process queue fallback.", settings.ENVIRONMENT)
            _broker = None
            _active_mode = "in_process"
            _dramatiq_actors.clear()
            return _broker, _active_mode

        class _DLQRabbitmqBroker(RabbitmqBroker):
            def _build_queue_arguments(self, queue_name: str) -> Dict[str, Any]:
                base_fn = getattr(super(), "_build_queue_arguments", None)
                args = dict(base_fn(queue_name)) if callable(base_fn) else {}
                if queue_name in ALL_QUEUES:
                    args.update(get_queue_arguments(queue_name))
                return args

        _declare_rabbitmq_queues_with_dlq(amqp_url)
        broker = _DLQRabbitmqBroker(
            url=amqp_url,
            confirm_delivery=True,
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
        _dramatiq_actors.clear()
        for t_name in list(_task_handlers.keys()):
            _bind_dramatiq_actor(
                t_name,
                _task_queues[t_name],
                _task_max_retries.get(t_name, DEFAULT_MAX_RETRIES),
            )
        logger.info("Initialized Dramatiq RabbitmqBroker (%s).", amqp_url.split("@")[-1])
        return _broker, _active_mode
    except QueueUnavailableError:
        _broker = None
        _active_mode = None
        _dramatiq_actors.clear()
        raise
    except Exception as exc:
        if require_rabbitmq:
            _broker = None
            _active_mode = None
            _dramatiq_actors.clear()
            logger.error("Failed to initialize RabbitMQ broker in %s mode: %s", settings.ENVIRONMENT, exc)
            raise QueueUnavailableError(f"Failed to initialize RabbitMQ broker: {exc}") from exc
        logger.info("Dramatiq/RabbitMQ unavailable (%s); using in_process queue fallback.", exc)
        _broker = None
        _active_mode = "in_process"
        _dramatiq_actors.clear()
        return _broker, _active_mode


def get_active_queue_mode() -> str:
    _, mode = init_broker()
    return mode


def _bind_dramatiq_actor(task_name: str, queue_name: str, max_retries: int) -> None:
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
    _task_queues[task_name] = queue_name
    _task_max_retries[task_name] = max_retries

    broker, mode = init_broker()
    if mode == "rabbitmq" and broker is not None:
        _bind_dramatiq_actor(task_name, queue_name, max_retries)


def get_registered_tasks() -> Dict[str, Callable[..., Awaitable[Any]]]:
    return dict(_task_handlers)


# ---------------------------------------------------------------------------
# Job Execution & Tracking (Atomic Claim + Lease Heartbeat + Retry + Backoff + DLQ)
# ---------------------------------------------------------------------------
JOB_LEASE_SECONDS = 300


async def renew_job_lease(
    job_id: str,
    claim_token: str,
    lease_seconds: float = JOB_LEASE_SECONDS,
) -> bool:
    """
    Renews lease_expires_at for a running BackgroundJob ONLY when locked_by == claim_token.
    Returns True if renewed, False if the lease was lost/reclaimed by another worker or job finished.
    """
    if not job_id or not claim_token:
        return False
    now = datetime.utcnow()
    new_expiry = now + timedelta(seconds=lease_seconds)
    async with async_session() as db:
        upd = await db.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.id == job_id,
                BackgroundJob.status == "running",
                BackgroundJob.locked_by == claim_token,
            )
            .values(
                locked_at=now,
                lease_expires_at=new_expiry,
            )
        )
        await db.commit()
        return (upd.rowcount or 0) == 1


async def execute_job_with_tracking(
    job_id: Optional[str],
    task_name: str,
    payload: Dict[str, Any],
    lease_seconds: float = JOB_LEASE_SECONDS,
    heartbeat_interval: Optional[float] = None,
) -> Any:
    """
    Atomically claims a BackgroundJob with an expiring lease before executing its
    registered async task handler, renews the lease via a locked_by-protected heartbeat
    while running, respects next_retry_at on failed jobs, and transitions terminal
    failures to DLQ with exponential backoff metadata.
    """
    handler = _task_handlers.get(task_name)
    if not handler:
        raise ValueError(f"No handler registered for task '{task_name}'")

    claim_token: Optional[str] = None
    if job_id:
        now = datetime.utcnow()
        lease_until = now + timedelta(seconds=lease_seconds)
        stale_cutoff = now - timedelta(seconds=lease_seconds)
        claim_token = f"worker-{uuid.uuid4().hex[:12]}"

        retry_budget_remaining = func.coalesce(BackgroundJob.attempts, 0) < func.coalesce(
            BackgroundJob.max_retries, DEFAULT_MAX_RETRIES
        )
        claimable_filter = or_(
            BackgroundJob.status == "pending",
            BackgroundJob.status.in_(["failed", "dispatch_failed"])
            & or_(BackgroundJob.next_retry_at.is_(None), BackgroundJob.next_retry_at <= now)
            & retry_budget_remaining,
            (BackgroundJob.status == "running") & (BackgroundJob.lease_expires_at <= now) & retry_budget_remaining,
            (BackgroundJob.status == "running")
            & BackgroundJob.lease_expires_at.is_(None)
            & or_(BackgroundJob.started_at.is_(None), BackgroundJob.started_at <= stale_cutoff)
            & retry_budget_remaining,
        )

        claimed = False
        async with async_session() as db:
            upd = await db.execute(
                update(BackgroundJob)
                .where(BackgroundJob.id == job_id, claimable_filter)
                .values(
                    status="running",
                    started_at=now,
                    locked_at=now,
                    lease_expires_at=lease_until,
                    locked_by=claim_token,
                    next_retry_at=None,
                    attempts=func.coalesce(BackgroundJob.attempts, 0) + 1,
                )
            )
            await db.commit()
            claimed = (upd.rowcount or 0) == 1

            if not claimed:
                res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                existing = res.scalar_one_or_none()
                if existing and existing.status == "completed":
                    logger.info("Skipping already-completed job %s (%s).", job_id, task_name)
                    return existing.result_json
                if existing:
                    eff_attempts = existing.attempts or 0
                    eff_max = existing.max_retries if existing.max_retries is not None else DEFAULT_MAX_RETRIES
                    is_stale_running = existing.status == "running" and (
                        (existing.lease_expires_at is not None and existing.lease_expires_at <= now)
                        or (
                            existing.lease_expires_at is None
                            and (existing.started_at is None or existing.started_at <= stale_cutoff)
                        )
                    )
                    if eff_attempts >= eff_max and (
                        existing.status in ("failed", "dispatch_failed") or is_stale_running
                    ):
                        await db.execute(
                            update(BackgroundJob)
                            .where(
                                BackgroundJob.id == job_id,
                                BackgroundJob.status == existing.status,
                                BackgroundJob.attempts == existing.attempts,
                            )
                            .values(
                                status="dlq",
                                locked_at=None,
                                lease_expires_at=None,
                                locked_by=None,
                                next_retry_at=None,
                                last_error=existing.last_error or "Job retry/lease budget exhausted",
                            )
                        )
                        await db.commit()
                logger.info(
                    "Skipping job %s (%s): could not acquire atomic claim (status=%s, next_retry_at=%s).",
                    job_id,
                    task_name,
                    existing.status if existing else "missing",
                    existing.next_retry_at if existing else None,
                )
                return None

    hb_interval = (
        float(heartbeat_interval)
        if heartbeat_interval is not None
        else min(60.0, max(0.02, float(lease_seconds) / 3.0))
    )
    lease_lost = False
    heartbeat_stop = asyncio.Event()
    heartbeat_task: Optional[asyncio.Task] = None

    async def _heartbeat_loop() -> None:
        nonlocal lease_lost
        while not heartbeat_stop.is_set():
            try:
                await asyncio.wait_for(heartbeat_stop.wait(), timeout=hb_interval)
                break
            except asyncio.TimeoutError:
                pass
            try:
                renewed = await renew_job_lease(
                    job_id=job_id,  # type: ignore[arg-type]
                    claim_token=claim_token,  # type: ignore[arg-type]
                    lease_seconds=lease_seconds,
                )
                if not renewed:
                    lease_lost = True
                    logger.warning(
                        "Stopping lease heartbeat for job %s (%s): lease ownership lost (locked_by != %s).",
                        job_id,
                        task_name,
                        claim_token,
                    )
                    break
            except asyncio.CancelledError:
                raise
            except Exception as hb_err:
                logger.warning("Lease heartbeat error for job %s: %s", job_id, hb_err)

    async def _stop_heartbeat() -> None:
        nonlocal heartbeat_task
        heartbeat_stop.set()
        if heartbeat_task:
            try:
                await asyncio.wait_for(heartbeat_task, timeout=2.0)
            except asyncio.TimeoutError:
                heartbeat_task.cancel()
                await asyncio.gather(heartbeat_task, return_exceptions=True)
            except BaseException:
                pass
            finally:
                heartbeat_task = None

    if job_id and claim_token:
        heartbeat_task = asyncio.create_task(_heartbeat_loop())

    token = current_job_id.set(job_id)
    try:
        result = await handler(**payload)
        await _stop_heartbeat()

        if job_id:
            try:
                async with async_session() as db:
                    upd_done = await db.execute(
                        update(BackgroundJob)
                        .where(BackgroundJob.id == job_id, BackgroundJob.locked_by == claim_token)
                        .values(
                            status="completed",
                            completed_at=datetime.utcnow(),
                            locked_at=None,
                            lease_expires_at=None,
                            locked_by=None,
                            next_retry_at=None,
                            last_error=None,
                            result_json=result if isinstance(result, (dict, list)) else {"result": str(result)},
                        )
                    )
                    await db.commit()
                    if (upd_done.rowcount or 0) == 0 or lease_lost:
                        logger.warning(
                            "Job %s (%s) finished handler, but lease was already lost (locked_by != %s); DB row not overwritten.",
                            job_id,
                            task_name,
                            claim_token,
                        )
            except Exception as track_err:
                logger.warning("Failed to mark job %s completed: %s", job_id, track_err)
        return result
    except Exception as exc:
        await _stop_heartbeat()

        if job_id:
            try:
                async with async_session() as db:
                    res = await db.execute(
                        select(BackgroundJob).where(
                            BackgroundJob.id == job_id,
                            BackgroundJob.locked_by == claim_token,
                        )
                    )
                    job = res.scalar_one_or_none()
                    if job:
                        attempts = job.attempts if job.attempts is not None else 1
                        max_retries = job.max_retries if job.max_retries is not None else DEFAULT_MAX_RETRIES
                        job.last_error = str(exc)[:2000]
                        job.locked_at = None
                        job.lease_expires_at = None
                        job.locked_by = None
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
    finally:
        await _stop_heartbeat()
        current_job_id.reset(token)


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
    if mode == "rabbitmq":
        if task_name not in _dramatiq_actors:
            raise QueueUnavailableError(f"Dramatiq actor is not bound for task '{task_name}' in rabbitmq mode")
        actor = _dramatiq_actors[task_name]
        actor.send_with_options(kwargs={**payload, "job_id": job_id})
    else:
        track_id = None if _is_testing_env() else job_id
        _schedule_in_process(job_id=track_id, task_name=task_name, payload=payload)


async def _mark_job_dispatch_failed(job_id: str, error_msg: str) -> None:
    try:
        async with async_session() as db:
            await db.execute(
                update(BackgroundJob)
                .where(BackgroundJob.id == job_id)
                .values(
                    status="dispatch_failed",
                    last_error=error_msg[:2000],
                    locked_at=None,
                    lease_expires_at=None,
                    locked_by=None,
                )
            )
            await db.commit()
    except Exception as exc:
        logger.error("Failed to mark job %s as dispatch_failed: %s", job_id, exc)


async def _mark_outbox_published(outbox_id: str) -> None:
    try:
        async with async_session() as db:
            await db.execute(
                update(OutboxEvent)
                .where(OutboxEvent.id == outbox_id, OutboxEvent.status.in_(["pending", "publishing"]))
                .values(
                    status="published",
                    published_at=datetime.utcnow(),
                    locked_at=None,
                    lease_expires_at=None,
                    last_error=None,
                )
            )
            await db.commit()
    except Exception as exc:
        logger.warning("Failed to mark outbox %s as published after fast-path dispatch: %s", outbox_id, exc)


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
            outbox_id = item.get("outbox_id")
            if outbox_id:
                try:
                    loop = asyncio.get_running_loop()
                    task = loop.create_task(_mark_outbox_published(outbox_id))
                    _background_async_tasks.add(task)
                    task.add_done_callback(_background_async_tasks.discard)
                except RuntimeError:
                    pass
        except Exception as exc:
            job_id = item.get("job_id")
            logger.error("Post-commit queue dispatch failed for %s (%s): %s", job_id, item.get("task_name"), exc)
            if job_id:
                try:
                    loop = asyncio.get_running_loop()
                    task = loop.create_task(_mark_job_dispatch_failed(job_id, str(exc)))
                    _background_async_tasks.add(task)
                    task.add_done_callback(_background_async_tasks.discard)
                except RuntimeError:
                    pass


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
    if db is None:
        raise ValueError(
            "enqueue_job requires an active AsyncSession (db) so BackgroundJob and OutboxEvent are persisted atomically."
        )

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
    outbox_id: Optional[str] = None
    if db is not None and not execute_inline:
        ev = await OutboxPublisher.record_event(
            db=db,
            event_type="background_job.dispatch",
            aggregate_type="background_job",
            aggregate_id=job_id,
            payload={
                "job_id": job_id,
                "queue_name": queue_name,
                "task_name": task_name,
                "payload": payload,
            },
            idempotency_key=f"job:{job_id}",
        )
        outbox_id = ev.id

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
                "outbox_id": outbox_id,
            }
        )
    else:
        _dispatch_now(mode=mode, job_id=job_id, task_name=task_name, payload=payload)
        if outbox_id:
            await _mark_outbox_published(outbox_id)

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

    OUTBOX_LEASE_SECONDS = 60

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
        async with db.begin_nested():
            db.add(event)
            await db.flush()
        return event

    @classmethod
    async def _ensure_outbox_job(
        cls,
        db: AsyncSession,
        ev: OutboxEvent,
        queue_name: str,
        task_name: str,
    ) -> str:
        idem_key = f"outbox:{ev.idempotency_key}"
        existing_res = await db.execute(
            select(BackgroundJob).where(BackgroundJob.idempotency_key == idem_key)
        )
        existing = existing_res.scalar_one_or_none()
        if existing:
            return existing.id

        job_id = f"job-{uuid.uuid4().hex[:12]}"
        job_row = BackgroundJob(
            id=job_id,
            queue_name=queue_name,
            task_name=task_name,
            idempotency_key=idem_key,
            payload_json=ev.payload_json or {},
            status="pending",
            attempts=0,
            max_retries=DEFAULT_MAX_RETRIES,
            correlation_id=ev.id,
            created_at=datetime.utcnow(),
        )
        try:
            async with db.begin_nested():
                db.add(job_row)
                await db.flush()
            return job_id
        except IntegrityError:
            existing_res = await db.execute(
                select(BackgroundJob).where(BackgroundJob.idempotency_key == idem_key)
            )
            existing = existing_res.scalar_one_or_none()
            if existing:
                return existing.id
            raise

    @classmethod
    async def publish_pending(
        cls,
        db: AsyncSession,
        limit: int = 50,
        lease_seconds: int = OUTBOX_LEASE_SECONDS,
    ) -> Dict[str, Any]:
        now = datetime.utcnow()
        lease_until = now + timedelta(seconds=lease_seconds)
        legacy_stale_cutoff = now - timedelta(seconds=lease_seconds)

        claimable_filter = or_(
            OutboxEvent.status == "pending",
            (OutboxEvent.status == "publishing") & (OutboxEvent.lease_expires_at <= now),
            (OutboxEvent.status == "publishing")
            & OutboxEvent.lease_expires_at.is_(None)
            & or_(OutboxEvent.locked_at.is_(None), OutboxEvent.locked_at <= legacy_stale_cutoff),
        )

        # 1. Select and atomically claim pending or lease-expired OutboxEvent rows
        res = await db.execute(
            select(OutboxEvent)
            .where(claimable_filter)
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        candidates = res.scalars().all()
        claimed_ids: list[str] = []
        for ev in candidates:
            upd = await db.execute(
                update(OutboxEvent)
                .where(OutboxEvent.id == ev.id, claimable_filter)
                .values(
                    status="publishing",
                    locked_at=now,
                    lease_expires_at=lease_until,
                    last_attempt_at=now,
                )
            )
            if (upd.rowcount or 0) == 1:
                claimed_ids.append(ev.id)

        if claimed_ids:
            await db.commit()

        published_count = 0
        failed_count = 0

        try:
            for ev_id in claimed_ids:
                ev_res = await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_id))
                ev = ev_res.scalar_one_or_none()
                if not ev:
                    continue

                if ev.event_type == "background_job.dispatch":
                    job_id = None
                    try:
                        p = ev.payload_json or {}
                        job_id = p.get("job_id") or ev.aggregate_id
                        task_name = p.get("task_name")
                        job_payload = p.get("payload") or {}

                        job_res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                        job_row = job_res.scalar_one_or_none()
                        if job_row and job_row.status in ("completed", "running", "failed", "dlq"):
                            ev.status = "published"
                            ev.published_at = datetime.utcnow()
                            ev.locked_at = None
                            ev.lease_expires_at = None
                            ev.last_error = None
                            await db.commit()
                            published_count += 1
                            continue

                        if job_row and job_row.status == "dispatch_failed":
                            check_now = datetime.utcnow()
                            if job_row.next_retry_at and job_row.next_retry_at > check_now:
                                ev.status = "pending"
                                ev.locked_at = None
                                ev.lease_expires_at = None
                                await db.commit()
                                continue
                            max_r = job_row.max_retries if job_row.max_retries is not None else DEFAULT_MAX_RETRIES
                            if (job_row.attempts or 0) >= max_r and (job_row.attempts or 0) > 0:
                                await db.execute(
                                    update(BackgroundJob)
                                    .where(BackgroundJob.id == job_id, BackgroundJob.status == "dispatch_failed")
                                    .values(
                                        status="dlq",
                                        locked_at=None,
                                        lease_expires_at=None,
                                        locked_by=None,
                                        next_retry_at=None,
                                    )
                                )
                                ev.status = "dlq"
                                ev.locked_at = None
                                ev.lease_expires_at = None
                                await db.commit()
                                failed_count += 1
                                continue

                        if not task_name:
                            raise ValueError(f"Missing task_name in background_job.dispatch outbox event {ev.id}")

                        if job_row and job_row.status == "dispatch_failed":
                            await db.execute(
                                update(BackgroundJob)
                                .where(BackgroundJob.id == job_id, BackgroundJob.status == "dispatch_failed")
                                .values(
                                    status="pending",
                                    last_error=None,
                                    next_retry_at=None,
                                    locked_at=None,
                                    lease_expires_at=None,
                                    locked_by=None,
                                )
                            )
                            await db.commit()

                        mode = get_active_queue_mode()
                        _dispatch_now(
                            mode=mode,
                            job_id=job_id,
                            task_name=task_name,
                            payload=job_payload,
                        )

                        ev.status = "published"
                        ev.published_at = datetime.utcnow()
                        ev.locked_at = None
                        ev.lease_expires_at = None
                        ev.last_error = None
                        await db.commit()
                        published_count += 1
                    except Exception as exc:
                        await db.rollback()
                        err_now = datetime.utcnow()
                        job_is_dlq = False
                        if job_id:
                            job_res2 = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                            job_row2 = job_res2.scalar_one_or_none()
                            if job_row2 and job_row2.status == "pending":
                                next_attempts = (job_row2.attempts or 0) + 1
                                max_r = job_row2.max_retries if job_row2.max_retries is not None else DEFAULT_MAX_RETRIES
                                job_is_dlq = next_attempts >= max_r
                                await db.execute(
                                    update(BackgroundJob)
                                    .where(BackgroundJob.id == job_id, BackgroundJob.status == "pending")
                                    .values(
                                        attempts=next_attempts,
                                        last_error=str(exc)[:2000],
                                        status="dlq" if job_is_dlq else "dispatch_failed",
                                        next_retry_at=None if job_is_dlq else err_now + timedelta(
                                            seconds=compute_backoff_seconds(next_attempts)
                                        ),
                                    )
                                )
                        ev_res2 = await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_id))
                        ev2 = ev_res2.scalar_one_or_none()
                        if ev2:
                            ev2.attempts = (ev2.attempts or 0) + 1
                            ev2.last_attempt_at = err_now
                            ev2.last_error = str(exc)[:2000]
                            ev2.locked_at = None
                            ev2.lease_expires_at = None
                            ev2.status = "dlq" if (job_is_dlq or ev2.attempts >= DEFAULT_MAX_RETRIES) else "pending"
                        await db.commit()
                        failed_count += 1
                    continue

                route = cls.EVENT_ROUTE_MAP.get(ev.event_type)
                if not route:
                    ev.status = "dlq"
                    ev.locked_at = None
                    ev.lease_expires_at = None
                    ev.last_error = f"No route configured for event_type '{ev.event_type}'"
                    await db.commit()
                    failed_count += 1
                    continue

                queue_name, task_name = route
                try:
                    mode = get_active_queue_mode()
                    job_id = await cls._ensure_outbox_job(db, ev, queue_name, task_name)
                    await db.commit()

                    # Dispatch directly to broker and only mark 'published' after broker accepts
                    _dispatch_now(
                        mode=mode,
                        job_id=job_id,
                        task_name=task_name,
                        payload=ev.payload_json or {},
                    )

                    ev.status = "published"
                    ev.published_at = datetime.utcnow()
                    ev.locked_at = None
                    ev.lease_expires_at = None
                    ev.last_error = None
                    await db.commit()
                    published_count += 1
                except Exception as exc:
                    await db.rollback()
                    ev_res2 = await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_id))
                    ev2 = ev_res2.scalar_one_or_none()
                    if ev2:
                        ev2.attempts = (ev2.attempts or 0) + 1
                        ev2.last_attempt_at = datetime.utcnow()
                        ev2.last_error = str(exc)[:2000]
                        ev2.locked_at = None
                        ev2.lease_expires_at = None
                        ev2.status = "dlq" if ev2.attempts >= DEFAULT_MAX_RETRIES else "pending"
                        await db.commit()
                    failed_count += 1
        except BaseException:
            if claimed_ids:
                try:
                    await db.rollback()
                    await db.execute(
                        update(OutboxEvent)
                        .where(OutboxEvent.id.in_(claimed_ids), OutboxEvent.status == "publishing")
                        .values(status="pending", locked_at=None, lease_expires_at=None)
                    )
                    await db.commit()
                except Exception:
                    pass
            raise

        # 2. Recover any BackgroundJob rows whose post-commit dispatch failed (respecting next_retry_at)
        retry_now = datetime.utcnow()
        df_res = await db.execute(
            select(BackgroundJob)
            .where(
                BackgroundJob.status == "dispatch_failed",
                or_(BackgroundJob.next_retry_at.is_(None), BackgroundJob.next_retry_at <= retry_now),
            )
            .order_by(BackgroundJob.created_at.asc())
            .limit(limit)
        )
        for job in df_res.scalars().all():
            max_r = job.max_retries if job.max_retries is not None else DEFAULT_MAX_RETRIES
            if (job.attempts or 0) >= max_r and (job.attempts or 0) > 0:
                upd_dlq = await db.execute(
                    update(BackgroundJob)
                    .where(BackgroundJob.id == job.id, BackgroundJob.status == "dispatch_failed")
                    .values(
                        status="dlq",
                        locked_at=None,
                        lease_expires_at=None,
                        locked_by=None,
                        next_retry_at=None,
                    )
                )
                await db.commit()
                if (upd_dlq.rowcount or 0) == 1:
                    failed_count += 1
                continue

            upd_claim = await db.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job.id,
                    BackgroundJob.status == "dispatch_failed",
                    or_(BackgroundJob.next_retry_at.is_(None), BackgroundJob.next_retry_at <= retry_now),
                )
                .values(
                    status="pending",
                    last_error=None,
                    next_retry_at=None,
                    locked_at=None,
                    lease_expires_at=None,
                    locked_by=None,
                )
            )
            await db.commit()
            if (upd_claim.rowcount or 0) != 1:
                continue

            try:
                mode = get_active_queue_mode()
                _dispatch_now(
                    mode=mode,
                    job_id=job.id,
                    task_name=job.task_name,
                    payload=job.payload_json or {},
                )
                published_count += 1
            except Exception as exc:
                next_attempts = (job.attempts or 0) + 1
                err_now = datetime.utcnow()
                is_dlq = next_attempts >= max_r
                await db.execute(
                    update(BackgroundJob)
                    .where(BackgroundJob.id == job.id, BackgroundJob.status == "pending")
                    .values(
                        attempts=next_attempts,
                        last_error=str(exc)[:2000],
                        status="dlq" if is_dlq else "dispatch_failed",
                        next_retry_at=None if is_dlq else err_now + timedelta(seconds=compute_backoff_seconds(next_attempts)),
                    )
                )
                await db.commit()
                failed_count += 1

        # 3. Recover any BackgroundJob rows stuck in 'running' with an expired lease (crashed worker)
        stale_now = datetime.utcnow()
        stale_started_cutoff = stale_now - timedelta(seconds=JOB_LEASE_SECONDS)
        stale_filter = or_(
            (BackgroundJob.lease_expires_at.is_not(None)) & (BackgroundJob.lease_expires_at <= stale_now),
            BackgroundJob.lease_expires_at.is_(None)
            & or_(BackgroundJob.started_at.is_(None), BackgroundJob.started_at <= stale_started_cutoff),
        )
        stale_jobs_res = await db.execute(
            select(BackgroundJob)
            .where(BackgroundJob.status == "running", stale_filter)
            .order_by(BackgroundJob.lease_expires_at.asc())
            .limit(limit)
        )
        for job in stale_jobs_res.scalars().all():
            max_r = job.max_retries if job.max_retries is not None else DEFAULT_MAX_RETRIES
            if (job.attempts or 0) >= max_r:
                upd = await db.execute(
                    update(BackgroundJob)
                    .where(
                        BackgroundJob.id == job.id,
                        BackgroundJob.status == "running",
                        stale_filter,
                    )
                    .values(
                        status="dlq",
                        locked_at=None,
                        lease_expires_at=None,
                        locked_by=None,
                        next_retry_at=None,
                        last_error=job.last_error or "Worker lease expired after max retries",
                    )
                )
                await db.commit()
                if (upd.rowcount or 0) == 1:
                    failed_count += 1
                continue

            upd = await db.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job.id,
                    BackgroundJob.status == "running",
                    stale_filter,
                )
                .values(
                    status="pending",
                    locked_at=None,
                    lease_expires_at=None,
                    locked_by=None,
                    next_retry_at=None,
                )
            )
            await db.commit()
            if (upd.rowcount or 0) != 1:
                continue
            try:
                mode = get_active_queue_mode()
                _dispatch_now(
                    mode=mode,
                    job_id=job.id,
                    task_name=job.task_name,
                    payload=job.payload_json or {},
                )
                published_count += 1
            except Exception as exc:
                next_attempts = (job.attempts or 0) + 1
                err_now = datetime.utcnow()
                is_dlq = next_attempts >= max_r
                await db.execute(
                    update(BackgroundJob)
                    .where(BackgroundJob.id == job.id, BackgroundJob.status == "pending")
                    .values(
                        attempts=next_attempts,
                        status="dlq" if is_dlq else "dispatch_failed",
                        last_error=str(exc)[:2000],
                        next_retry_at=None if is_dlq else err_now + timedelta(seconds=compute_backoff_seconds(next_attempts)),
                    )
                )
                await db.commit()
                failed_count += 1

        # 4. Recover due 'failed' BackgroundJob rows whose next_retry_at <= now (or NULL)
        failed_now = datetime.utcnow()
        due_failed_filter = or_(BackgroundJob.next_retry_at.is_(None), BackgroundJob.next_retry_at <= failed_now)
        due_failed_res = await db.execute(
            select(BackgroundJob)
            .where(BackgroundJob.status == "failed", due_failed_filter)
            .order_by(BackgroundJob.next_retry_at.asc())
            .limit(limit)
        )
        for job in due_failed_res.scalars().all():
            max_r = job.max_retries if job.max_retries is not None else DEFAULT_MAX_RETRIES
            if (job.attempts or 0) >= max_r:
                upd = await db.execute(
                    update(BackgroundJob)
                    .where(
                        BackgroundJob.id == job.id,
                        BackgroundJob.status == "failed",
                    )
                    .values(
                        status="dlq",
                        locked_at=None,
                        lease_expires_at=None,
                        locked_by=None,
                        next_retry_at=None,
                    )
                )
                await db.commit()
                if (upd.rowcount or 0) == 1:
                    failed_count += 1
                continue

            upd = await db.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job.id,
                    BackgroundJob.status == "failed",
                    due_failed_filter,
                )
                .values(
                    status="pending",
                    locked_at=None,
                    lease_expires_at=None,
                    locked_by=None,
                    next_retry_at=None,
                )
            )
            await db.commit()
            if (upd.rowcount or 0) != 1:
                continue
            try:
                mode = get_active_queue_mode()
                _dispatch_now(
                    mode=mode,
                    job_id=job.id,
                    task_name=job.task_name,
                    payload=job.payload_json or {},
                )
                published_count += 1
            except Exception as exc:
                next_attempts = (job.attempts or 0) + 1
                err_now = datetime.utcnow()
                is_dlq = next_attempts >= max_r
                await db.execute(
                    update(BackgroundJob)
                    .where(BackgroundJob.id == job.id, BackgroundJob.status == "pending")
                    .values(
                        attempts=next_attempts,
                        status="dlq" if is_dlq else "dispatch_failed",
                        last_error=str(exc)[:2000],
                        next_retry_at=None if is_dlq else err_now + timedelta(seconds=compute_backoff_seconds(next_attempts)),
                    )
                )
                await db.commit()
                failed_count += 1

        return {"published": published_count, "failed": failed_count, "scanned": len(claimed_ids)}
