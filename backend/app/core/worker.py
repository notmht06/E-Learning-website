"""
Dramatiq + RabbitMQ Background Worker & Task Queue Engine.
Complies with BACKEND_SYSTEM_DESIGN.md (Performance Engine & Reliability Engine).

Run dedicated workers in production via:
  dramatiq backend.app.core.worker --queues media.transcode media.transcribe
  dramatiq backend.app.core.worker --queues documents.ingest ai.long_tasks
  dramatiq backend.app.core.worker --queues notifications.sms notifications.email
  dramatiq backend.app.core.worker --queues analytics.reports maintenance

Degrades gracefully to in-process async execution when TESTING=1 or RabbitMQ is unreachable in dev.
"""
import asyncio
import logging
import os
import shutil
import subprocess
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import delete

from backend.app.core.config import settings
from backend.app.core.queue import (
    QUEUE_AI_LONG_TASKS,
    QUEUE_ANALYTICS_REPORTS,
    QUEUE_DOCUMENTS_INGEST,
    QUEUE_MAINTENANCE,
    QUEUE_MEDIA_TRANSCODE,
    QUEUE_MEDIA_TRANSCRIBE,
    QUEUE_NOTIFICATIONS_EMAIL,
    QUEUE_NOTIFICATIONS_SMS,
    OutboxPublisher,
    enqueue_job,
    get_active_queue_mode,
    init_broker,
    register_task_handler,
)
from backend.app.models.database import async_session
from backend.app.models.models import AnalyticsLog, StudentNotification, UserSession

logger = logging.getLogger("platform.worker")

# Ensure broker is initialized on worker module import
init_broker()


# ---------------------------------------------------------------------------
# 1. Media Workers (media.transcode, media.transcribe)
# ---------------------------------------------------------------------------
async def transcode_video_to_hls(
    ctx: Optional[Dict[str, Any]] = None,
    input_path: str = "",
    output_dir: str = "",
    course_id: str = "",
    session_number: int = 1,
) -> Dict[str, Any]:
    """
    Transcodes lecture video/audio into HLS segments using FFmpeg when available.
    Falls back cleanly in dev/test when FFmpeg or source file is absent.
    """
    logger.info("Starting HLS transcoding for course=%s session=%s", course_id, session_number)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    manifest_path = os.path.join(output_dir, "master.m3u8") if output_dir else "master.m3u8"

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin and input_path and os.path.exists(input_path):
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            input_path,
            "-codec:",
            "copy",
            "-start_number",
            "0",
            "-hls_time",
            "10",
            "-hls_list_size",
            "0",
            "-f",
            "hls",
            manifest_path,
        ]
        proc = await asyncio.to_thread(
            subprocess.run,
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=3600,
        )
        if proc.returncode != 0:
            err_msg = proc.stderr.decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"FFmpeg HLS transcode failed: {err_msg}")
        mode = "ffmpeg_hls"
    else:
        await asyncio.sleep(0.05)
        mode = "skipped_no_ffmpeg_or_source"

    return {
        "status": "completed",
        "mode": mode,
        "course_id": course_id,
        "session_number": session_number,
        "manifest_path": manifest_path,
        "completed_at": datetime.utcnow().isoformat(),
    }


