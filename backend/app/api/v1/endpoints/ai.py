# -*- coding: utf-8 -*-
"""
AI Scholarly Assistant Endpoints.
Multi-turn conversational RAG, token-by-token SSE streaming, document analysis, and speech-to-text integration.
Complies with BACKEND_SYSTEM_DESIGN.md (Performance Engine - Async Def).
"""
import os
import uuid
import re
import json
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Request, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from backend.app.schemas.ai import (
    AIChatRequest,
    AIChatResponse,
    AITranscribeRequest,
    AITranscribeResponse,
    AIDocumentAnalysisRequest,
    AIDocumentAnalysisResponse,
    MediaTranscriptIngestRequest,
    AIThreadCreateRequest,
    AIThreadRenameRequest,
    AIMessageFeedbackRequest,
    ChatMessage,
)
from backend.app.services.ai_service import ai_service
from backend.app.services.rag_engine import rag_engine
from backend.app.core.rate_limiter import ai_token_bucket_limiter
from backend.app.core.config import settings
from backend.app.api.deps import get_optional_user, get_current_user, get_current_admin, require_ai_enabled
from backend.app.models.database import get_db
from backend.app.models.models import AIChatThread, AIChatMessage, Order

router = APIRouter(dependencies=[Depends(require_ai_enabled)])

def _resolve_allowed_courses_for_user(user: Optional[dict], requested_course_id: Optional[str] = None) -> Optional[list]:
    """
    If a student is logged in, restricts AI RAG search
    strictly to their enrolled courses (unless user is admin).
    Guests are restricted strictly to free/public courses (never paid courses).
    """
    from backend.app.services.course_service import course_service
    from backend.app.services.order_service import order_service

    if not user:
        free_ids = set()
        for c in course_service.courses:
            cid = c["id"]
            if order_service.resolve_server_price({"item_type": "course", "item_id": cid}) == 0:
                free_ids.add(cid)
        for alias_k, alias_v in course_service.COURSE_ID_ALIASES.items():
            if alias_k in free_ids or alias_v in free_ids:
                free_ids.add(alias_k)
                free_ids.add(alias_v)
        return list(free_ids)
    if str(user.get("role", "")).lower() == "admin":
        return None
    enrolled = list(user.get("enrolled_course_ids") or [])
    expanded = set(enrolled)
    for cid in list(expanded):
        if cid in course_service.COURSE_ID_ALIASES:
            expanded.add(course_service.COURSE_ID_ALIASES[cid])
        for k, v in course_service.COURSE_ID_ALIASES.items():
            if v == cid:
                expanded.add(k)
    return list(expanded)


MAX_PROMPT_LENGTH = 2000
MAX_DOCUMENT_LENGTH = 30000


def _validate_prompt_length(message: str):
    if len(message.strip()) > MAX_PROMPT_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"طول متن پرسش بیش از سقف مجاز است (حداکثر {MAX_PROMPT_LENGTH} نویسه مجاز است)."
        )


def _validate_document_length(document_text: str):
    if len(document_text.strip()) > MAX_DOCUMENT_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"طول متن رساله یا سند ارسالی بیش از سقف مجاز است (حداکثر {MAX_DOCUMENT_LENGTH} نویسه مجاز است)."
        )


def _check_ai_rate_limit(request: Request, user: Optional[Dict[str, Any]]):
    if user and user.get("id"):
        key = f"user:{user['id']}"
    else:
        real_ip = request.headers.get("X-Real-IP")
        forwarded = request.headers.get("X-Forwarded-For")
        if real_ip and real_ip.strip():
            client_ip = real_ip.strip()
        elif forwarded:
            client_ip = forwarded.split(",")[-1].strip()
        else:
            client_ip = request.client.host if request.client else "127.0.0.1"
        key = f"ip:{client_ip}"

    allowed, remaining, retry_after = ai_token_bucket_limiter.consume(key)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="تعداد درخواست‌های هوش مصنوعی بیش از سقف مجاز است. لطفاً اندکی صبر فرمایید.",
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(int(ai_token_bucket_limiter.capacity)),
                "X-RateLimit-Remaining": "0",
            }
        )


