import os
import uuid
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, UploadFile, File, Form, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("backend.admin")
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException, EntityNotFoundException
from backend.app.core.queue import (
    QUEUE_DOCUMENTS_INGEST,
    QUEUE_MEDIA_TRANSCRIBE,
    OutboxPublisher,
    QueueUnavailableError,
    enqueue_job,
    get_active_queue_mode,
)
import backend.app.core.worker  # noqa: F401 - ensure task handlers are registered
from backend.app.schemas.review import AdminReviewResponse
from backend.app.schemas.admin import (
    AdminAnalyticsResponse,
    CourseCreateRequest,
    CourseUpdateRequest,
    ChapterCreateRequest,
    ChapterUpdateRequest,
    BookUpdateRequest,
    BookCreateRequest,
    OrderStatusUpdateRequest,
    SiteConfigRequest,
    ArticleCreateRequest,
    ArticleUpdateRequest,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    CouponCreateRequest,
)
from backend.app.services.admin_service import admin_service
from backend.app.services.book_service import book_service
from backend.app.services.coupon_service import coupon_service
from backend.app.services.course_service import course_service
from backend.app.services.storage_service import storage_service
from backend.app.models.models import (
    SiteConfig,
    ArticleModel,
    Category,
    BookModel,
    Coupon,
    Course,
    Lesson,
    Order,
)
from backend.app.api.deps import get_current_admin
from backend.app.models.database import get_db

DEFAULT_SITE_CONFIG: Dict[str, Any] = {
    "scholar_name_fa": "حجت الاسلام دکتر زنجیرزن حسینی",
    "scholar_name_ar": "حجة الإسلام الدكتور زنجير زن حسيني",
    "scholar_name_en": "Hojjat al-Islam Dr. Zanjirzan Hosseini",
    "hero_title_fa": "پایگاه تخصصی حکمت اسلامی و علوم عقلی",
    "hero_title_ar": "المنصة التخصصية للحكمة الإسلامية والعلوم العقلية",
    "hero_title_en": "Specialized Platform for Islamic Wisdom and Rational Sciences",
    "hero_subtitle_fa": "تحت اشراف و تدریس حجت الاسلام دکتر زنجیرزن حسینی",
    "hero_subtitle_ar": "تحت إشراف وتدريس حجة الإسلام الدكتور زنجير زن حسيني",
    "hero_subtitle_en": "Under the instruction and supervision of Hojjat al-Islam Dr. Zanjirzan Hosseini",
    "quote_fa": "العلم نور يقذفه الله في قلب من يشاء من عباده",
    "announcement_bar_text": "آغاز ثبت‌نام دوره جامع حکمت اشراق و اسفار اربعه — سال تحصیلی جدید",
    "announcement_bar_active": True,
    "bio_fa": "حجت الاسلام دکتر زنجیرزن حسینی، استاد خارج فقه، اصول، فلسفه و کلام اسلامی، با بیش از دو دهه تدریس در حوزه‌های علمیه و دانشگاه‌های برجسته، به تبیین برهانی معارف الهی اهتمام دارند.",
    "stat_years": "+۱۵ سال",
    "stat_sessions": "+۴۵۰ جلسه",
    "stat_books": "۲۱ دوره",
    "stat_students": "+۱,۴۰۰",
    "telegram_support": "https://t.me/Hekkmat7",
    "telegram_channel": "https://t.me/AlNajmosageb313",
    "eitaa_channel": "https://eitaa.com/Hekkmat7",
    "roadmap_title_fa": "سیر مطالعاتی و مراحل اجتهادی علوم عقلی",
    "roadmap_subtitle_fa": "ترتیب منطقی و گام‌به‌گام فراگیری علوم عقلی و نقلی، از مبادی تفکر تا قله‌های حکمت متعالیه و عرفان نظری",
    "footer_copyright_fa": "تمامی حقوق مادی و معنوی متعلق به پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی است.",
    "ai_welcome_message": "سلام! من دستیار هوشمند علمی پایگاه حجت الاسلام دکتر زنجیرزن حسینی هستم. می‌توانید هر پرسشی درباره دروس، کتب و مباحث فلسفی و کلامی بپرسید.",
    "suggested_questions": [
        "اصالت وجود در حکمت متعالیه چیست؟",
        "سلسله مراتب انوار در حکمت اشراق",
        "برهان صدیقین در اثبات واجب تعالی",
    ],
    "strict_corpus_only": True,
}

# Public router (unauthenticated routes)
router = APIRouter()

# Admin router (strictly authenticated admin-only routes)
admin_router = APIRouter(dependencies=[Depends(get_current_admin)])


# -------------------------------------------------------------------------
# Public CMS Endpoints
# -------------------------------------------------------------------------

