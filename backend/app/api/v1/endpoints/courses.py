"""
Audio Courses and Academic Syllabus API Endpoints.
Complies with BACKEND_SYSTEM_DESIGN.md (Performance Engine - Async Def).
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("backend.courses")
from backend.app.schemas.course import (
    CourseDetailSchema,
    CourseEnrollResponse,
    ProgressSyncRequest,
    ProgressSyncResponse,
    LiveAccessResponse,
)
from backend.app.services.course_service import course_service
from backend.app.core.config import settings
from backend.app.api.deps import get_current_user, get_optional_user
from backend.app.services.review_service import review_service
from backend.app.schemas.review import (
    ReviewCreateRequest,
    ReviewResponse,
    CourseReviewsSummaryResponse,
)
from backend.app.models.database import get_db
from backend.app.models.models import Enrollment

router = APIRouter()
lectures_router = APIRouter()


@lectures_router.get("/", response_model=List[CourseDetailSchema], summary="List all seminary & academic lectures and seminars")
async def list_lectures(db: AsyncSession = Depends(get_db)):
    """
    Retrieves all academic lectures, seminary classes, and live Skyroom sessions
    (content_kind != 'studio_course').
    """
    all_items = await course_service.get_all_courses_async(db=db)
    return [c for c in all_items if c.get("content_kind", "lecture_session") != "studio_course"]


@router.get("/", response_model=List[CourseDetailSchema], summary="List all audio courses")
async def list_courses(content_kind: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    """
    Retrieves available philosophical lecture series and studio courses with their syllabus.
    Directly backed by database SSOT with Redis caching.
    """
    all_items = await course_service.get_all_courses_async(db=db)
    # Hide internal placeholder/test courses from public catalog listing
    all_items = [
        c for c in all_items
        if not str(c.get("id", "")).startswith("course-studio-test-")
        and "دوره آزمایشی" not in str(c.get("title", ""))
    ]
    if content_kind:
        return [c for c in all_items if c.get("content_kind", "lecture_session") == content_kind]
    return all_items


@router.get("/site-config", summary="Get public dynamic site configuration")
async def get_courses_site_config(db: AsyncSession = Depends(get_db)):
    """
    Returns public site configuration.
    """
    from backend.app.api.v1.endpoints.admin import get_public_config
    return await get_public_config(db=db)


@router.get("/enrolled", response_model=List[CourseDetailSchema], summary="Get enrolled courses of current student")
async def get_enrolled_courses(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves all active courses unlocked for the current authenticated student.
    """
    return await course_service.get_enrolled_courses_for_user(db=db, user_id=user["id"])