async def _check_daily_ai_quota(db: AsyncSession, user: Optional[Dict[str, Any]]):
    """Enforces DB-backed daily AI message quotas for free vs paid students."""
    if os.getenv("TESTING") == "1" or settings.ENVIRONMENT == "test":
        return
    if not user or not user.get("id") or str(user.get("role", "")).lower() == "admin":
        return

    paid_res = await db.execute(
        select(func.count(Order.id)).where(
            Order.user_id == user["id"],
            Order.total_amount > 0,
            Order.status.in_(["paid", "completed"]),
        )
    )
    has_paid_order = (paid_res.scalar() or 0) > 0
    limit = settings.AI_PAID_USER_DAILY_LIMIT if has_paid_order else settings.AI_FREE_USER_DAILY_LIMIT
    if limit <= 0:
        return

    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    used_res = await db.execute(
        select(func.count(AIChatMessage.id))
        .join(AIChatThread, AIChatMessage.thread_id == AIChatThread.id)
        .where(
            AIChatThread.user_id == user["id"],
            AIChatMessage.role == "user",
            AIChatMessage.created_at >= today_start,
        )
    )
    used_today = used_res.scalar() or 0
    if used_today >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"سقف مجاز پرسش روزانه شما ({limit} پیام در روز) به پایان رسیده است. لطفاً فردا دوباره تلاش کنید.",
        )
    return max(0, limit - used_today)


def _derive_thread_title(raw_msg: str) -> str:
    clean = re.sub(r"^\[دوره فعلی دانشجو:[^\]]+\]\s*(پرسش:)?\s*", "", (raw_msg or "")).strip()
    clean = re.sub(r"(?:^|\s)/(?:boost|browser)(?=\s|$)", " ", clean, flags=re.IGNORECASE).strip()
    clean = re.sub(r"\s+", " ", clean)
    if not clean:
        return "گفتگوی جدید"
    return (clean[:60] + "...") if len(clean) > 60 else clean


async def _resolve_or_create_thread(
    db: AsyncSession,
    user: Optional[Dict[str, Any]],
    req: AIChatRequest,
) -> Optional[AIChatThread]:
    if not user or not user.get("id"):
        return None
    user_id = user["id"]
    if req.thread_id:
        res = await db.execute(select(AIChatThread).where(AIChatThread.id == req.thread_id))
        thread = res.scalar_one_or_none()
        if not thread:
            raise HTTPException(status_code=404, detail="رشته گفتگوی مورد نظر یافت نشد.")
        if thread.user_id != user_id and user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="دسترسی به این رشته گفتگو مجاز نیست.")
        return thread

    thread = AIChatThread(
        id=f"thr-{uuid.uuid4().hex[:12]}",
        user_id=user_id,
        course_id=req.course_id,
        title=_derive_thread_title(req.message),
        mode="boost+browser" if (req.boost and req.browser) else ("boost" if req.boost else ("browser" if req.browser else "standard")),
    )
    db.add(thread)
    await db.flush()
    return thread


async def _load_thread_history(db: AsyncSession, thread_id: str, limit: int = 10) -> List[ChatMessage]:
    res = await db.execute(
        select(AIChatMessage)
        .where(AIChatMessage.thread_id == thread_id)
        .order_by(AIChatMessage.created_at.desc())
        .limit(limit)
    )
    rows = list(reversed(res.scalars().all()))
    return [ChatMessage(role=m.role, content=m.content) for m in rows]


@router.get("/threads", summary="List user's persistent AI chat threads")
async def list_chat_threads(
    course_id: Optional[str] = Query(default=None),
    user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(AIChatThread)
        .options(selectinload(AIChatThread.messages))
        .where(AIChatThread.user_id == user["id"])
    )
    if course_id:
        stmt = stmt.where(AIChatThread.course_id == course_id)
    stmt = stmt.order_by(desc(AIChatThread.updated_at)).limit(50)
    res = await db.execute(stmt)
    threads = res.scalars().all()
    return {"threads": [t.to_dict(include_messages=False) for t in threads]}


@router.post("/threads", summary="Create a new AI chat thread")
async def create_chat_thread(
    req: AIThreadCreateRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    thread = AIChatThread(
        id=f"thr-{uuid.uuid4().hex[:12]}",
        user_id=user["id"],
        course_id=req.course_id,
        title=(req.title or "گفتگوی جدید").strip()[:255],
        mode=req.mode or "standard",
    )
    db.add(thread)
    await db.commit()
    await db.refresh(thread)
    return thread.to_dict(include_messages=True)


@router.get("/threads/{thread_id}", summary="Get a chat thread with full message history")
async def get_chat_thread(
    thread_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AIChatThread)
        .options(selectinload(AIChatThread.messages))
        .where(AIChatThread.id == thread_id)
    )
    thread = res.scalar_one_or_none()
    if not thread:
        raise HTTPException(status_code=404, detail="رشته گفتگوی مورد نظر یافت نشد.")
    if thread.user_id != user["id"] and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="دسترسی به این رشته گفتگو مجاز نیست.")
    return thread.to_dict(include_messages=True)