@router.get("/public-config", summary="Get public dynamic site configuration")
async def get_public_config(db: AsyncSession = Depends(get_db)):
    """
    Returns live site configuration for hero, banner, bio, stats, links, and AI.
    Publicly accessible for instant frontend hydration.
    """
    res = await db.execute(select(SiteConfig).where(SiteConfig.key == "general"))
    row = res.scalar_one_or_none()
    if row:
        try:
            stored = json.loads(row.value_json)
        except Exception:
            stored = {}
        merged = {**DEFAULT_SITE_CONFIG, **stored}
        merged.pop("skyroom_default_url", None)
        merged["ai_enabled"] = bool(settings.AI_FEATURES_ENABLED)
        return merged
    public_defaults = {k: v for k, v in DEFAULT_SITE_CONFIG.items() if k != "skyroom_default_url"}
    public_defaults["ai_enabled"] = bool(settings.AI_FEATURES_ENABLED)
    return public_defaults


@router.get("/public-articles", summary="List published scholarly articles")
async def get_public_articles(db: AsyncSession = Depends(get_db)):
    """
    Returns all published scholarly articles from SQLite database.
    """
    res = await db.execute(select(ArticleModel).order_by(ArticleModel.created_at.desc()))
    articles = res.scalars().all()
    return [a.to_dict() for a in articles]


@router.get("/public-categories", summary="List scientific categories and disciplines")
async def get_public_categories(db: AsyncSession = Depends(get_db)):
    """
    Returns all active disciplines/categories from database.
    """
    res = await db.execute(select(Category).order_by(Category.display_order.asc()))
    cats = res.scalars().all()
    return [c.to_dict() for c in cats]


@admin_router.get("/observability/metrics", summary="Get platform SRE and observability metrics")
async def get_observability_metrics(db: AsyncSession = Depends(get_db)):
    """
    Returns live database and runtime metrics for authenticated admin monitoring.
    """
    import sys
    import platform
    from sqlalchemy import func
    from backend.app.models.models import BackgroundJob, OutboxEvent, User

    db_url = settings.DATABASE_URL or ""
    db_type = "postgresql" if "postgres" in db_url else "sqlite"

    counts = {
        "users": 0,
        "courses": 0,
        "orders": 0,
        "background_jobs_pending": 0,
        "background_jobs_failed": 0,
        "outbox_pending": 0,
    }
    try:
        counts["users"] = int((await db.execute(select(func.count(User.id)))).scalar() or 0)
        counts["courses"] = int((await db.execute(select(func.count(Course.id)))).scalar() or 0)
        counts["orders"] = int((await db.execute(select(func.count(Order.id)))).scalar() or 0)
        counts["background_jobs_pending"] = int(
            (await db.execute(select(func.count(BackgroundJob.id)).where(BackgroundJob.status.in_(["pending", "running"])))).scalar() or 0
        )
        counts["background_jobs_failed"] = int(
            (await db.execute(select(func.count(BackgroundJob.id)).where(BackgroundJob.status.in_(["failed", "dlq", "dispatch_failed"])))).scalar() or 0
        )
        counts["outbox_pending"] = int(
            (await db.execute(select(func.count(OutboxEvent.id)).where(OutboxEvent.status == "pending"))).scalar() or 0
        )
    except Exception as exc:
        logger.warning("Observability DB counts failed: %s", exc)

    cpu_percent = None
    memory_usage_mb = None
    try:
        import psutil
        cpu_percent = psutil.cpu_percent(interval=None)
        memory_usage_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
    except Exception:
        pass

    return {
        "status": "healthy",
        "service": "hayat-platform-api",
        "scholar_identity": "حجت الاسلام دکتر زنجیرزن حسینی",
        "environment": settings.ENVIRONMENT,
        "queue_mode": get_active_queue_mode(),
        "database": {
            "type": db_type,
            "status": "connected",
        },
        "system": {
            "platform": platform.platform(),
            "python_version": sys.version.split()[0],
            "cpu_percent": cpu_percent,
            "memory_usage_mb": memory_usage_mb,
        },
        "performance": {
            "queue_pending": counts["background_jobs_pending"],
            "queue_failed": counts["background_jobs_failed"],
            "outbox_pending": counts["outbox_pending"],
        },
        "security_logs": [],
        "counts": counts,
    }


# -------------------------------------------------------------------------
# Admin Protected Cockpit Endpoints
# -------------------------------------------------------------------------

@admin_router.get("/", summary="Admin management status and scholar identity verification")
async def admin_root(admin: dict = Depends(get_current_admin)):
    """
    Root status check for administrative portal.
    Strictly restricted to admin role; unauthorized students receive HTTP 403.
    """
    return {
        "status": "ok",
        "role": "admin",
        "scholar_name": "حجت الاسلام دکتر زنجیرزن حسینی",
        "message": "پنل مدیریت حجت الاسلام دکتر زنجیرزن حسینی",
    }


