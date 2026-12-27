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
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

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
    current_job_id,
    enqueue_job,
    get_active_queue_mode,
    init_broker,
    register_task_handler,
)
from backend.app.models.database import async_session
from backend.app.models.models import AnalyticsLog, BackgroundJob, StudentNotification, UserSession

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
    Resolves local or S3/MinIO paths and cleans up temporary downloads.
    In production, fails fast if source file or ffmpeg is missing.
    """
    from pathlib import Path
    from backend.app.services.storage_service import storage_service

    logger.info("Starting HLS transcoding for course=%s session=%s", course_id, session_number)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    manifest_path = os.path.join(output_dir, "master.m3u8") if output_dir else "master.m3u8"

    is_test = os.getenv("TESTING") == "1" or settings.ENVIRONMENT == "test"
    ffmpeg_bin = shutil.which("ffmpeg")

    local_path: Optional[Path] = None
    is_temp = False
    try:
        if input_path:
            local_path, is_temp = storage_service.resolve_to_local_path(input_path)

        if settings.ENVIRONMENT == "production" and not is_test:
            if not local_path or not local_path.exists():
                raise FileNotFoundError(f"Transcode source file not found in storage: {input_path}")
            if not ffmpeg_bin:
                raise RuntimeError("ffmpeg binary is not installed in production media worker")

        if ffmpeg_bin and local_path and local_path.exists():
            cmd = [
                ffmpeg_bin,
                "-y",
                "-i",
                str(local_path),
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
    finally:
        if is_temp and local_path and local_path.exists():
            try:
                local_path.unlink(missing_ok=True)
            except OSError:
                pass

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
    from backend.app.core.config import settings

    if not settings.AI_FEATURES_ENABLED:
        return {"status": "skipped", "reason": "ai_features_disabled"}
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
    from backend.app.core.config import settings

    if not settings.AI_FEATURES_ENABLED:
        return {"status": "skipped", "reason": "ai_features_disabled"}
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
    from backend.app.core.config import settings

    if not settings.AI_FEATURES_ENABLED:
        return {"status": "skipped", "reason": "ai_features_disabled"}
    payload = payload or {}
    if task_subtype == "reindex_corpus":
        from backend.app.services.rag_engine import rag_engine

        if hasattr(rag_engine, "reindex"):
            res = rag_engine.reindex()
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
    course_title: Optional[str] = None,
    session_time_label: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Notification SMS Worker: dispatches bulk/reminder SMS via SMS.ir or Kavenegar in production.
    In production, fails fast if the active SMS provider credentials are missing.
    Tracks per-recipient outcomes and raises on partial/full failure so retries work accurately.
    """
    phones = [p for p in (phone_numbers or []) if p]
    provider = (os.getenv("SMS_PROVIDER") or getattr(settings, "SMS_PROVIDER", "console") or "console").strip().lower()
    kavenegar_key = (os.getenv("KAVENEGAR_API_KEY") or getattr(settings, "KAVENEGAR_API_KEY", "") or "").strip()
    smsir_key = (os.getenv("SMSIR_API_KEY") or getattr(settings, "SMSIR_API_KEY", "") or "").strip()
    smsir_tpl_raw = (os.getenv("SMSIR_REMINDER_TEMPLATE_ID") or getattr(settings, "SMSIR_REMINDER_TEMPLATE_ID", "") or "").strip()
    smsir_line_raw = (os.getenv("SMSIR_LINE_NUMBER") or getattr(settings, "SMSIR_LINE_NUMBER", "") or "").strip()
    is_test = os.getenv("TESTING") == "1" or settings.ENVIRONMENT == "test"

    use_smsir = provider == "smsir" or (bool(smsir_key) and not kavenegar_key and provider != "kavenegar")

    if settings.ENVIRONMENT == "production" and not is_test:
        if use_smsir:
            if not smsir_key:
                raise RuntimeError("SMSIR_API_KEY is not configured in production")
            if not smsir_tpl_raw and not smsir_line_raw:
                raise RuntimeError("SMSIR_REMINDER_TEMPLATE_ID or SMSIR_LINE_NUMBER must be configured in production")
        elif not kavenegar_key:
            raise RuntimeError("KAVENEGAR_API_KEY is not configured in production")

    job_id = current_job_id.get()
    sent_recipients: List[str] = []
    if job_id:
        try:
            async with async_session() as db:
                res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                job_row = res.scalar_one_or_none()
                if job_row and isinstance(job_row.result_json, dict):
                    prior_sent = job_row.result_json.get("sent_recipients") or []
                    sent_recipients = [p for p in prior_sent if p in phones]
        except Exception as exc:
            logger.warning("Could not load prior SMS delivery state for job %s: %s", job_id, exc)

    already_sent_set = set(sent_recipients)
    pending_phones = [p for p in phones if p not in already_sent_set]
    failed_recipients: Dict[str, str] = {}
    mode = "sandbox"

    if use_smsir and smsir_key and pending_phones and not is_test:
        import httpx

        mode = "live_smsir"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-api-key": smsir_key,
        }
        async with httpx.AsyncClient(timeout=10.0) as client_http:
            if smsir_tpl_raw:
                try:
                    template_id = int(smsir_tpl_raw)
                except ValueError as exc:
                    raise RuntimeError(f"SMSIR_REMINDER_TEMPLATE_ID must be numeric: {smsir_tpl_raw!r}") from exc
                p_course = (os.getenv("SMSIR_REMINDER_PARAM_COURSE") or getattr(settings, "SMSIR_REMINDER_PARAM_COURSE", "COURSE") or "COURSE").strip()
                p_time = (os.getenv("SMSIR_REMINDER_PARAM_TIME") or getattr(settings, "SMSIR_REMINDER_PARAM_TIME", "TIME") or "TIME").strip()
                course_val = str(course_title or course_id or "جلسه آنلاین").strip()[:25]
                time_val = str(session_time_label or "هم‌اکنون").strip()[:25]
                for mobile in pending_phones:
                    try:
                        resp = await client_http.post(
                            "https://api.sms.ir/v1/send/verify",
                            headers=headers,
                            json={
                                "mobile": mobile,
                                "templateId": template_id,
                                "parameters": [
                                    {"name": p_course, "value": course_val},
                                    {"name": p_time, "value": time_val},
                                ],
                            },
                        )
                        if resp.status_code < 400:
                            body = resp.json() if resp.content else {}
                            if isinstance(body, dict) and body.get("status") == 1:
                                sent_recipients.append(mobile)
                            else:
                                failed_recipients[mobile] = f"SMS.ir {body.get('status')}: {body.get('message', '')}"[:200]
                        else:
                            failed_recipients[mobile] = f"HTTP {resp.status_code}"
                    except Exception as exc:
                        logger.warning("SMS.ir verify reminder failed for %s: %s", mobile, exc)
                        failed_recipients[mobile] = str(exc)[:200]
            elif smsir_line_raw:
                try:
                    line_number = int(smsir_line_raw)
                except ValueError as exc:
                    raise RuntimeError(f"SMSIR_LINE_NUMBER must be numeric: {smsir_line_raw!r}") from exc
                try:
                    resp = await client_http.post(
                        "https://api.sms.ir/v1/send/bulk",
                        headers=headers,
                        json={
                            "lineNumber": line_number,
                            "messageText": message_text,
                            "mobiles": pending_phones,
                        },
                    )
                    if resp.status_code < 400:
                        body = resp.json() if resp.content else {}
                        if isinstance(body, dict) and body.get("status") == 1:
                            sent_recipients.extend(pending_phones)
                        else:
                            err_msg = f"SMS.ir {body.get('status')}: {body.get('message', '')}"[:200]
                            for mobile in pending_phones:
                                failed_recipients[mobile] = err_msg
                    else:
                        for mobile in pending_phones:
                            failed_recipients[mobile] = f"HTTP {resp.status_code}"
                except Exception as exc:
                    logger.warning("SMS.ir bulk SMS failed: %s", exc)
                    for mobile in pending_phones:
                        failed_recipients[mobile] = str(exc)[:200]
            else:
                for mobile in pending_phones:
                    failed_recipients[mobile] = "SMS.ir missing template ID and line number"
    elif kavenegar_key and pending_phones and not is_test:
        import httpx

        sender = (os.getenv("KAVENEGAR_SENDER") or getattr(settings, "KAVENEGAR_SENDER", "") or "").strip()
        mode = "live"
        async with httpx.AsyncClient(timeout=10.0) as client_http:
            for mobile in pending_phones:
                try:
                    form_data: Dict[str, str] = {"receptor": mobile, "message": message_text}
                    if sender:
                        form_data["sender"] = sender
                    resp = await client_http.post(
                        f"https://api.kavenegar.com/v1/{kavenegar_key}/sms/send.json",
                        data=form_data,
                    )
                    if resp.status_code < 400:
                        kavenegar_status = 200
                        kavenegar_msg = ""
                        try:
                            body = resp.json()
                            ret = body.get("return") if isinstance(body, dict) else None
                            if isinstance(ret, dict) and "status" in ret:
                                kavenegar_status = int(ret["status"])
                                kavenegar_msg = str(ret.get("message") or "")
                        except Exception:
                            pass
                        if kavenegar_status == 200:
                            sent_recipients.append(mobile)
                        else:
                            failed_recipients[mobile] = f"Kavenegar {kavenegar_status}: {kavenegar_msg}"[:200]
                    else:
                        failed_recipients[mobile] = f"HTTP {resp.status_code}"
                except Exception as exc:
                    logger.warning("Kavenegar SMS failed for %s: %s", mobile, exc)
                    failed_recipients[mobile] = str(exc)[:200]
    else:
        for mobile in pending_phones:
            logger.info("[SMS_SANDBOX] To=%s | Course=%s | Message=%s", mobile, course_id, message_text[:80])
            sent_recipients.append(mobile)

    if job_id and (sent_recipients or failed_recipients):
        try:
            async with async_session() as db:
                res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                job_row = res.scalar_one_or_none()
                if job_row:
                    job_row.result_json = {
                        "sent_recipients": sent_recipients,
                        "failed_recipients": failed_recipients,
                    }
                    await db.commit()
        except Exception as exc:
            logger.warning("Could not persist per-recipient SMS state for job %s: %s", job_id, exc)

    if failed_recipients:
        raise RuntimeError(
            f"SMS dispatch failed for {len(failed_recipients)}/{len(phones)} recipients: {list(failed_recipients.keys())}"
        )

    return {
        "status": "dispatched",
        "mode": mode,
        "course_id": course_id,
        "recipients_count": len(phones),
        "sent_count": len(sent_recipients),
        "failed_count": 0,
        "sent_recipients": sent_recipients,
        "dispatched_at": datetime.utcnow().isoformat(),
    }