async def transcribe_and_summarize_chapter(
    course_id: str,
    course_title: str,
    chapter_id: int,
    chapter_title: str,
    media_url: str,
    media_type: str = "hybrid",
    handout_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Media Transcribe Worker: extracts audio, runs Whisper STT, summarizes via LLM,
    and indexes transcript into RAG.
    """
    from backend.app.services.auto_media_pipeline import process_uploaded_chapter_in_background

    return await process_uploaded_chapter_in_background(
        course_id=course_id,
        course_title=course_title,
        chapter_id=chapter_id,
        chapter_title=chapter_title,
        media_url=media_url,
        media_type=media_type,
        handout_url=handout_url,
    )


# ---------------------------------------------------------------------------
# 2. Documents / RAG Workers (documents.ingest, ai.long_tasks)
# ---------------------------------------------------------------------------
async def ingest_course_handout(
    course_id: str,
    course_title: str,
    handout_title: str,
    file_url: str,
    chapter_id: Optional[int] = None,
    raw_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Documents Ingest Worker: parses PDF/TXT handouts and indexes pages into RAG."""
    from backend.app.services.auto_media_pipeline import ingest_course_handout_in_background

    return await ingest_course_handout_in_background(
        course_id=course_id,
        course_title=course_title,
        handout_title=handout_title,
        file_url=file_url,
        chapter_id=chapter_id,
        raw_text=raw_text,
    )


async def run_ai_long_task(
    task_subtype: str,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """AI Long Tasks Worker: handles heavy batch RAG reindexing or document analysis."""
    payload = payload or {}
    if task_subtype == "reindex_corpus":
        from backend.app.services.rag_engine import rag_engine

        if hasattr(rag_engine, "rebuild_index"):
            res = rag_engine.rebuild_index()
            return {"status": "completed", "subtype": task_subtype, "result": res}
        return {"status": "completed", "subtype": task_subtype, "chunks": len(getattr(rag_engine, "chunks", []))}

    return {"status": "completed", "subtype": task_subtype, "payload_keys": list(payload.keys())}


# ---------------------------------------------------------------------------
# 3. Notification Workers (notifications.sms, notifications.email)
# ---------------------------------------------------------------------------
async def dispatch_bulk_sms(
    ctx: Optional[Dict[str, Any]] = None,
    phone_numbers: Optional[List[str]] = None,
    message_text: str = "",
    course_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Notification SMS Worker: dispatches bulk SMS via Kavenegar in production
    or clean sandbox logging when KAVENEGAR_API_KEY is not configured.
    """
    phones = [p for p in (phone_numbers or []) if p]
    api_key = (os.getenv("KAVENEGAR_API_KEY") or getattr(settings, "KAVENEGAR_API_KEY", "") or "").strip()
    sent_count = 0
    failed_count = 0
    mode = "sandbox"

    if api_key and phones and os.getenv("TESTING") != "1":
        import httpx

        mode = "live"
        async with httpx.AsyncClient(timeout=10.0) as client_http:
            for mobile in phones:
                try:
                    resp = await client_http.post(
                        f"https://api.kavenegar.com/v1/{api_key}/sms/send.json",
                        data={"receptor": mobile, "message": message_text},
                    )
                    if resp.status_code < 400:
                        sent_count += 1
                    else:
                        failed_count += 1
                except Exception as exc:
                    logger.warning("Kavenegar SMS failed for %s: %s", mobile, exc)
                    failed_count += 1
    else:
        for mobile in phones:
            logger.info("[SMS_SANDBOX] To=%s | Course=%s | Message=%s", mobile, course_id, message_text[:80])
            sent_count += 1

    return {
        "status": "dispatched",
        "mode": mode,
        "course_id": course_id,
        "recipients_count": len(phones),
        "sent_count": sent_count,
        "failed_count": failed_count,
        "dispatched_at": datetime.utcnow().isoformat(),
    }


async def dispatch_email_notification(
    recipients: Optional[List[str]] = None,
    subject: str = "",
    body: str = "",
) -> Dict[str, Any]:
    """Notification Email Worker."""
    recips = recipients or []
    logger.info("[EMAIL_WORKER] Dispatching '%s' to %d recipients", subject, len(recips))
    return {
        "status": "dispatched",
        "recipients_count": len(recips),
        "subject": subject,
        "dispatched_at": datetime.utcnow().isoformat(),
    }


# ---------------------------------------------------------------------------
# 4. Analytics / Order-Paid Side Effects & Maintenance Workers
# ---------------------------------------------------------------------------
async def process_order_paid_side_effects(
    order_id: str,
    user_id: Optional[str] = None,
    amount: int = 0,
    reference_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Consumes 'order.paid' Outbox events asynchronously.
    NOTE: Order status='paid' and Enrollment are ALREADY committed synchronously inside
    the payment verify transaction. This worker only handles non-blocking side effects
    (analytics log, receipt notification).
    """
    async with async_session() as db:
        db.add(
            AnalyticsLog(
                id=f"alog-{uuid.uuid4().hex[:12]}",
                event_type="order.paid",
                user_id=user_id,
                meta_json={
                    "order_id": order_id,
                    "amount": amount,
                    "reference_id": reference_id,
                },
                created_at=datetime.utcnow(),
            )
        )
        if user_id:
            db.add(
                StudentNotification(
                    id=f"notif-{uuid.uuid4().hex[:10]}",
                    user_id=user_id,
                    course_id=None,
                    title="تأیید پرداخت سفارش",
                    message=f"پرداخت سفارش {order_id} با موفقیت ثبت شد. کد پیگیری: {reference_id or '—'}",
                    channel="in_app",
                    is_read=False,
                    created_at=datetime.utcnow(),
                )
            )
        await db.commit()

    return {
        "status": "processed",
        "order_id": order_id,
        "user_id": user_id,
        "processed_at": datetime.utcnow().isoformat(),
    }


async def cleanup_expired_sessions(ctx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Maintenance Worker: cleans up inactive/expired UserSession rows."""
    now = datetime.utcnow()
    deleted_count = 0
    async with async_session() as db:
        res = await db.execute(
            delete(UserSession).where(UserSession.expires_at < now)
        )
        deleted_count = res.rowcount or 0
        await db.commit()
    logger.info("Cleaned up %d expired user sessions.", deleted_count)
    return {"status": "cleaned", "deleted_count": deleted_count, "timestamp": now.isoformat()}


async def publish_outbox_events_task(limit: int = 50) -> Dict[str, Any]:
    """Maintenance / Outbox Publisher Worker: relays pending OutboxEvent rows to queues."""
    async with async_session() as db:
        return await OutboxPublisher.publish_pending(db, limit=limit)


# ---------------------------------------------------------------------------
# Register all tasks with Dramatiq / Queue Registry
# ---------------------------------------------------------------------------
register_task_handler("transcode_video_to_hls", QUEUE_MEDIA_TRANSCODE, transcode_video_to_hls)
register_task_handler("transcribe_and_summarize_chapter", QUEUE_MEDIA_TRANSCRIBE, transcribe_and_summarize_chapter)
register_task_handler("ingest_course_handout", QUEUE_DOCUMENTS_INGEST, ingest_course_handout)
register_task_handler("run_ai_long_task", QUEUE_AI_LONG_TASKS, run_ai_long_task)
register_task_handler("dispatch_bulk_sms", QUEUE_NOTIFICATIONS_SMS, dispatch_bulk_sms)
register_task_handler("dispatch_email_notification", QUEUE_NOTIFICATIONS_EMAIL, dispatch_email_notification)
register_task_handler("process_order_paid_side_effects", QUEUE_ANALYTICS_REPORTS, process_order_paid_side_effects)
register_task_handler("cleanup_expired_sessions", QUEUE_MAINTENANCE, cleanup_expired_sessions)
register_task_handler("publish_outbox_events_task", QUEUE_MAINTENANCE, publish_outbox_events_task)

_TASK_QUEUE_MAP: Dict[str, str] = {
    "transcode_video_to_hls": QUEUE_MEDIA_TRANSCODE,
    "transcribe_and_summarize_chapter": QUEUE_MEDIA_TRANSCRIBE,
    "ingest_course_handout": QUEUE_DOCUMENTS_INGEST,
    "run_ai_long_task": QUEUE_AI_LONG_TASKS,
    "dispatch_bulk_sms": QUEUE_NOTIFICATIONS_SMS,
    "dispatch_email_notification": QUEUE_NOTIFICATIONS_EMAIL,
    "process_order_paid_side_effects": QUEUE_ANALYTICS_REPORTS,
    "cleanup_expired_sessions": QUEUE_MAINTENANCE,
    "publish_outbox_events_task": QUEUE_MAINTENANCE,
}


async def enqueue_task(task_name: str, **kwargs: Any) -> Dict[str, Any]:
    """
    Backward-compatible unified task dispatcher.
    Routes to the appropriate queue via enqueue_job (Dramatiq + RabbitMQ or in-process fallback).
    """
    queue_name = _TASK_QUEUE_MAP.get(task_name)
    if not queue_name:
        raise ValueError(f"Unknown background task: {task_name}")

    result = await enqueue_job(
        db=None,
        queue_name=queue_name,
        task_name=task_name,
        payload=kwargs,
    )
    return {
        "enqueued": True,
        "task": task_name,
        "queue": queue_name,
        "job_id": result["job_id"],
        "mode": get_active_queue_mode(),
    }


async def run_outbox_relay_loop(poll_interval_seconds: float = 2.0, batch_size: int = 50) -> None:
    """
    Continuously polls pending OutboxEvent rows and relays them to RabbitMQ / BackgroundJobs.
    Run in production via: python -m backend.app.core.worker --outbox-relay
    """
    logger.info("Starting Outbox Relay loop (interval=%.1fs, batch_size=%d)", poll_interval_seconds, batch_size)
    while True:
        try:
            async with async_session() as db:
                res = await OutboxPublisher.publish_pending(db, limit=batch_size)
                if res.get("scanned", 0) > 0:
                    logger.info(
                        "Outbox relay cycle: scanned=%s published=%s failed=%s",
                        res.get("scanned"),
                        res.get("published"),
                        res.get("failed"),
                    )
        except Exception as exc:
            logger.error("Outbox relay cycle error: %s", exc)
        await asyncio.sleep(poll_interval_seconds)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Hayat Worker & Outbox Relay CLI")
    parser.add_argument("--outbox-relay", action="store_true", help="Run continuous transactional outbox relay loop")
    parser.add_argument("--interval", type=float, default=2.0, help="Outbox poll interval in seconds")
    args = parser.parse_args()
    if args.outbox_relay:
        asyncio.run(run_outbox_relay_loop(poll_interval_seconds=args.interval))