@admin_router.get("/analytics", response_model=AdminAnalyticsResponse, summary="Get dashboard KPI analytics")
async def get_analytics(
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns real-time platform metrics: revenue, student enrollments, and audio streams.
    """
    return await admin_service.get_analytics(db=db)


@admin_router.put("/site-config", summary="Update site configuration")
async def update_site_config(
    req: SiteConfigRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Updates global website CMS settings (hero, bio, footer, links, banner, AI).
    Persists immediately in SQLite database.
    """
    res = await db.execute(select(SiteConfig).where(SiteConfig.key == "general"))
    row = res.scalar_one_or_none()
    current = dict(DEFAULT_SITE_CONFIG)
    if row:
        try:
            current.update(json.loads(row.value_json))
        except Exception:
            pass

    updates = req.model_dump(exclude_unset=True) if hasattr(req, "model_dump") else req.dict(exclude_unset=True)
    current.update(updates)

    if row:
        row.value_json = json.dumps(current, ensure_ascii=False)
        row.updated_at = datetime.utcnow()
    else:
        row = SiteConfig(key="general", value_json=json.dumps(current, ensure_ascii=False))
        db.add(row)
    await db.flush()
    return {"success": True, "config": current}


# --- Course & Chapter Studio ---

@admin_router.post("/courses/create", summary="Create new academic lecture series")
async def create_course(
    req: CourseCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    course = await admin_service.create_course(req.dict(), db=db)
    return {"success": True, "course": course}


@admin_router.put("/courses/{course_id}", summary="Update course metadata and settings")
async def update_course(
    course_id: str,
    req: CourseUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    updated = await admin_service.update_course(course_id=course_id, data=req.dict(exclude_unset=True), db=db)
    return {"success": True, "course": updated}


@admin_router.delete("/courses/{course_id}", summary="Delete course from catalog")
async def delete_course(
    course_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    deleted = await admin_service.delete_course(course_id=course_id, db=db)
    return {"success": True, "course": deleted}


@admin_router.post("/courses/{course_id}/chapters", summary="Add audio lecture chapter")
async def add_chapter(
    course_id: str,
    req: ChapterCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if settings.AI_FEATURES_ENABLED:
        try:
            get_active_queue_mode()
        except QueueUnavailableError as exc:
            raise AppException(
                message="سرویس صف پردازش رسانه در دسترس نیست.",
                code="QUEUE_UNAVAILABLE",
                status_code=503,
            ) from exc

    import copy
    from backend.app.services.course_service import course_service

    mem_snapshot = None
    for c in course_service.courses:
        if c.get("id") == course_id:
            mem_snapshot = (c, copy.deepcopy(c.get("syllabus", [])), c.get("sessions_count"))
            break

    new_chapter = await admin_service.add_chapter(course_id=course_id, data=req.dict(), db=db)
    if not settings.AI_FEATURES_ENABLED:
        return {
            "success": True,
            "chapter": new_chapter,
            "queued": False,
            "ai_enabled": False,
            "message": "جلسه ثبت شد (پردازش خودکار صوت به متن فعلاً غیرفعال است).",
        }
    try:
        c_obj = await course_service.get_course_by_id_async(course_id=course_id, db=db)
        chapter_id = new_chapter.get("id", 1)
        job_info = await enqueue_job(
            db=db,
            queue_name=QUEUE_MEDIA_TRANSCRIBE,
            task_name="transcribe_and_summarize_chapter",
            payload={
                "course_id": course_id,
                "course_title": c_obj.get("title", course_id),
                "chapter_id": chapter_id,
                "chapter_title": new_chapter.get("title", "جلسه جدید"),
                "media_url": new_chapter.get("audio_stream_url") or "",
                "media_type": new_chapter.get("media_type", "hybrid"),
            },
            idempotency_key=f"transcribe:{course_id}:{chapter_id}:create",
        )
    except QueueUnavailableError as exc:
        await db.rollback()
        if mem_snapshot is not None:
            c_ref, old_syllabus, old_count = mem_snapshot
            c_ref["syllabus"] = old_syllabus
            if old_count is not None:
                c_ref["sessions_count"] = old_count
        raise AppException(
            message="سرویس صف پردازش رسانه در دسترس نیست.",
            code="QUEUE_UNAVAILABLE",
            status_code=503,
        ) from exc
    return {
        "success": True,
        "chapter": new_chapter,
        "job_id": job_info.get("job_id"),
        "queue": QUEUE_MEDIA_TRANSCRIBE,
    }


@admin_router.put("/courses/{course_id}/chapters/{chapter_id}", summary="Update chapter metadata")
async def update_chapter(
    course_id: str,
    chapter_id: int,
    req: ChapterUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if settings.AI_FEATURES_ENABLED:
        try:
            get_active_queue_mode()
        except QueueUnavailableError as exc:
            raise AppException(
                message="سرویس صف پردازش رسانه در دسترس نیست.",
                code="QUEUE_UNAVAILABLE",
                status_code=503,
            ) from exc

    import copy
    from backend.app.services.course_service import course_service

    mem_snapshot = None
    for c in course_service.courses:
        if c.get("id") == course_id:
            mem_snapshot = (c, copy.deepcopy(c.get("syllabus", [])), c.get("sessions_count"))
            break

    updated = await admin_service.update_chapter(
        course_id=course_id,
        chapter_id=chapter_id,
        data=req.dict(exclude_unset=True),
        db=db,
    )
    if not settings.AI_FEATURES_ENABLED:
        return {
            "success": True,
            "chapter": updated,
            "queued": False,
            "ai_enabled": False,
            "message": "جلسه به‌روزرسانی شد (پردازش خودکار صوت به متن فعلاً غیرفعال است).",
        }
    try:
        try:
            c_obj = await course_service.get_course_by_id_async(course_id=course_id, db=db)
            course_title_for_job = c_obj.get("title", course_id)
        except Exception as lookup_exc:
            logger.debug("Falling back to DB Course title during chapter update: %s", lookup_exc)
            db_c_res = await db.execute(select(Course.title_fa).where(Course.id == course_id))
            course_title_for_job = db_c_res.scalar_one_or_none() or course_id
        job_info = await enqueue_job(
            db=db,
            queue_name=QUEUE_MEDIA_TRANSCRIBE,
            task_name="transcribe_and_summarize_chapter",
            payload={
                "course_id": course_id,
                "course_title": course_title_for_job,
                "chapter_id": chapter_id,
                "chapter_title": updated.get("title", f"جلسه {chapter_id}"),
                "media_url": updated.get("video_stream_url") or updated.get("audio_stream_url") or "",
                "media_type": updated.get("media_type", "hybrid"),
            },
        )
    except QueueUnavailableError as exc:
        await db.rollback()
        if mem_snapshot is not None:
            c_ref, old_syllabus, old_count = mem_snapshot
            c_ref["syllabus"] = old_syllabus
            if old_count is not None:
                c_ref["sessions_count"] = old_count
        raise AppException(
            message="سرویس صف پردازش رسانه در دسترس نیست.",
            code="QUEUE_UNAVAILABLE",
            status_code=503,
        ) from exc
    return {
        "success": True,
        "chapter": updated,
        "job_id": job_info.get("job_id"),
        "queue": QUEUE_MEDIA_TRANSCRIBE,
    }


@admin_router.delete("/courses/{course_id}/chapters/{chapter_id}", summary="Delete chapter from course")
async def delete_chapter(
    course_id: str,
    chapter_id: int,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    deleted = False
    if db is not None:
        stmt = select(Lesson).where(Lesson.course_id == course_id, Lesson.session_number == chapter_id)
        res = await db.execute(stmt)
        lesson = res.scalar_one_or_none()
        if lesson:
            await db.delete(lesson)
            await db.flush()
            deleted = True
    if not deleted:
        deleted = course_service.delete_chapter(course_id=course_id, chapter_id=chapter_id)
    await course_service.invalidate_courses_cache(course_id)
    return {"success": deleted, "course_id": course_id, "chapter_id": chapter_id}


# --- Articles Studio ---

@admin_router.post("/articles", summary="Create scholarly article")
async def create_article(
    req: ArticleCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    art_id = req.id or f"art-{uuid.uuid4().hex[:8]}"
    slug = req.slug or f"article-{uuid.uuid4().hex[:6]}"
    title = req.title_fa or req.title or "مقاله علمی جدید"
    article = ArticleModel(
        id=art_id,
        slug=slug,
        title_fa=title,
        title_ar=req.title_ar,
        title_en=req.title_en,
        category_fa=req.category_fa or "فلسفه",
        category_ar=req.category_ar,
        category_en=req.category_en,
        read_time_fa=req.read_time_fa or "۱۰ دقیقه مطالعه",
        read_time_ar=req.read_time_ar,
        read_time_en=req.read_time_en,
        publish_date_fa=req.publish_date_fa or "۱۴۰۳",
        publish_date_ar=req.publish_date_ar,
        publish_date_en=req.publish_date_en,
        abstract_fa=req.abstract_fa or "",
        abstract_ar=req.abstract_ar,
        abstract_en=req.abstract_en,
        content_fa=req.content_fa or "",
        content_ar=req.content_ar,
        content_en=req.content_en,
        pdf_url=req.pdf_url,
        author=req.author or "حجت الاسلام دکتر زنجیرزن حسینی",
    )
    db.add(article)
    await db.flush()
    return {"success": True, "article": article.to_dict()}


@admin_router.put("/articles/{id}", summary="Update scholarly article")
async def update_article(
    id: str,
    req: ArticleUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(ArticleModel).where(ArticleModel.id == id))
    art = res.scalar_one_or_none()
    if not art:
        raise AppException(f"مقاله با شناسه «{id}» یافت نشد.", status_code=404)
    data = req.model_dump(exclude_unset=True) if hasattr(req, "model_dump") else req.dict(exclude_unset=True)
    for k, v in data.items():
        if v is not None and hasattr(art, k):
            setattr(art, k, v)
    await db.flush()
    return {"success": True, "article": art.to_dict()}


@admin_router.delete("/articles/{id}", summary="Delete scholarly article")
async def delete_article(
    id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(ArticleModel).where(ArticleModel.id == id))
    art = res.scalar_one_or_none()
    if not art:
        raise AppException(f"مقاله با شناسه «{id}» یافت نشد.", status_code=404)
    await db.delete(art)
    await db.flush()
    return {"success": True, "id": id}


# --- Categories Studio ---

@admin_router.post("/categories", summary="Create scientific discipline category")
async def create_category(
    req: CategoryCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    cat_id = req.id or f"cat-{uuid.uuid4().hex[:8]}"
    slug = req.slug or f"cat-{uuid.uuid4().hex[:6]}"
    cat = Category(
        id=cat_id,
        name=req.name,
        slug=slug,
        description=req.description,
        icon_name=req.icon_name or "Compass",
        display_order=req.display_order or 0,
    )
    db.add(cat)
    await db.flush()
    return {"success": True, "category": cat.to_dict()}


@admin_router.put("/categories/{id}", summary="Update scientific discipline category")
async def update_category(
    id: str,
    req: CategoryUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Category).where(Category.id == id))
    cat = res.scalar_one_or_none()
    if not cat:
        raise AppException(f"دسته‌بندی با شناسه «{id}» یافت نشد.", status_code=404)
    data = req.model_dump(exclude_unset=True) if hasattr(req, "model_dump") else req.dict(exclude_unset=True)
    for k, v in data.items():
        if v is not None and hasattr(cat, k):
            setattr(cat, k, v)
    await db.flush()
    return {"success": True, "category": cat.to_dict()}


@admin_router.delete("/categories/{id}", summary="Delete scientific discipline category")
async def delete_category(
    id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Category).where(Category.id == id))
    cat = res.scalar_one_or_none()
    if not cat:
        raise AppException(f"دسته‌بندی با شناسه «{id}» یافت نشد.", status_code=404)
    await db.delete(cat)
    await db.flush()
    return {"success": True, "id": id}


# --- Books Studio ---

@admin_router.post("/books", summary="Create book")
async def create_book(
    req: BookCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from backend.app.core.pricing import PriceParseError, parse_toman_price

    book_id = req.id or f"book-{uuid.uuid4().hex[:8]}"
    p_str = str(req.price or "۳۵۰,۰۰۰")
    phys_str = str(req.physical_price or "۳۹۰,۰۰۰")
    try:
        price_tomans = parse_toman_price(p_str)
        physical_price_tomans = parse_toman_price(phys_str)
    except PriceParseError as exc:
        raise AppException(message=f"قیمت کتاب نامعتبر است: {exc}", code="INVALID_PRICE", status_code=422)

    res = await db.execute(select(BookModel).where(BookModel.id == book_id))
    existing = res.scalar_one_or_none()
    if existing:
        book_dict = existing.to_dict()
    else:
        db_book = BookModel(
            id=book_id,
            title=req.title,
            subtitle=req.subtitle,
            author=req.author or "حجت الاسلام دکتر زنجیرزن حسینی",
            publisher=req.publisher or "انتشارات حیات",
            print_edition=req.print_edition or "چاپ اول",
            pages_count=req.pages_count or 350,
            isbn=req.isbn or "978-600-1234-56-7",
            price=p_str,
            physical_price=phys_str,
            price_tomans=price_tomans,
            physical_price_tomans=physical_price_tomans,
            stock=req.stock or 50,
            cover_image=req.cover_image or "/images/book_cover_real.jpg",
            synopsis=req.synopsis,
            is_coming_soon=bool(req.is_coming_soon),
        )
        db.add(db_book)
        await db.flush()
        book_dict = db_book.to_dict()
    return {"success": True, "book": book_dict}


@admin_router.put("/books/{book_id}", summary="Update book metadata and price")
async def update_book(
    book_id: str,
    req: BookUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    updates = req.model_dump(exclude_unset=True) if hasattr(req, "model_dump") else req.dict(exclude_unset=True)
    updated = await book_service.update_book_async(book_id=book_id, updates=updates, db=db)
    return {"success": True, "book": updated}


@admin_router.delete("/books/{book_id}", summary="Delete book")
async def delete_book(
    book_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        book_service.delete_book(book_id)
    except Exception:
        pass
    if db is not None:
        res = await db.execute(select(BookModel).where(BookModel.id == book_id))
        db_book = res.scalar_one_or_none()
        if db_book:
            await db.delete(db_book)
            await db.flush()
    return {"success": True, "book_id": book_id}


# --- Coupons Studio ---

@admin_router.get("/coupons", summary="List promotional coupons for admin")
async def get_admin_coupons(
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Coupon))
    coupons = res.scalars().all()
    if coupons:
        return [c.to_dict() for c in coupons]
    return coupon_service.list_coupons()


@admin_router.post("/coupons", summary="Create promotional coupon")
async def create_coupon(
    req: CouponCreateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    code_upper = req.code.strip().upper()
    coupon_service.add_coupon(
        code=code_upper,
        discount_percent=req.discount_percent,
        expires_at=req.expires_at,
        is_active=req.is_active if req.is_active is not None else True,
    )
    res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
    db_c = res.scalar_one_or_none()
    if db_c:
        db_c.discount_percent = req.discount_percent
        db_c.max_uses = req.max_uses or 100
        db_c.expires_at = req.expires_at or "2027-12-30T23:59:59"
        db_c.is_active = req.is_active if req.is_active is not None else True
    else:
        db_c = Coupon(
            code=code_upper,
            discount_percent=req.discount_percent,
            max_uses=req.max_uses or 100,
            used_count=0,
            expires_at=req.expires_at or "2027-12-30T23:59:59",
            is_active=req.is_active if req.is_active is not None else True,
        )
        db.add(db_c)
    await db.flush()
    return {"success": True, "coupon": db_c.to_dict()}


@admin_router.put("/coupons/{code}/toggle", summary="Toggle coupon active status")
async def toggle_coupon(
    code: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    code_upper = code.strip().upper()
    try:
        mem_res = coupon_service.toggle_coupon(code_upper)
    except Exception:
        mem_res = None

    res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
    db_c = res.scalar_one_or_none()
    if db_c:
        db_c.is_active = not db_c.is_active
        await db.flush()
        curr = db_c.is_active
    else:
        curr = mem_res.get("active", True) if mem_res else True
    return {"success": True, "code": code_upper, "active": curr}


@admin_router.delete("/coupons/{code}", summary="Delete promotional coupon")
async def delete_coupon(
    code: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    code_upper = code.strip().upper()
    try:
        coupon_service.delete_coupon(code_upper)
    except Exception:
        pass
    res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
    db_c = res.scalar_one_or_none()
    if db_c:
        await db.delete(db_c)
        await db.flush()
    return {"success": True, "code": code_upper}


# --- Orders Management ---

@admin_router.post("/orders/update-status", summary="Update student order fulfillment status (POST)")
async def update_order_status_post(
    req: OrderStatusUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if not req.order_id:
        raise AppException("شناسه سفارش (order_id) الزامی است.", status_code=400)
    target_status = req.new_status or req.status
    if not target_status:
        raise AppException("وضعیت جدید سفارش (new_status) الزامی است.", status_code=400)
    updated = await admin_service.update_order_status_db(
        order_id=req.order_id,
        status=target_status,
        postal_barcode=req.postal_barcode or req.postal_barcode_24digit,
        db=db,
    )
    return {"success": True, "order": updated}


@admin_router.put("/orders/{order_id}/status", summary="Update student order fulfillment status (PUT)")
async def update_order_status(
    order_id: str,
    req: OrderStatusUpdateRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    target_status = req.new_status or req.status
    if not target_status:
        raise AppException("وضعیت جدید سفارش (new_status) الزامی است.", status_code=400)
    updated = await admin_service.update_order_status_db(
        order_id=order_id,
        status=target_status,
        postal_barcode=req.postal_barcode or req.postal_barcode_24digit,
        db=db,
    )
    return {"success": True, "order": updated}


# --- Media File Upload ---

ALLOWED_MEDIA_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".mp4", ".webm", ".mkv", ".mov", ".jpg", ".jpeg", ".png", ".webp", ".pdf"}


@admin_router.post("/upload", summary="Upload media file (audio/video/cover image/PDF)")
async def upload_media(
    file: UploadFile = File(...),
    public: bool = Form(default=False),
    admin: dict = Depends(get_current_admin),
):
    import asyncio
    import tempfile
    from backend.app.core.file_validation import ALLOWED_IMAGE_EXTENSIONS, validate_media_upload

    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
    if ext not in ALLOWED_MEDIA_EXTENSIONS:
        raise AppException(
            "فرمت فایل ارسالی مجاز نیست. تنها فایل‌های صوتی، تصویری و اسناد PDF پشتیبانی می‌شوند.",
            status_code=400,
        )

    safe_name = f"{uuid.uuid4().hex[:12]}{ext}"
    is_public = (ext in ALLOWED_IMAGE_EXTENSIONS) or bool(public)
    object_key = f"{'public' if is_public else 'private'}/{safe_name}"
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    chunk_size = 1024 * 1024
    total_bytes = 0
    canonical_mime = ""
    tmp_path = ""

    try:
        fd, tmp_path = tempfile.mkstemp(prefix="hayat_upload_", suffix=ext)
        try:
            with os.fdopen(fd, "wb") as tmp_file:
                while True:
                    chunk = await file.read(chunk_size)
                    if not chunk:
                        break
                    if total_bytes == 0:
                        ext, canonical_mime = validate_media_upload(file.filename or "", chunk)
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise AppException(
                            f"حجم فایل بیش از سقف مجاز ({settings.MAX_UPLOAD_SIZE_MB} مگابایت) است.",
                            code="PAYLOAD_TOO_LARGE",
                            status_code=413,
                        )
                    tmp_file.write(chunk)
        except Exception:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

        if total_bytes == 0:
            raise AppException("فایل ارسالی خالی است.", code="EMPTY_FILE", status_code=400)

        # Route through Dual Storage Engine using streaming file upload (never buffers 500MB in RAM)
        file_url = await asyncio.to_thread(
            storage_service.upload_file_path,
            tmp_path,
            object_key,
            canonical_mime,
            not is_public,
        )
    except AppException:
        raise
    except Exception as exc:
        raise AppException(
            f"خطا در پردازش یا ذخیره‌سازی فایل: {str(exc)}",
            code="FILE_UPLOAD_ERROR",
            status_code=500,
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError as rm_exc:
                logger.warning("Could not remove temp upload file %s: %s", tmp_path, rm_exc)

    return {
        "success": True,
        "file_url": file_url,
        "object_key": object_key,
        "content_type": canonical_mime,
        "is_private": not is_public,
        "filename": safe_name,
        "original_filename": file.filename,
    }


# Include admin sub-router under main router
router.include_router(admin_router)


@router.get("/students-overview", summary="Get all students with enrolled courses, orders, and progress analytics")
async def get_students_overview(
    db: AsyncSession = Depends(get_db),
    admin: dict = Depends(get_current_admin),
):
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    from backend.app.models.models import User, Enrollment, Order, LessonProgress
    from backend.app.services.course_service import course_service

    users_res = await db.execute(
        select(User)
        .options(selectinload(User.enrollments), selectinload(User.orders).selectinload(Order.items))
        .order_by(User.created_at.desc())
    )
    users = users_res.scalars().all()

    prog_res = await db.execute(select(LessonProgress))
    all_progress = prog_res.scalars().all()
    prog_by_user: dict = {}
    for p in all_progress:
        prog_by_user.setdefault(p.user_id, []).append(p.to_dict())

    course_titles = {c["id"]: c["title"] for c in course_service.courses}

    students_list = []
    all_orders_list = []

    for u in users:
        active_enrolls = [e for e in (u.enrollments or []) if getattr(e, "status", "active") == "active"]
        enrolled_details = []
        user_progs = prog_by_user.get(u.id, [])

        for e in active_enrolls:
            cid = e.course_id
            c_progs = [p["progress_percent"] for p in user_progs if p["course_id"] == cid]
            avg_prog = int(sum(c_progs) / len(c_progs)) if c_progs else 0
            enrolled_details.append({
                "course_id": cid,
                "course_title": course_titles.get(cid, cid),
                "enrolled_at": e.enrolled_at.isoformat() if e.enrolled_at else None,
                "progress_percent": avg_prog,
            })

        user_orders = []
        total_spent = 0
        for o in (u.orders or []):
            o_dict = o.to_dict()
            o_dict["customer_name"] = u.full_name or "دانشجو"
            o_dict["customer_phone"] = u.mobile
            user_orders.append(o_dict)
            all_orders_list.append(o_dict)
            if o.status in ("paid", "completed", "delivered", "shipped"):
                total_spent += int(o.total_amount or 0)

        students_list.append({
            "id": u.id,
            "full_name": u.full_name or "دانشجوی حیات",
            "phone": u.mobile,
            "role": u.role,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "enrolled_courses_count": len(enrolled_details),
            "enrolled_courses": enrolled_details,
            "orders_count": len(user_orders),
            "total_spent": total_spent,
            "orders": user_orders,
        })

    # Also include guest orders if any
    guest_orders_res = await db.execute(
        select(Order).options(selectinload(Order.items)).where(Order.user_id.is_(None)).order_by(Order.created_at.desc())
    )
    for go in guest_orders_res.scalars().all():
        go_dict = go.to_dict()
        go_dict["customer_name"] = go.recipient_name or "کاربر مهمان"
        go_dict["customer_phone"] = go.recipient_phone or "—"
        all_orders_list.append(go_dict)

    all_orders_list.sort(key=lambda x: x.get("created_at") or "", reverse=True)

    return {
        "students": students_list,
        "orders": all_orders_list,
    }


@router.post("/courses/{course_id}/handouts", summary="Upload or index a Professor PDF/Text Handout into Course RAG")
async def upload_and_index_course_handout(
    course_id: str,
    payload: dict,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if not settings.AI_FEATURES_ENABLED:
        raise AppException(
            message="ایندکس هوشمند جزوات و دستیار هوشمند به‌زودی فعال می‌شوند.",
            code="AI_COMING_SOON",
            status_code=503,
        )
    from backend.app.services.course_service import course_service
    try:
        c_obj = course_service.get_course_by_id(course_id)
        c_title = c_obj.get("title", course_id)
    except Exception:
        c_title = course_id

    handout_title = payload.get("title", "جزوه رسمی دوره")
    job = await enqueue_job(
        db=db,
        queue_name=QUEUE_DOCUMENTS_INGEST,
        task_name="ingest_course_handout",
        payload={
            "course_id": course_id,
            "course_title": c_title,
            "handout_title": handout_title,
            "file_url": payload.get("file_url", ""),
            "chapter_id": payload.get("chapter_id"),
            "raw_text": payload.get("raw_text"),
        },
        idempotency_key=payload.get("idempotency_key"),
    )
    return {
        "success": True,
        "queued": True,
        "job_id": job["job_id"],
        "queue": QUEUE_DOCUMENTS_INGEST,
        "status": job.get("status", "pending"),
        "course_id": course_id,
        "handout_title": handout_title,
    }


@router.get("/jobs", summary="List background queue jobs")
async def list_background_jobs(
    queue_name: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from backend.app.models.models import BackgroundJob

    stmt = select(BackgroundJob).order_by(desc(BackgroundJob.created_at)).limit(limit)
    if queue_name:
        stmt = stmt.where(BackgroundJob.queue_name == queue_name)
    if status:
        stmt = stmt.where(BackgroundJob.status == status)
    res = await db.execute(stmt)
    jobs = [j.to_dict() for j in res.scalars().all()]
    return {"jobs": jobs, "count": len(jobs)}


@router.get("/jobs/{job_id}", summary="Get background job status by ID")
async def get_background_job_status(
    job_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from backend.app.models.models import BackgroundJob

    res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
    job = res.scalar_one_or_none()
    if not job:
        raise EntityNotFoundException("کار پس‌زمینه مورد نظر یافت نشد.")
    return job.to_dict()


@router.post("/outbox/publish", summary="Relay pending transactional outbox events to queues")
async def trigger_outbox_publish(
    limit: int = Query(default=50, ge=1, le=500),
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await OutboxPublisher.publish_pending(db, limit=limit)
    return {"success": True, **result}


@router.get("/reviews", response_model=List[AdminReviewResponse], summary="List all course reviews for moderation")
async def list_admin_reviews(
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns all submitted course reviews across the platform for moderation.
    """
    from backend.app.services.review_service import review_service
    return await review_service.get_all_reviews_for_admin(db=db)


@router.delete("/reviews/{review_id}", summary="Delete inappropriate review")
async def delete_admin_review(
    review_id: str,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Deletes an offensive or spam review.
    """
    from backend.app.services.review_service import review_service
    await review_service.delete_review_by_admin(db=db, review_id=review_id)
    return {"success": True, "detail": "دیدگاه با موفقیت حذف شد."}


@router.post("/users/{user_id}/ban-comments", summary="Ban or unban user from commenting")
async def ban_user_from_comments(
    user_id: str,
    payload: dict,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Bans or unbans a user from submitting reviews and comments.
    """
    from backend.app.services.review_service import review_service
    is_banned = bool(payload.get("is_banned", True))
    return await review_service.ban_user_from_comments(db=db, user_id=user_id, is_banned=is_banned)


@router.get("/payments/reconciliation", summary="List payment transactions needing reconciliation or refund")
async def list_payments_needing_reconciliation(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import or_
    from backend.app.models.models import PaymentTransaction

    stmt = select(PaymentTransaction)
    if status:
        stmt = stmt.where(PaymentTransaction.status == status)
    else:
        stmt = stmt.where(
            or_(
                PaymentTransaction.status.in_(["initiating", "verifying", "needs_reconciliation"]),
                PaymentTransaction.needs_refund == True,  # noqa: E712
            )
        )
    stmt = stmt.order_by(PaymentTransaction.updated_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return {"transactions": [r.to_dict() for r in rows], "count": len(rows)}


@router.post("/payments/{authority}/reconcile", summary="Run live gateway reconciliation for a payment transaction")
async def trigger_admin_payment_reconcile(
    authority: str,
    admin: dict = Depends(get_current_admin),
):
    from backend.app.services.payment_reconciliation import reconcile_single_payment

    result = await reconcile_single_payment(authority, force=True)
    return {"success": True, **result}


@router.post("/payments/{authority}/resolve", summary="Manually resolve a stuck or refund-flagged payment")
async def resolve_admin_payment(
    authority: str,
    payload: dict,
    admin: dict = Depends(get_current_admin),
):
    from backend.app.services.payment_reconciliation import resolve_payment_manually

    action = str(payload.get("action") or "").strip()
    admin_note = str(payload.get("admin_note") or "").strip()
    return await resolve_payment_manually(
        authority=authority,
        action=action,
        admin_user_id=str(admin.get("id") or "admin"),
        admin_note=admin_note,
    )