@router.patch("/threads/{thread_id}", summary="Rename a chat thread")
async def rename_chat_thread(
    thread_id: str,
    req: AIThreadRenameRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(AIChatThread).where(AIChatThread.id == thread_id))
    thread = res.scalar_one_or_none()
    if not thread:
        raise HTTPException(status_code=404, detail="رشته گفتگوی مورد نظر یافت نشد.")
    if thread.user_id != user["id"] and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="دسترسی به این رشته گفتگو مجاز نیست.")
    thread.title = req.title.strip()
    thread.updated_at = datetime.utcnow()
    await db.commit()
    return thread.to_dict(include_messages=False)


@router.delete("/threads/{thread_id}", summary="Delete a chat thread")
async def delete_chat_thread(
    thread_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(AIChatThread).where(AIChatThread.id == thread_id))
    thread = res.scalar_one_or_none()
    if not thread:
        raise HTTPException(status_code=404, detail="رشته گفتگوی مورد نظر یافت نشد.")
    if thread.user_id != user["id"] and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="دسترسی به این رشته گفتگو مجاز نیست.")
    await db.delete(thread)
    await db.commit()
    return {"success": True, "id": thread_id}


@router.post("/messages/{message_id}/feedback", summary="Save thumbs up/down feedback on AI message")
async def save_message_feedback(
    message_id: str,
    req: AIMessageFeedbackRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(AIChatMessage)
        .options(selectinload(AIChatMessage.thread))
        .where(AIChatMessage.id == message_id)
    )
    msg = res.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=404, detail="پیام مورد نظر یافت نشد.")
    if msg.thread and msg.thread.user_id != user["id"] and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="دسترسی به این پیام مجاز نیست.")
    if req.feedback not in (None, "up", "down"):
        raise HTTPException(status_code=400, detail="مقدار بازخورد نامعتبر است.")
    msg.feedback = req.feedback
    await db.commit()
    if req.feedback == "up" and str(user.get("role", "")).lower() == "admin":
        u_res = await db.execute(
            select(AIChatMessage.content)
            .where(
                AIChatMessage.thread_id == msg.thread_id,
                AIChatMessage.role == "user",
                AIChatMessage.created_at <= msg.created_at,
            )
            .order_by(AIChatMessage.created_at.desc())
            .limit(1)
        )
        question_text = u_res.scalar_one_or_none() or ""
        rag_engine.promote_feedback_qa(
            msg_id=msg.id,
            course_id=msg.thread.course_id if msg.thread else None,
            question=question_text,
            answer=msg.content,
        )
    return {"success": True, "id": message_id, "feedback": msg.feedback}