async def dispatch_email_notification(
    recipients: Optional[List[str]] = None,
    subject: str = "",
    body: str = "",
) -> Dict[str, Any]:
    """Notification Email Worker: sends via SMTP when configured; fails fast in production if unconfigured."""
    recips = [r for r in (recipients or []) if r]
    smtp_host = (os.getenv("SMTP_HOST") or getattr(settings, "SMTP_HOST", "") or "").strip()
    smtp_port = int(os.getenv("SMTP_PORT") or getattr(settings, "SMTP_PORT", 587) or 587)
    smtp_user = (os.getenv("SMTP_USER") or getattr(settings, "SMTP_USER", "") or "").strip()
    smtp_pass = (os.getenv("SMTP_PASSWORD") or getattr(settings, "SMTP_PASSWORD", "") or "").strip()
    smtp_from = (os.getenv("SMTP_FROM") or smtp_user or f"noreply@{settings.DOMAIN}").strip()
    is_test = os.getenv("TESTING") == "1" or settings.ENVIRONMENT == "test"

    if settings.ENVIRONMENT == "production" and not is_test and not smtp_host:
        raise RuntimeError("SMTP_HOST is not configured in production for email notifications")

    if smtp_host and recips and not is_test:
        import smtplib
        from email.message import EmailMessage

        def _send_smtp() -> None:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = smtp_from
            msg["To"] = ", ".join(recips)
            msg.set_content(body)
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.starttls()
                if smtp_user and smtp_pass:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)

        await asyncio.to_thread(_send_smtp)
        mode = "smtp"
    else:
        logger.info("[EMAIL_SANDBOX] Dispatching '%s' to %d recipients", subject, len(recips))
        mode = "sandbox"

    return {
        "status": "dispatched",
        "mode": mode,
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
    Consumes 'order.paid' Outbox events asynchronously (idempotently).
    """
    async with async_session() as db:
        existing_log = await db.execute(
            select(AnalyticsLog).where(
                AnalyticsLog.event_type == "order.paid",
                AnalyticsLog.resource_id == order_id,
            )
        )
        if not existing_log.scalar_one_or_none():
            db.add(
                AnalyticsLog(
                    event_type="order.paid",
                    resource_id=order_id,
                    user_id=user_id,
                    timestamp=datetime.utcnow(),
                )
            )
        if user_id:
            notif_id = f"notif-paid-{order_id}"[:50]
            existing_notif = await db.execute(
                select(StudentNotification).where(StudentNotification.id == notif_id)
            )
            if not existing_notif.scalar_one_or_none():
                db.add(
                    StudentNotification(
                        id=notif_id,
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
    """Maintenance Worker: cleans up inactive or stale UserSession rows."""
    now = datetime.utcnow()
    stale_cutoff = now - timedelta(days=30)
    deleted_count = 0
    async with async_session() as db:
        res = await db.execute(
            delete(UserSession).where(
                or_(
                    UserSession.is_active == False,  # noqa: E712
                    UserSession.last_active_at < stale_cutoff,
                )
            )
        )
        deleted_count = res.rowcount or 0
        await db.commit()
    logger.info("Cleaned up %d inactive/stale user sessions.", deleted_count)
    return {"status": "cleaned", "deleted_count": deleted_count, "timestamp": now.isoformat()}


async def publish_outbox_events_task(limit: int = 50) -> Dict[str, Any]:
    """Maintenance / Outbox Publisher Worker: relays pending OutboxEvent rows to queues."""
    async with async_session() as db:
        return await OutboxPublisher.publish_pending(db, limit=limit)


async def reconcile_stale_payments_task(batch_size: int = 50) -> Dict[str, Any]:
    """Maintenance Worker: reconciles stale/inconclusive payment transactions against Zarinpal."""
    from backend.app.services.payment_reconciliation import reconcile_stale_payments

    return await reconcile_stale_payments(batch_size=batch_size)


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
register_task_handler("reconcile_stale_payments", QUEUE_MAINTENANCE, reconcile_stale_payments_task)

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
    "reconcile_stale_payments": QUEUE_MAINTENANCE,
}


async def enqueue_task(
    task_name: str,
    db: Optional[AsyncSession] = None,
    idempotency_key: Optional[str] = None,
    correlation_id: Optional[str] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """
    Backward-compatible unified task dispatcher.
    Routes to the appropriate queue via enqueue_job with durable BackgroundJob + OutboxEvent persistence.
    Uses caller's AsyncSession if provided; otherwise opens and commits an isolated session.
    """
    queue_name = _TASK_QUEUE_MAP.get(task_name)
    if not queue_name:
        raise ValueError(f"Unknown background task: {task_name}")

    if db is not None:
        result = await enqueue_job(
            db=db,
            queue_name=queue_name,
            task_name=task_name,
            payload=kwargs,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )
    else:
        async with async_session() as own_db:
            result = await enqueue_job(
                db=own_db,
                queue_name=queue_name,
                task_name=task_name,
                payload=kwargs,
                idempotency_key=idempotency_key,
                correlation_id=correlation_id,
            )
            await own_db.commit()

    return {
        "enqueued": True,
        "task": task_name,
        "queue": queue_name,
        "job_id": result["job_id"],
        "mode": result.get("mode") or get_active_queue_mode(),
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


async def run_payment_reconciliation_loop(poll_interval_seconds: float = 60.0, batch_size: int = 50) -> None:
    """
    Continuously reconciles stale/expired/inconclusive payment transactions against Zarinpal.
    Safe to run alongside multiple backend or worker instances thanks to DB lease_token claims.
    Run standalone via: python -m backend.app.core.worker --payment-reconciler --interval 60
    """
    from backend.app.services.payment_reconciliation import reconcile_stale_payments

    logger.info(
        "Starting Payment Reconciliation loop (interval=%.1fs, batch_size=%d)",
        poll_interval_seconds,
        batch_size,
    )
    while True:
        try:
            res = await reconcile_stale_payments(batch_size=batch_size)
            if res.get("scanned", 0) > 0:
                logger.info(
                    "Payment reconciliation cycle: scanned=%s init_exp=%s paid=%s failed=%s reconciling=%s skipped=%s alerts=%s",
                    res.get("scanned"),
                    res.get("initiating_expired"),
                    res.get("paid"),
                    res.get("failed"),
                    res.get("reconciling"),
                    res.get("skipped_locked"),
                    res.get("alerts_created"),
                )
        except asyncio.CancelledError:
            logger.info("Payment Reconciliation loop cancelled cleanly.")
            raise
        except Exception as exc:
            logger.error("Payment reconciliation cycle error: %s", exc)
        await asyncio.sleep(poll_interval_seconds)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Hayat Worker, Outbox Relay & Payment Reconciler CLI")
    parser.add_argument("--outbox-relay", action="store_true", help="Run continuous transactional outbox relay loop")
    parser.add_argument("--payment-reconciler", action="store_true", help="Run continuous payment reconciliation loop")
    parser.add_argument("--interval", type=float, default=2.0, help="Poll interval in seconds")
    parser.add_argument("--batch-size", type=int, default=50, help="Batch size per reconciliation cycle")
    args = parser.parse_args()
    if args.payment_reconciler:
        asyncio.run(
            run_payment_reconciliation_loop(
                poll_interval_seconds=args.interval,
                batch_size=args.batch_size,
            )
        )
    elif args.outbox_relay:
        asyncio.run(run_outbox_relay_loop(poll_interval_seconds=args.interval))