@router.get("/favorites", response_model=List[CourseDetailSchema], summary="Get favorite courses of current student")
async def get_favorite_courses(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves all courses bookmarked/favorited by the current authenticated student.
    """
    return await course_service.get_user_favorites(db=db, user_id=user["id"])


@router.post("/{course_id}/enroll", response_model=CourseEnrollResponse, summary="Enroll student in course")
async def enroll_course(
    course_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Enrolls the authenticated student in the specified lecture series.
    Rejects duplicate enrollments with HTTP 400 and structured Persian AppException.
    """
    return await course_service.enroll_student(db=db, user_id=user["id"], course_id=course_id)


@router.post("/{course_id}/favorite", summary="Toggle favorite bookmark on course")
async def toggle_course_favorite(
    course_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Toggles bookmark/favorite status for a course.
    """
    return await course_service.toggle_favorite(db=db, user_id=user["id"], course_id=course_id)


@router.get("/{course_id}", response_model=CourseDetailSchema, summary="Get course details by ID")
async def get_course(course_id: str, db: AsyncSession = Depends(get_db)):
    """
    Retrieves in-depth course information, syllabus lessons, and streaming endpoints.
    Directly backed by database SSOT with Redis caching.
    """
    try:
        return await course_service.get_course_by_id_async(course_id=course_id, db=db)
    except Exception:
        from backend.app.services.course_service import _db_course_to_dict
        db_c = await course_service.get_course_from_db_tx(db, course_id)
        if db_c:
            return _db_course_to_dict(db_c)
        raise HTTPException(status_code=404, detail="دوره مورد نظر یافت نشد.")


@router.get("/{course_id}/live-access", response_model=LiveAccessResponse, summary="Generate authenticated Skyroom live class ticket")
async def get_live_course_access(
    course_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Security Guardian & SaaS Gateway:
    Validates student enrollment for live online course and issues an ephemeral,
    authenticated Skyroom access payload with student identity.
    """
    course = await course_service.get_course_from_db_tx(db, course_id)
    if not course:
        raise HTTPException(status_code=404, detail="دوره مورد نظر یافت نشد.")
    skyroom_url = (course.skyroom_url or "").strip()
    schedule = course.schedule or "طبق تقویم هفتگی"
    course_title = course.title_fa

    # Verify student is enrolled across canonical ID & aliases (or is admin)
    if user.get("role") != "admin":
        candidate_ids = {course_id}
        alias_target = course_service.COURSE_ID_ALIASES.get(course_id)
        if alias_target:
            candidate_ids.add(alias_target)
        for k, v in course_service.COURSE_ID_ALIASES.items():
            if v == course_id:
                candidate_ids.add(k)
        enr_stmt = select(Enrollment).where(
            Enrollment.user_id == user["id"],
            Enrollment.course_id.in_(list(candidate_ids)),
            Enrollment.status == "active",
        )
        enr_res = await db.execute(enr_stmt)
        if not enr_res.scalar_one_or_none():
            raise HTTPException(
                status_code=403,
                detail="برای ورود به کلاس آنلاین ابتدا باید در این دوره ثبت‌نام فرمایید."
            )

    user_display = user.get("full_name") or f"دانشجو {user.get('phone', '')[-4:]}"
    access_role_val = "admin" if user.get("role") == "admin" else "student"

    # Direct Skyroom One-Click Ticket Integration (fail closed in production when API key is configured or room unset)
    final_entry_url = ""
    api_key = (getattr(settings, "SKYROOM_API_KEY", "") or "").strip()
    default_room_id = (getattr(settings, "SKYROOM_DEFAULT_ROOM_ID", "") or "").strip()
    if api_key:
        from backend.app.services.skyroom_service import skyroom_service

        clean_sky_url = (skyroom_url or "").split("?")[0].strip().rstrip("/")
        target_room = ""
        if clean_sky_url.isdigit():
            target_room = clean_sky_url
        elif "skyroom.online/ch/" in clean_sky_url:
            target_room = clean_sky_url.split("/")[-1]
        if not target_room:
            target_room = default_room_id

        if target_room:
            sky_res = await skyroom_service.create_login_url(
                room_id=target_room,
                user_id=f"usr_{user['id'].replace('-', '')[:16]}",
                nickname=user_display,
                access=3 if user.get("role") == "admin" else 1,
                concurrent=1,
                language="fa",
                ttl=3600,
            )
            if sky_res.get("ok") and sky_res.get("result"):
                final_entry_url = str(sky_res["result"])
            elif sky_res.get("rate_limited") or sky_res.get("error_code") == 503:
                retry_after = str(int(sky_res.get("retry_after_seconds") or 5))
                raise HTTPException(
                    status_code=503,
                    detail="محدودیت نرخ وب‌سرویس اسکای‌روم رخ داد. لطفاً چند لحظه دیگر دوباره تلاش کنید.",
                    headers={"Retry-After": retry_after},
                )
            elif settings.ENVIRONMENT == "production":
                raise HTTPException(
                    status_code=503,
                    detail="صدور بلیت اختصاصی کلاس آنلاین در حال حاضر ممکن نیست. لطفاً لحظاتی دیگر تلاش فرمایید.",
                )

    if not final_entry_url:
        if settings.ENVIRONMENT == "production":
            raise HTTPException(
                status_code=503,
                detail="سرویس ورود امن به کلاس آنلاین هنوز پیکربندی نشده است.",
            )
        if not skyroom_url:
            raise HTTPException(
                status_code=404,
                detail="نشانی اتاق آنلاین برای این دوره ثبت نشده است.",
            )
        final_entry_url = skyroom_url

    return {
        "success": True,
        "course_id": course_id,
        "course_title": course_title,
        "schedule": schedule,
        "is_live_now": True,
        "skyroom_url": final_entry_url,
        "student_display_name": user_display,
        "student_phone": user.get("phone", ""),
        "ticket_ttl_seconds": 3600,
        "access_role": access_role_val,
        "notice": "ورود به کلاس با شناسه رسمی و احراز هویت شده شما انجام می‌شود.",
    }


@router.get("/{course_id}/progress", summary="Get student playback progress for all chapters of a course")
async def get_course_progress(
    course_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns saved playback positions and completion percentages for all chapters of a course.
    """
    items = await course_service.get_user_course_progress_tx(
        db=db,
        user_id=user["id"],
        course_id=course_id,
    )
    completed_chapter_ids = [
        int(item["chapter_id"])
        for item in items
        if int(item.get("progress_percent", 0)) >= 90
    ]
    return {
        "course_id": course_id,
        "items": items,
        "completed_chapter_ids": completed_chapter_ids,
    }


@router.post("/{course_id}/progress", response_model=ProgressSyncResponse, summary="Synchronize audio playback progress")
async def sync_progress(
    course_id: str,
    req: ProgressSyncRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Syncs the student audio playback position and completed percentage across devices and persists in DB.
    Requires active enrollment and enforces realistic elapsed-time progression.
    """
    if not await course_service.is_user_enrolled_tx(db=db, user=user, course_id=course_id):
        raise HTTPException(
            status_code=403,
            detail="ثبت پیشرفت در این دوره نیازمند ثبت‌نام فعال است.",
        )
    return await course_service.sync_progress_tx(
        db=db,
        user_id=user["id"],
        course_id=course_id,
        chapter_id=req.chapter_id,
        progress_percent=req.progress_percent,
        last_pos_sec=req.last_position_sec,
        enforce_realism=True,
    )


@router.get("/{course_id}/chapters/{chapter_id}/summary", summary="Get AI-generated session summary and auto-subtitles")
async def get_chapter_ai_summary(
    course_id: str,
    chapter_id: int,
    user: Optional[dict] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select
    from backend.app.core.config import settings
    from backend.app.models.models import BackgroundJob
    from backend.app.services.auto_media_pipeline import get_session_summary, get_session_summary_db
    from backend.app.services.course_service import course_service
    from backend.app.services.order_service import order_service

    is_paid_course = (
        await order_service.resolve_server_price_async(db, {"item_type": "course", "item_id": course_id})
    ) > 0
    if is_paid_course and chapter_id > 1:
        if not user:
            raise HTTPException(
                status_code=401,
                detail="برای دسترسی به خلاصه جلسات این دوره، ابتدا وارد حساب کاربری خود شوید.",
            )
        is_admin = str(user.get("role", "")).lower() == "admin"
        enrolled_ids = list(user.get("enrolled_course_ids") or [])
        if not is_admin and course_id not in enrolled_ids:
            raise HTTPException(
                status_code=403,
                detail="دسترسی به خلاصه جلسات این دوره نیازمند ثبت‌نام در دوره است.",
            )

    if not settings.AI_FEATURES_ENABLED:
        return {
            "course_id": course_id,
            "chapter_id": chapter_id,
            "status": "coming_soon",
            "summary_fa": None,
            "auto_indexed": False,
        }

    saved = await get_session_summary_db(course_id, chapter_id) or get_session_summary(course_id, chapter_id)
    if saved:
        return saved

    ch_title = f"جلسه {chapter_id}"
    try:
        from backend.app.models.models import Lesson
        candidate_ids = list(course_service.resolve_course_alias_ids(course_id)) or [course_id]
        les_res = await db.execute(
            select(Lesson.title_fa)
            .where(Lesson.course_id.in_(candidate_ids), Lesson.session_number == int(chapter_id))
            .limit(1)
        )
        db_title = les_res.scalar_one_or_none()
        if db_title:
            ch_title = db_title
    except Exception as exc:
        logger.debug("Failed resolving chapter title for summary status: %s", exc)

    has_active_job = False
    try:
        res = await db.execute(
            select(BackgroundJob)
            .where(
                BackgroundJob.task_name == "transcribe_and_summarize_chapter",
                BackgroundJob.status.in_(["pending", "running"]),
            )
            .limit(50)
        )
        for j in res.scalars().all():
            p = j.payload_json or {}
            if p.get("course_id") == course_id and int(p.get("chapter_id", -1)) == int(chapter_id):
                has_active_job = True
                break
    except Exception as exc:
        logger.debug("Failed checking active summary job status: %s", exc)

    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "chapter_title": ch_title,
        "status": "processing" if has_active_job else "not_available",
        "summary_fa": None,
        "auto_indexed": False,
    }


@router.get("/{course_id}/chapters/{chapter_id}/subtitles", summary="Get auto-generated Persian subtitles (JSON or WebVTT)")
async def get_chapter_subtitles(
    course_id: str,
    chapter_id: int,
    format: str = "json",
    lang: str = "fa",
    user: Optional[dict] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    from fastapi.responses import PlainTextResponse
    from backend.app.core.config import settings
    from backend.app.services.auto_media_pipeline import get_session_summary, get_session_summary_db, build_webvtt_from_cues
    from backend.app.services.order_service import order_service

    is_paid_course = (
        await order_service.resolve_server_price_async(db, {"item_type": "course", "item_id": course_id})
    ) > 0
    if is_paid_course and chapter_id > 1:
        if not user:
            raise HTTPException(
                status_code=401,
                detail="برای دسترسی به زیرنویس جلسات این دوره، ابتدا وارد حساب کاربری خود شوید.",
            )
        is_admin = str(user.get("role", "")).lower() == "admin"
        enrolled_ids = list(user.get("enrolled_course_ids") or [])
        if not is_admin and course_id not in enrolled_ids:
            raise HTTPException(status_code=403, detail="دسترسی به زیرنویس جلسات این دوره نیازمند ثبت‌نام است.")

    if not settings.AI_FEATURES_ENABLED:
        if format.lower() == "vtt":
            return PlainTextResponse(content="WEBVTT\n\n", media_type="text/vtt; charset=utf-8")
        return {"course_id": course_id, "chapter_id": chapter_id, "cues": []}

    saved = await get_session_summary_db(course_id, chapter_id) or get_session_summary(course_id, chapter_id)
    cues = (saved or {}).get("subtitles") or []
    if format.lower() == "vtt":
        vtt_str = build_webvtt_from_cues(cues, lang=lang) if cues else "WEBVTT\n\n"
        return PlainTextResponse(content=vtt_str, media_type="text/vtt; charset=utf-8")
    return {"course_id": course_id, "chapter_id": chapter_id, "cues": cues}


@router.get("/{course_id}/reviews", response_model=CourseReviewsSummaryResponse, summary="Get course reviews and ratings")
async def get_course_reviews(
    course_id: str,
    user: Optional[dict] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves verified student reviews, average score, and rating distribution for a course.
    """
    return await review_service.get_course_reviews(db=db, course_id=course_id, current_user=user)


@router.post("/{course_id}/reviews", response_model=ReviewResponse, summary="Submit or update course review")
async def submit_course_review(
    course_id: str,
    payload: ReviewCreateRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Allows enrolled students (1-5 stars) to submit an academic review.
    Strictly forbids non-enrolled students and banned users.
    """
    return await review_service.submit_review(
        db=db,
        course_id=course_id,
        user_id=user["id"],
        rating=payload.rating,
        comment=payload.comment,
    )