@router.post("/chat", response_model=AIChatResponse, summary="Chat with AI Scholarly Assistant")
async def chat_with_assistant(
    req: AIChatRequest,
    request: Request,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    RAG-grounded philosophical conversational response citing official treatises
    of حجت الاسلام دکتر زنجیرزن حسینی.
    """
    _validate_prompt_length(req.message)
    await rag_engine.sync_db_vectors(db)
    _check_ai_rate_limit(request, user)
    await _check_daily_ai_quota(db, user)
    allowed_courses = _resolve_allowed_courses_for_user(user, getattr(req, "course_id", None))

    if not _acquire_concurrency_slot("ai"):
        raise HTTPException(
            status_code=429,
            detail="تعداد درخواست‌های هم‌زمان دستیار هوشمند به سقف مجاز رسیده است. لطفاً لحظاتی دیگر تلاش فرمایید.",
        )
    try:
        thread = await _resolve_or_create_thread(db, user, req)
        if thread and not req.history:
            req.history = await _load_thread_history(db, thread.id)

        res = await ai_service.chat(req, allowed_course_ids=allowed_courses)
    finally:
        _release_concurrency_slot("ai")

    if thread:
        clean_user_text = re.sub(r"^\[دوره فعلی دانشجو:[^\]]+\]\s*(پرسش:)?\s*", "", req.message).strip() or req.message
        u_msg = AIChatMessage(
            id=f"msg-{uuid.uuid4().hex[:12]}",
            thread_id=thread.id,
            role="user",
            content=clean_user_text,
            mode=res.mode,
        )
        a_msg = AIChatMessage(
            id=f"msg-{uuid.uuid4().hex[:12]}",
            thread_id=thread.id,
            role="assistant",
            content=res.reply,
            citations_json=[c.model_dump() for c in res.citations],
            followups_json=list(res.suggested_followups or []),
            mode=res.mode,
            agent_trace_json=list(res.agent_trace or []),
        )
        db.add(u_msg)
        db.add(a_msg)
        if thread.title == "گفتگوی جدید":
            thread.title = _derive_thread_title(req.message)
        thread.mode = res.mode
        thread.updated_at = datetime.utcnow()
        await db.commit()
        res.thread_id = thread.id
        res.message_id = a_msg.id

    return res


@router.post("/chat/stream", summary="Stream chat with AI Scholarly Assistant (SSE)")
async def stream_chat_with_assistant(
    req: AIChatRequest,
    request: Request,
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Token-by-token SSE streaming response citing official treatises
    of حجت الاسلام دکتر زنجیرزن حسینی.
    """
    _validate_prompt_length(req.message)
    await rag_engine.sync_db_vectors(db)
    _check_ai_rate_limit(request, user)
    await _check_daily_ai_quota(db, user)
    allowed_courses = _resolve_allowed_courses_for_user(user, getattr(req, "course_id", None))

    user_id = user.get("id") if user else None
    user_role = user.get("role") if user else None

    if user_id and req.thread_id:
        res = await db.execute(select(AIChatThread).where(AIChatThread.id == req.thread_id))
        existing_thread = res.scalar_one_or_none()
        if not existing_thread:
            raise HTTPException(status_code=404, detail="رشته گفتگوی مورد نظر یافت نشد.")
        if existing_thread.user_id != user_id and user_role != "admin":
            raise HTTPException(status_code=403, detail="دسترسی به این رشته گفتگو مجاز نیست.")
        if not req.history:
            req.history = await _load_thread_history(db, existing_thread.id)

    if not _acquire_concurrency_slot("ai"):
        raise HTTPException(
            status_code=429,
            detail="تعداد درخواست‌های هم‌زمان دستیار هوشمند به سقف مجاز رسیده است. لطفاً لحظاتی دیگر تلاش فرمایید.",
        )

    async def _stream_and_persist():
        try:
            async for chunk_sse in ai_service.stream_chat(req, allowed_course_ids=allowed_courses):
                if chunk_sse.startswith("data: "):
                    try:
                        parsed = json.loads(chunk_sse[6:].strip())
                        if parsed.get("done") is True:
                            if user_id:
                                from backend.app.models.database import async_session
                                async with async_session() as save_db:
                                    thr = None
                                    if req.thread_id:
                                        thr_res = await save_db.execute(select(AIChatThread).where(AIChatThread.id == req.thread_id))
                                        thr = thr_res.scalar_one_or_none()
                                    if thr is None:
                                        thr = AIChatThread(
                                            id=f"thr-{uuid.uuid4().hex[:12]}",
                                            user_id=user_id,
                                            course_id=req.course_id,
                                            title=_derive_thread_title(req.message),
                                            mode=parsed.get("mode", "standard"),
                                        )
                                        save_db.add(thr)
                                        await save_db.flush()

                                    clean_user_text = re.sub(r"^\[دوره فعلی دانشجو:[^\]]+\]\s*(پرسش:)?\s*", "", req.message).strip() or req.message
                                    u_msg = AIChatMessage(
                                        id=f"msg-{uuid.uuid4().hex[:12]}",
                                        thread_id=thr.id,
                                        role="user",
                                        content=clean_user_text,
                                        mode=parsed.get("mode", "standard"),
                                    )
                                    a_msg = AIChatMessage(
                                        id=f"msg-{uuid.uuid4().hex[:12]}",
                                        thread_id=thr.id,
                                        role="assistant",
                                        content=parsed.get("reply", ""),
                                        citations_json=parsed.get("citations", []),
                                        followups_json=parsed.get("suggested_followups", []),
                                        mode=parsed.get("mode", "standard"),
                                        agent_trace_json=parsed.get("agent_trace", []),
                                    )
                                    save_db.add(u_msg)
                                    save_db.add(a_msg)
                                    if thr.title == "گفتگوی جدید":
                                        thr.title = _derive_thread_title(req.message)
                                    thr.mode = parsed.get("mode", "standard")
                                    thr.updated_at = datetime.utcnow()
                                    await save_db.commit()
                                    parsed["thread_id"] = thr.id
                                    parsed["message_id"] = a_msg.id
                            yield f"data: {json.dumps(parsed, ensure_ascii=False)}\n\n"
                            continue
                    except Exception as exc:
                        import logging
                        logging.getLogger("platform.ai").warning("SSE terminal persistence error: %s", exc)
                yield chunk_sse
        finally:
            _release_concurrency_slot("ai")

    return StreamingResponse(
        _stream_and_persist(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


import threading as _threading
_concurrency_lock = _threading.Lock()
_inflight_counts = {"ai": 0, "stt": 0}


def _acquire_concurrency_slot(kind: str) -> bool:
    limit = max(1, int(settings.STT_MAX_CONCURRENCY if kind == "stt" else settings.AI_MAX_CONCURRENCY))
    with _concurrency_lock:
        if _inflight_counts[kind] >= limit:
            return False
        _inflight_counts[kind] += 1
        return True


def _release_concurrency_slot(kind: str) -> None:
    with _concurrency_lock:
        _inflight_counts[kind] = max(0, _inflight_counts[kind] - 1)


@router.post("/transcribe", response_model=AITranscribeResponse, summary="Transcribe Persian voice queries")
async def transcribe_voice(
    req: AITranscribeRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    """
    Transcribes audio speech to text for hands-free scholarly inquiries.
    Requires authenticated user, enforces audio byte ceiling, concurrency cap, and AI rate limits.
    """
    import asyncio
    from backend.app.core.exceptions import AppException

    _check_ai_rate_limit(request, user)
    max_audio_bytes = max(1024, int(settings.STT_MAX_AUDIO_BYTES))
    raw_b64 = req.audio_base64 or ""
    clean_b64 = raw_b64.split(",")[-1].strip() if "," in raw_b64[:128] else raw_b64.strip()
    if len(clean_b64) > ((max_audio_bytes * 4) // 3) + 64:
        raise HTTPException(status_code=413, detail="حجم فایل صوتی بیش از سقف مجاز است.")

    if not _acquire_concurrency_slot("stt"):
        raise HTTPException(
            status_code=429,
            detail="تعداد درخواست‌های هم‌زمان تبدیل گفتار به متن به سقف مجاز رسیده است. لطفاً لحظاتی دیگر تلاش فرمایید.",
        )
    try:
        return await asyncio.to_thread(ai_service.transcribe_audio, req.audio_base64)
    except AppException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    finally:
        _release_concurrency_slot("stt")


@router.post("/analyze-document", response_model=AIDocumentAnalysisResponse, summary="Analyze uploaded treatise or document")
async def analyze_document(
    req: AIDocumentAnalysisRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    """
    Extracts dialectic theses and philosophical critique from user-uploaded texts.
    Requires authenticated user and enforces AI rate limits.
    """
    _validate_document_length(req.document_text)
    _check_ai_rate_limit(request, user)
    return ai_service.analyze_document(req.document_text, req.title)


@router.get("/index-stats", summary="Get multimedia RAG index statistics")
async def get_index_stats():
    """
    Returns public statistics on indexed audio, video, text chunks, and courses
    of حجت الاسلام دکتر زنجیرزن حسینی.
    Sensitive internal configuration details (persistence_file, active_provider, active_model, whisper_model)
    are excluded from this public endpoint.
    """
    rag_engine.ensure_indexed()
    stats = rag_engine.get_stats()
    audio_video_count = stats.get("audio_chunks", 0) + stats.get("video_chunks", 0)

    return {
        "total_chunks": stats.get("total_chunks", len(rag_engine.chunks)),
        "indexed_chunks_count": stats.get("indexed_chunks_count", stats.get("total_chunks", len(rag_engine.chunks))),
        "audio_chunks": stats.get("audio_chunks", 0),
        "video_chunks": stats.get("video_chunks", 0),
        "audio_video_segments_count": stats.get("audio_video_segments_count", audio_video_count),
        "text_chunks": stats.get("text_chunks", 0),
        "total_courses": stats.get("total_courses", 21),
        "scholar_name": stats.get("scholar_name", ai_service.scholar_name),
        "scholar_identity": ai_service.scholar_name,
        "strict_corpus_only": settings.AI_STRICT_CORPUS_ONLY,
        "status": "ready",
    }


@router.post("/ingest-media-transcript", summary="Ingest and timestamp media transcript")
async def ingest_media_transcript(
    req: MediaTranscriptIngestRequest,
    admin: Dict[str, Any] = Depends(get_current_admin),
):
    """
    Admin-protected endpoint to ingest a lecture transcript, splitting it into 2-minute timestamped vector chunks.
    """
    media_id = req.media_id or req.course_id or f"media-{uuid.uuid4().hex[:8]}"
    title = req.title or req.course_title or "جلسه درس"
    source = req.source or req.course_title or "آرشیو صوتی و تصویری حیات"
    transcript = req.transcript or req.transcript_text or ""
    session_name = req.session_name or (f"جلسه {req.chapter_id}" if req.chapter_id else "")

    chunks = rag_engine.ingest_media_transcript(
        media_id=media_id,
        title=title,
        source=source,
        transcript=transcript,
        media_type=req.media_type,
        session_name=session_name,
        chunk_duration_sec=req.chunk_duration_sec,
    )
    return {
        "success": True,
        "message": f"{len(chunks)} قطعه زماندار از محتوای صوتی/تصویری جلسه با موفقیت در موتور RAG ایندکس شد.",
        "chunks_created": len(chunks),
        "added_segments_count": len(chunks),
        "total_indexed_chunks": len(rag_engine.chunks),
        "chunks": chunks,
    }


@router.post("/reindex", summary="Rebuild multimedia RAG index")
async def reindex_corpus(
    admin: Dict[str, Any] = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Admin-protected endpoint to rebuild and reindex all audio, video, text, and DB chunks.
    """
    rag_engine.reindex()
    total = await rag_engine.sync_db_vectors(db, force=True)
    return {
        "success": True,
        "message": "فهرست برداری دروس، صوت‌ها و کتب استاد بازآرایی شد.",
        "total_chunks": total,
        "indexed_chunks_count": total,
    }


@router.get("/admin/observability", summary="Admin AI observability, LangGraph traces, and feedback summary")
async def get_admin_ai_observability(
    admin: Dict[str, Any] = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns built-in AI monitoring metrics for the Admin Panel:
    active LLM/STT providers, Langfuse/LangSmith connection status, feedback counts,
    and recent Q&A interactions with LangGraph execution traces.
    """
    from backend.app.services.ai_provider_router import build_llm_candidates

    threads_count = (await db.execute(select(func.count(AIChatThread.id)))).scalar() or 0
    messages_count = (await db.execute(select(func.count(AIChatMessage.id)))).scalar() or 0
    pos_count = (
        await db.execute(
            select(func.count(AIChatMessage.id)).where(
                AIChatMessage.role == "assistant",
                AIChatMessage.feedback == "up",
            )
        )
    ).scalar() or 0
    neg_count = (
        await db.execute(
            select(func.count(AIChatMessage.id)).where(
                AIChatMessage.role == "assistant",
                AIChatMessage.feedback == "down",
            )
        )
    ).scalar() or 0

    recent_res = await db.execute(
        select(AIChatMessage, AIChatThread.course_id)
        .join(AIChatThread, AIChatMessage.thread_id == AIChatThread.id)
        .where(AIChatMessage.role == "assistant")
        .order_by(desc(AIChatMessage.created_at))
        .limit(15)
    )
    recent_items = []
    for a_msg, course_id in recent_res.all():
        u_res = await db.execute(
            select(AIChatMessage.content)
            .where(
                AIChatMessage.thread_id == a_msg.thread_id,
                AIChatMessage.role == "user",
                AIChatMessage.created_at <= a_msg.created_at,
            )
            .order_by(AIChatMessage.created_at.desc())
            .limit(1)
        )
        q_text = u_res.scalar_one_or_none() or ""
        recent_items.append({
            "id": a_msg.id,
            "thread_id": a_msg.thread_id,
            "course_id": course_id,
            "question": q_text[:200],
            "reply": (a_msg.content or "")[:280],
            "feedback": a_msg.feedback,
            "mode": a_msg.mode or "standard",
            "agent_trace": a_msg.agent_trace_json or [],
            "created_at": a_msg.created_at.isoformat() if a_msg.created_at else None,
        })

    cands = build_llm_candidates()
    active_providers = []
    for c in cands:
        if c["provider"] not in active_providers:
            active_providers.append(c["provider"])

    return {
        "total_threads": threads_count,
        "total_messages": messages_count,
        "positive_feedback_count": pos_count,
        "negative_feedback_count": neg_count,
        "langfuse_configured": bool(settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY),
        "langsmith_configured": bool(settings.LANGSMITH_API_KEY),
        "active_llm_providers": active_providers,
        "stt_chain": [p.strip() for p in (settings.STT_FALLBACK_CHAIN or "").split(",") if p.strip()],
        "recent_items": recent_items,
    }

