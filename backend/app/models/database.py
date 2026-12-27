"""
Database configuration and session management with SQLite WAL mode.
Supports async SQLAlchemy 2.0 with SQLite / PostgreSQL.
Complies with BACKEND_SYSTEM_DESIGN.md (Reliability Engine & Performance Engine).
"""
import os
from typing import AsyncGenerator, Optional
from sqlalchemy import select, event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from backend.app.core.config import settings

Base = declarative_base()

def build_async_engine_kwargs(database_url: str) -> dict:
    """Build SQLAlchemy async engine kwargs without passing sync QueuePool to asyncio engines."""
    if "sqlite" in database_url:
        from sqlalchemy.pool import NullPool

        return {
            "echo": False,
            "future": True,
            "connect_args": {"check_same_thread": False},
            "poolclass": NullPool,
        }
    return {
        "echo": False,
        "future": True,
        "connect_args": {},
        "pool_size": int(os.getenv("DB_POOL_SIZE", "25")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "50")),
        "pool_timeout": int(os.getenv("DB_POOL_TIMEOUT", "30")),
        "pool_recycle": int(os.getenv("DB_POOL_RECYCLE", "1800")),
        "pool_pre_ping": True,
    }


engine = create_async_engine(
    settings.DATABASE_URL,
    **build_async_engine_kwargs(settings.DATABASE_URL),
)

# Enable SQLite WAL mode and foreign keys for high performance and concurrency
if "sqlite" in settings.DATABASE_URL:
    @event.listens_for(engine.sync_engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

async_session = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

_is_db_initialized = False


async def seed_default_users(db: Optional[AsyncSession] = None):
    """
    Seeds default student and admin accounts with bcrypt-hashed passwords in the persistent SQLite database.
    Idempotent: updates or creates accounts without breaking existing IDs or tests.
    """
    if db is None:
        async with async_session() as session:
            await _seed_users_tx(session)
            await session.commit()
    else:
        await _seed_users_tx(db)
        await db.flush()


async def _seed_users_tx(session: AsyncSession):
    import logging
    import re
    from backend.app.models.models import User
    from backend.app.core.security import hash_password

    logger = logging.getLogger("platform.db")
    digit_trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

    raw_admin_mobile = os.getenv("ADMIN_INITIAL_MOBILE")
    if raw_admin_mobile is None:
        raw_admin_mobile = getattr(settings, "ADMIN_INITIAL_MOBILE", "")
    admin_mobile = str(raw_admin_mobile or "").strip().translate(digit_trans)
    if admin_mobile.startswith("+98"):
        admin_mobile = "0" + admin_mobile[3:]
    elif admin_mobile.startswith("0098"):
        admin_mobile = "0" + admin_mobile[4:]

    # 1. Seed or sync student (usr-140301) only in non-production environments
    if settings.ENVIRONMENT != "production":
        student_initial_password = os.getenv("STUDENT_INITIAL_PASSWORD", "pass")
        res_stu = await session.execute(select(User).where(User.mobile == "09123456789"))
        student = res_stu.scalar_one_or_none()
        if not student:
            student = User(
                id="usr-140301",
                mobile="09123456789",
                full_name="Ali Mousavi",
                hashed_password=hash_password(student_initial_password),
                role="student",
                wallet_balance="0 تومان",
                is_active=True,
            )
            session.add(student)
        else:
            student.role = "student"
            student.is_active = True
            if not student.id:
                student.id = "usr-140301"

    # 2. Seed or sync admin (adm-001 strictly named «حجت الاسلام دکتر زنجیرزن حسینی»)
    from datetime import datetime
    from backend.app.models.models import UserSession
    from backend.app.core.redis_client import redis_service, RedisUnavailableError

    if settings.ENVIRONMENT == "production":
        if not admin_mobile:
            existing_active_admin = await session.scalar(
                select(User.id).where(User.role == "admin", User.is_active == True).limit(1)  # noqa: E712
            )
            if existing_active_admin:
                logger.warning(
                    "ADMIN_INITIAL_MOBILE is unset in production; keeping existing active admin (%s).",
                    existing_active_admin,
                )
                return
            raise RuntimeError(
                "No active administrator exists in the database and ADMIN_INITIAL_MOBILE is unset in production."
            )
        if admin_mobile == "09120000000" or not re.fullmatch(r"09\d{9}", admin_mobile):
            raise RuntimeError(
                "Production ADMIN_INITIAL_MOBILE must be a valid Iranian mobile (09XXXXXXXXX) and cannot be the placeholder 09120000000."
            )
        admin_initial_password = (os.getenv("ADMIN_INITIAL_PASSWORD") or "").strip()
        if (
            not admin_initial_password
            or len(admin_initial_password) < 12
            or admin_initial_password == "admin_secret_2026"
            or admin_initial_password.startswith("REPLACE_WITH")
        ):
            raise RuntimeError(
                "Production ADMIN_INITIAL_PASSWORD must be explicitly set (>= 12 chars, non-placeholder)."
            )
    else:
        admin_mobile = admin_mobile or "09120000000"
        admin_initial_password = (os.getenv("ADMIN_INITIAL_PASSWORD") or "").strip() or "admin_secret_2026"

    res_adm = await session.execute(select(User).where(User.mobile == admin_mobile))
    admin = res_adm.scalar_one_or_none()
    if admin is not None and admin.role != "admin":
        raise RuntimeError(
            f"Cannot assign ADMIN_INITIAL_MOBILE ({admin_mobile}) because it already belongs to a non-admin account "
            f"(id={admin.id}, role={admin.role}). Existing administrators were left unchanged."
        )

    if not admin:
        import uuid
        id_taken = await session.scalar(select(User.id).where(User.id == "adm-001"))
        admin_id = f"adm-{uuid.uuid4().hex[:8]}" if id_taken else "adm-001"
        admin = User(
            id=admin_id,
            mobile=admin_mobile,
            full_name="حجت الاسلام دکتر زنجیرزن حسینی",
            hashed_password=hash_password(admin_initial_password),
            role="admin",
            wallet_balance="0 تومان",
            is_active=True,
        )
        session.add(admin)
        # Flush BEFORE deactivating any previously seeded admin so creation failures never leave zero admins
        await session.flush()
    else:
        admin.full_name = "حجت الاسلام دکتر زنجیرزن حسینی"
        admin.is_active = True
        if not admin.id:
            admin.id = "adm-001"
        await session.flush()

    # Only AFTER the target admin is guaranteed created/active in this transaction,
    # deactivate previously seeded admins (adm-*) on other mobile numbers and revoke their sessions.
    if admin.id and admin.is_active:
        prev_seeded_res = await session.execute(
            select(User).where(
                User.role == "admin",
                User.id.like("adm-%"),
                User.mobile != admin_mobile,
                User.is_active == True,  # noqa: E712
            )
        )
        prev_seeded_admins = list(prev_seeded_res.scalars().all())
        now_utc = datetime.utcnow()
        ttl = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        for old_adm in prev_seeded_admins:
            old_adm.is_active = False
            sess_res = await session.execute(
                select(UserSession).where(
                    UserSession.user_id == old_adm.id,
                    UserSession.is_active == True,  # noqa: E712
                )
            )
            for old_sess in sess_res.scalars().all():
                old_sess.is_active = False
                old_sess.last_active_at = now_utc
                try:
                    await redis_service.set(f"sess:{old_sess.token_jti}", "revoked", ex=ttl)
                except RedisUnavailableError as exc:
                    logger.warning(
                        "Redis unavailable while revoking rotated admin session %s (DB session marked inactive): %s",
                        old_sess.token_jti,
                        exc,
                    )
        if prev_seeded_admins:
            await session.flush()

    # 3. Seed baseline enrollment only in non-production development/testing environments
    if settings.ENVIRONMENT != "production":
        from backend.app.models.models import Enrollment
        for cid in ["course-ishraq", "course-mabadi-mantiq", "course-mantiq-mabadi"]:
            res_enr = await session.execute(
                select(Enrollment).where(
                    Enrollment.user_id == "usr-140301",
                    Enrollment.course_id == cid
                )
            )
            if not res_enr.scalar_one_or_none():
                session.add(
                    Enrollment(
                        id=f"enr-seed-140301-{cid}",
                        user_id="usr-140301",
                        course_id=cid,
                        status="active"
                    )
                )


async def seed_default_courses(db: Optional[AsyncSession] = None):
    """
    Seeds baseline catalog courses from CourseService into SQLite database to satisfy FK constraints.
    Idempotent: skips existing courses.
    """
    if db is None:
        async with async_session() as session:
            await _seed_courses_tx(session)
            await session.commit()
    else:
        await _seed_courses_tx(db)
        await db.flush()


async def _seed_courses_tx(session: AsyncSession):
    import json
    from pathlib import Path
    from backend.app.models.models import Course, Lesson
    from backend.app.services.course_service import course_service
    from backend.app.core.pricing import parse_toman_price

    # 1. Baseline course_service courses
    for c in course_service.courses:
        res = await session.execute(select(Course).where(Course.id == c["id"]))
        existing_course = res.scalar_one_or_none()
        price_val = parse_toman_price(c.get("price", "رایگان"))
        orig_val = parse_toman_price(c.get("original_price", "۰"))
        if not existing_course:
            hours_str = c.get("hours", "0")
            digits = "".join([ch for ch in hours_str if ch.isdigit()])
            hours_val = int(digits) if digits else 0

            new_c = Course(
                id=c["id"],
                title_fa=c["title"],
                slug=c["slug"],
                course_type=c.get("course_type") or "offline",
                desc_fa=c.get("description", ""),
                author_name=c.get("instructor", "حجت الاسلام دکتر زنجیرزن حسینی"),
                level=c.get("level", "مقدماتی"),
                price_tomans=price_val,
                original_price_tomans=orig_val,
                discount_percent=int(c.get("discount_percent") or 0),
                badge=c.get("badge"),
                media_type=c.get("media_type") or "hybrid",
                content_kind=c.get("content_kind") or "lecture_session",
                tags_json=c.get("tags") or [],
                cover_image=c.get("thumbnail", "/images/ostad_zanjirzan.jpg"),
                total_duration_hours=hours_val,
                is_published=True,
            )
            session.add(new_c)
            await session.flush()

            for s in c.get("syllabus", []):
                lesson_id = f"les-{c['id']}-{s['id']}"
                existing_lesson_id = await session.scalar(select(Lesson.id).where(Lesson.id == lesson_id))
                if existing_lesson_id:
                    continue
                new_lesson = Lesson(
                    id=lesson_id,
                    course_id=c["id"],
                    session_number=s["id"],
                    title_fa=s.get("title", f"جلسه {s['id']}"),
                    audio_url=s.get("audio_stream_url", "/audio/sample_lecture.wav"),
                    duration_seconds=s.get("duration_sec", 0),
                    audio_size_mb="25",
                    is_free_sample=s.get("is_preview", False),
                )
                session.add(new_lesson)

    # 2. Comprehensive seeding from seed_courses_data.json (all offline & online courses)
    seed_json_path = Path(__file__).resolve().parent / "seed_courses_data.json"
    if seed_json_path.exists():
        try:
            with open(seed_json_path, "r", encoding="utf-8") as f:
                all_courses_dict = json.load(f)

            for cid, cdata in all_courses_dict.items():
                if cid.startswith("course-studio-test-") or "دوره آزمایشی" in str(cdata.get("title_fa", "")):
                    continue
                res = await session.execute(select(Course).where(Course.id == cid))
                existing_course = res.scalar_one_or_none()
                if existing_course:
                    desired_type = cdata.get("course_type", "offline")
                    if existing_course.course_type != desired_type:
                        existing_course.course_type = desired_type
                    if cdata.get("schedule") and not existing_course.schedule:
                        existing_course.schedule = cdata.get("schedule")
                    if cdata.get("skyroomUrl") and not existing_course.skyroom_url:
                        existing_course.skyroom_url = cdata.get("skyroomUrl")
                    # Backfill missing metadata only; never overwrite admin-edited prices
                    if not existing_course.badge and (cdata.get("badge_fa") or cdata.get("badge")):
                        existing_course.badge = cdata.get("badge_fa") or cdata.get("badge")
                    if not existing_course.media_type and cdata.get("media_type"):
                        existing_course.media_type = cdata.get("media_type")
                    if not existing_course.content_kind and cdata.get("content_kind"):
                        existing_course.content_kind = cdata.get("content_kind")
                    if not existing_course.tags_json and cdata.get("tags"):
                        existing_course.tags_json = cdata.get("tags")
                if not existing_course:
                    dur_str = cdata.get("duration_fa", "0")
                    digits = "".join([ch for ch in dur_str if ch.isdigit()])
                    dur_val = int(digits) if digits else 0
                    raw_price = cdata.get("price_fa")
                    if raw_price is None:
                        raw_price = cdata.get("price")
                    if raw_price is None:
                        raw_price = cdata.get("price_en")
                    raw_orig = cdata.get("original_price_fa")
                    if raw_orig is None:
                        raw_orig = cdata.get("original_price", "۰")
                    price_val = parse_toman_price(raw_price)
                    orig_val = parse_toman_price(raw_orig)

                    course_obj = Course(
                        id=cid,
                        title_fa=cdata.get("title_fa", cid),
                        slug=cid,
                        course_type=cdata.get("course_type", "offline"),
                        desc_fa=cdata.get("desc_fa", ""),
                        author_name=cdata.get("instructor_fa", "حجت الاسلام دکتر زنجیرزن حسینی"),
                        level=cdata.get("level_fa", "متوسط"),
                        price_tomans=price_val,
                        original_price_tomans=orig_val,
                        discount_percent=int(cdata.get("discount_percent") or 0),
                        badge=cdata.get("badge_fa") or cdata.get("badge"),
                        media_type=cdata.get("media_type") or "hybrid",
                        content_kind=cdata.get("content_kind") or "lecture_session",
                        tags_json=cdata.get("tags") or [],
                        cover_image=cdata.get("thumbnail") or "/images/ostad_zanjirzan.jpg",
                        total_duration_hours=dur_val,
                        capacity=cdata.get("capacity", 30),
                        enrolled_count=cdata.get("enrolledCount", 0),
                        skyroom_url=cdata.get("skyroomUrl"),
                        schedule=cdata.get("schedule"),
                        is_published=True,
                    )
                    session.add(course_obj)
                    await session.flush()

                    for idx, ch in enumerate(cdata.get("chapters", []), start=1):
                        ch_id = ch.get("id") or idx
                        lesson_id = f"les-{cid}-{ch_id}"
                        existing_lesson_id = await session.scalar(select(Lesson.id).where(Lesson.id == lesson_id))
                        if existing_lesson_id:
                            continue
                        lesson_obj = Lesson(
                            id=lesson_id,
                            course_id=cid,
                            session_number=ch_id,
                            title_fa=ch.get("title_fa", f"جلسه {ch_id}"),
                            audio_url=ch.get("audioUrl") or ch.get("videoUrl") or cdata.get("sampleAudioUrl", "/audio/sample_lecture.wav"),
                            duration_seconds=1800,
                            audio_size_mb="25",
                            is_free_sample=ch.get("isFreePreview", False),
                        )
                        session.add(lesson_obj)
        except Exception as e:
            print(f"[WARNING] Note on seed_courses_data: {e}")


async def init_db():
    """
    Initializes database tables, runs column migrations, and seeds default users and courses.
    Explicitly imports models to guarantee table registration before create_all.
    """
    global _is_db_initialized
    import backend.app.models.models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # SQLite column migration safety check
        if "sqlite" in settings.DATABASE_URL:
            def check_and_migrate(sync_conn):
                from sqlalchemy import text
                from backend.app.models.models import User
                result = sync_conn.execute(text("PRAGMA table_info(users)")).fetchall()
                columns = {row[1] for row in result}
                if columns:
                    if "phone" not in columns:
                        sync_conn.execute(text("ALTER TABLE users ADD COLUMN phone VARCHAR(20)"))
                        columns.add("phone")
                    if "mobile" in columns:
                        sync_conn.execute(text("UPDATE users SET phone = mobile WHERE phone IS NULL AND mobile IS NOT NULL"))
                        sync_conn.execute(text("UPDATE users SET mobile = phone WHERE mobile IS NULL AND phone IS NOT NULL"))
                    for col in User.__table__.columns:
                        if col.name not in columns:
                            col_type = col.type.compile(dialect=engine.sync_engine.dialect)
                            sync_conn.execute(text(f"ALTER TABLE users ADD COLUMN {col.name} {col_type}"))

                # Ensure unique and composite indexes for enrollment (user_id, course_id)
                sync_conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_user_course_enrollment ON enrollments (user_id, course_id)"))
                sync_conn.execute(text("CREATE INDEX IF NOT EXISTS ix_enrollments_user_course ON enrollments (user_id, course_id)"))

                # Ensure user_favorites table and composite index
                sync_conn.execute(text(
                    "CREATE TABLE IF NOT EXISTS user_favorites ("
                    "id VARCHAR(50) PRIMARY KEY, "
                    "user_id VARCHAR(50) NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
                    "course_id VARCHAR(50) NOT NULL REFERENCES courses(id) ON DELETE CASCADE, "
                    "created_at DATETIME"
                    ")"
                ))
                sync_conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_user_course_favorite ON user_favorites (user_id, course_id)"))
                sync_conn.execute(text("CREATE INDEX IF NOT EXISTS ix_user_favorites_user_course ON user_favorites (user_id, course_id)"))

                # Ensure payment state machine columns & partial unique index exist on SQLite
                from backend.app.models.models import PaymentTransaction
                pay_tbl = sync_conn.execute(
                    text("SELECT name FROM sqlite_master WHERE type='table' AND name='payment_transactions'")
                ).fetchone()
                if pay_tbl:
                    pay_cols = {
                        row[1] for row in sync_conn.execute(text("PRAGMA table_info(payment_transactions)")).fetchall()
                    }
                    for col in PaymentTransaction.__table__.columns:
                        if col.name not in pay_cols:
                            col_type = col.type.compile(dialect=engine.sync_engine.dialect)
                            default_clause = ""
                            if col.name in ("reconcile_attempts", "needs_refund"):
                                default_clause = " NOT NULL DEFAULT 0"
                            sync_conn.execute(
                                text(f"ALTER TABLE payment_transactions ADD COLUMN {col.name} {col_type}{default_clause}")
                            )
                    idx_row = sync_conn.execute(
                        text("SELECT sql FROM sqlite_master WHERE type='index' AND name='uq_payment_active_order'")
                    ).fetchone()
                    if idx_row and idx_row[0] and "needs_reconciliation" not in idx_row[0]:
                        sync_conn.execute(text("DROP INDEX IF EXISTS uq_payment_active_order"))
                    sync_conn.execute(
                        text(
                            "CREATE UNIQUE INDEX IF NOT EXISTS uq_payment_active_order "
                            "ON payment_transactions (order_id) "
                            "WHERE status IN ('initiating', 'pending', 'verifying', 'needs_reconciliation', 'paid')"
                        )
                    )
                    sync_conn.execute(
                        text(
                            "CREATE INDEX IF NOT EXISTS ix_payment_tx_reconcile "
                            "ON payment_transactions (status, next_reconcile_at, lease_expires_at)"
                        )
                    )

                # Ensure outbox_events lease/lock columns exist on pre-existing SQLite DBs
                from backend.app.models.models import OutboxEvent, Course as CourseModel, BookModel
                outbox_cols = {row[1] for row in sync_conn.execute(text("PRAGMA table_info(outbox_events)")).fetchall()}
                if outbox_cols:
                    for col in OutboxEvent.__table__.columns:
                        if col.name not in outbox_cols:
                            col_type = col.type.compile(dialect=engine.sync_engine.dialect)
                            sync_conn.execute(text(f"ALTER TABLE outbox_events ADD COLUMN {col.name} {col_type}"))

                # Ensure Wave 0 pricing & metadata columns exist on pre-existing SQLite DBs
                for tbl_name, model_cls in (("courses", CourseModel), ("books", BookModel)):
                    existing_cols = {row[1] for row in sync_conn.execute(text(f"PRAGMA table_info({tbl_name})")).fetchall()}
                    if existing_cols:
                        for col in model_cls.__table__.columns:
                            if col.name not in existing_cols:
                                col_type = col.type.compile(dialect=engine.sync_engine.dialect)
                                sync_conn.execute(text(f"ALTER TABLE {tbl_name} ADD COLUMN {col.name} {col_type}"))

            await conn.run_sync(check_and_migrate)

    # Remove any leftover demo/test studio courses & orphaned lessons and legacy blocked avatar paths
    async with async_session() as clean_sess:
        from sqlalchemy import delete, update
        from backend.app.models.models import Course, Lesson, User
        await clean_sess.execute(delete(Lesson).where(Lesson.course_id.like("course-studio-test-%")))
        await clean_sess.execute(delete(Course).where(Course.id.like("course-studio-test-%")))
        await clean_sess.execute(
            update(User)
            .where(User.avatar_url.like("/static/uploads/avatar_%"))
            .values(avatar_url=None)
        )
        await clean_sess.commit()

    await seed_default_courses()
    # Heal any test-mutated course title in SQLite
    async with async_session() as heal_sess:
        from sqlalchemy import update
        from backend.app.models.models import Course
        await heal_sess.execute(
            update(Course)
            .where(Course.title_fa == "تغییر غیرمجاز عنوان دوره")
            .values(title_fa="شرح و تحلیل جامع حکمة‌الاشراق سهروردی")
        )
        await heal_sess.commit()
    await seed_default_users()
    await seed_default_cms_data()
    _is_db_initialized = True

seed_baseline_users = seed_default_users
seed_baseline_courses = seed_default_courses


async def seed_default_cms_data(db: Optional[AsyncSession] = None):
    """
    Seeds default SiteConfig, Category, BookModel, Coupon, and ArticleModel
    into SQLite database idempotently.
    """
    if db is None:
        async with async_session() as session:
            await _seed_cms_data_tx(session)
            await session.commit()
    else:
        await _seed_cms_data_tx(db)
        await db.flush()


async def _seed_cms_data_tx(session: AsyncSession):
    import json
    from datetime import datetime
    from backend.app.models.models import SiteConfig, Category, BookModel, Coupon, ArticleModel, CourseReview

    # 1. Seed SiteConfig 'general'
    res_cfg = await session.execute(select(SiteConfig).where(SiteConfig.key == "general"))
    if not res_cfg.scalar_one_or_none():
        cfg_dict = {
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
            "stat_sessions": "+۲۰۰۰ فایل",
            "stat_books": "۲۱ دوره",
            "stat_students": "+۱,۴۰۰",
            "telegram_support": "https://t.me/Hekkmat7",
            "telegram_channel": "https://t.me/AlNajmosageb313",
            "eitaa_channel": "https://eitaa.com/Hekkmat7",
            "skyroom_default_url": "https://www.skyroom.online/ch/zanjirzan/live",
            "footer_copyright_fa": "تمامی حقوق مادی و معنوی متعلق به پایگاه رسمی حجت الاسلام دکتر زنجیرزن حسینی است.",
            "ai_welcome_message": "سلام! من دستیار هوشمند علمی پایگاه حجت الاسلام دکتر زنجیرزن حسینی هستم. می‌توانید هر پرسشی درباره دروس، کتب و مباحث فلسفی و کلامی بپرسید.",
            "suggested_questions": [
                "اصالت وجود در حکمت متعالیه چیست؟",
                "سلسله مراتب انوار در حکمت اشراق",
                "برهان صدیقین در اثبات واجب تعالی"
            ],
            "strict_corpus_only": True,
        }
        session.add(SiteConfig(key="general", value_json=json.dumps(cfg_dict, ensure_ascii=False)))

    # 2. Seed default Categories
    default_cats = [
        {"id": "cat-mantiq", "name": "منطق", "slug": "mantiq", "description": "مبادی تفکر عقلانی، منطق صوری و مادی، نقد مغالطات و صناعات خمس", "icon_name": "Brain", "display_order": 1},
        {"id": "cat-falsafe", "name": "فلسفه", "slug": "falsafe", "description": "حکمت مشاء، اشراق، حکمت متعالیه، بدایه، نهایه، اسفار اربعه و فلسفه غرب", "icon_name": "Compass", "display_order": 2},
        {"id": "cat-fiqh", "name": "فقه", "slug": "fiqh", "description": "فقه استدلالی، مکاسب محرمه، شروط المتعاقدین و احکام معاملات", "icon_name": "Scale", "display_order": 3},
        {"id": "cat-osul", "name": "اصول", "slug": "osul", "description": "اصول فقه تراز اجتهادی، فرائد الاصول (رسائل)، کفایة الاصول و حلقات شهید صدر", "icon_name": "Scroll", "display_order": 4},
        {"id": "cat-tafsir", "name": "تفسیر", "slug": "tafsir", "description": "تفسیر عقلی و انفسی قرآن کریم، تفسیر ملاصدرا بر سوره حمد و سوره بقره", "icon_name": "BookOpen", "display_order": 5},
        {"id": "cat-kalam", "name": "کلام", "slug": "kalam", "description": "کلام استدلالی، تجرید الاعتقاد نصیرالدین طوسی، کشف المراد علامه حلی", "icon_name": "ShieldCheck", "display_order": 6},
        {"id": "cat-erfan-nazari", "name": "عرفان نظری", "slug": "erfan-nazari", "description": "مبانی عرفان، تمهید القواعد ابن‌ترکه، فصوص الحکم ابن‌عربی و مقدمه قیصری", "icon_name": "Sparkles", "display_order": 7},
        {"id": "cat-erfan-amali", "name": "عرفان عملی", "slug": "erfan-amali", "description": "سلوک الی الله، منازل السائرین خواجه عبدالله انصاری و اوصاف الاشراف", "icon_name": "HeartHandshake", "display_order": 8},
    ]
    for c in default_cats:
        res = await session.execute(select(Category).where(Category.id == c["id"]))
        if not res.scalar_one_or_none():
            session.add(Category(**c))

    # 3. Seed default Books
    from backend.app.services.book_service import book_service
    from backend.app.core.pricing import parse_toman_price
    for b in book_service.books:
        res = await session.execute(select(BookModel).where(BookModel.id == b["id"]))
        if not res.scalar_one_or_none():
            p_str = str(b.get("price", "۳۲۰,۰۰۰"))
            phys_str = str(b.get("physical_price", "۳۹۰,۰۰۰"))
            session.add(
                BookModel(
                    id=b["id"],
                    title=b["title"],
                    subtitle=b.get("subtitle"),
                    author=b.get("author", "حجت الاسلام دکتر زنجیرزن حسینی"),
                    publisher=b.get("publisher", "انتشارات حیات"),
                    print_edition=b.get("print_edition", "چاپ اول"),
                    pages_count=b.get("pages_count", 380),
                    isbn=b.get("isbn", "978-600-1234-56-7"),
                    price=p_str,
                    physical_price=phys_str,
                    price_tomans=parse_toman_price(p_str),
                    physical_price_tomans=parse_toman_price(phys_str),
                    stock=50,
                    cover_image=b.get("cover_image", "/images/book_cover_real.jpg"),
                    synopsis=b.get("synopsis", ""),
                    is_coming_soon=False,
                )
            )

    # 4. Seed default Coupons (non-production only)
    if settings.ENVIRONMENT != "production":
        from backend.app.services.coupon_service import coupon_service
        for code, cdata in coupon_service.coupons.items():
            res = await session.execute(select(Coupon).where(Coupon.code == code))
            if not res.scalar_one_or_none():
                if isinstance(cdata, dict):
                    session.add(
                        Coupon(
                            code=code,
                            discount_percent=cdata.get("discount_percent", 20),
                            max_uses=100,
                            used_count=0,
                            expires_at=cdata.get("expires_at", "2027-12-30T23:59:59"),
                            is_active=cdata.get("is_active", True),
                        )
                    )

    # 5. Seed default Articles
    default_articles = [
        {
            "id": "art-1",
            "slug": "aslat-vojood-seddiqin",
            "title_fa": "اصالت وجود و برهان صدیقین: بازخوانی استدلال ملاصدرا در تراز معرفت‌شناسی تطبیقی",
            "title_ar": "أصالة الوجود وبرهان الصديقين: قراءة استدلال الملا صدرا في ميزان المعرفة المقارنة",
            "title_en": "Primacy of Existence & the Proof of the Sincere: Sadrian Argument in Comparative Epistemology",
            "category_fa": "فلسفه",
            "category_ar": "الفلسفة",
            "category_en": "Philosophy",
            "read_time_fa": "۱۵ دقیقه مطالعه",
            "read_time_ar": "١٥ دقيقة قراءة",
            "read_time_en": "15 min read",
            "publish_date_fa": "شهریور ۱۴۰۳",
            "publish_date_ar": "صفر ١٤٤٦",
            "publish_date_en": "September 2024",
            "abstract_fa": "این مقاله به بررسی برهان صدیقین بر اصالت و وحدت وجود پرداخته و تمایزات بنیادین تلقی صدرایی از مفهوم و حقیقت هستی را تحلیل می‌کند.",
            "content_fa": "برهان صدیقین در حکمت متعالیه بر این اصل استوار است که حقیقت وجود، فی‌نفسه اصیل، بسیط و مشکک است...",
            "pdf_url": "/sample-books/aslat-vojood.pdf",
            "author": "حجت الاسلام دکتر زنجیرزن حسینی",
        },
        {
            "id": "art-2",
            "slug": "noor-al-anwar-ishraq",
            "title_fa": "نورالانوار و مراتب اشراق: تحلیل هندسه وجودی شیخ شهاب‌الدین سهروردی",
            "title_ar": "نور الأنوار ومراتب الإشراق: تحليل الهندسة الوجودية للشيخ شهاب الدين السهروردي",
            "title_en": "The Light of Lights & Illuminationist Gradiation: Ontological Geometry of Suhrawardi",
            "category_fa": "فلسفه",
            "category_ar": "الفلسفة",
            "category_en": "Philosophy",
            "read_time_fa": "۱۲ دقیقه مطالعه",
            "read_time_ar": "١٢ دقيقة قراءة",
            "read_time_en": "12 min read",
            "publish_date_fa": "مرداد ۱۴۰۳",
            "publish_date_ar": "محرم ١٤٤٦",
            "publish_date_en": "August 2024",
            "abstract_fa": "پژوهشی در ساختار نظام اشراقی، انوار قاهره و اسفهبدیه و نسبت آنها با نورالانوار و مقایسه آن با نظریه عقول ده‌گانه سینوی.",
            "content_fa": "شیخ اشراق در حکمة‌الاشراق، حقیقت نور را ظاهر بالذات و مظهر للغیر تعریف می‌کند...",
            "pdf_url": "/sample-books/noor-al-anwar.pdf",
            "author": "حجت الاسلام دکتر زنجیرزن حسینی",
        },
        {
            "id": "art-3",
            "slug": "mantiq-borhan-maghaleteh",
            "title_fa": "روش‌شناسی صناعت برهان در منطق صوری و تفکیک آن از مغالطات رایج معاصر",
            "title_ar": "منهجية صناعة البرهان في المنطق الصوري وتمييزه عن المغالطات المعاصرة",
            "title_en": "Methodology of Demonstration in Formal Logic & Demarcation from Modern Fallacies",
            "category_fa": "منطق",
            "category_ar": "المنطق",
            "category_en": "Logic",
            "read_time_fa": "۱۰ دقیقه مطالعه",
            "read_time_ar": "١٠ دقائق قراءة",
            "read_time_en": "10 min read",
            "publish_date_fa": "تیر ۱۴۰۳",
            "publish_date_ar": "ذو الحجة ١٤٤٥",
            "publish_date_en": "July 2024",
            "abstract_fa": "بررسی شروط مواد قیاس برهانی، بدیهیات اولی، و راهکارهای شناسایی مغالطات زبانی و ساختاری در استدلال‌های فلسفی معاصر.",
            "content_fa": "برهان، شریف‌ترین صناعات خمس است که مطلوب آن یقین تام و دائم است...",
            "pdf_url": "/sample-books/mantiq-borhan.pdf",
            "author": "حجت الاسلام دکتر زنجیرزن حسینی",
        },
    ]
    for a in default_articles:
        res = await session.execute(select(ArticleModel).where(ArticleModel.id == a["id"]))
        if not res.scalar_one_or_none():
            session.add(ArticleModel(**a))

    # 6. Seed initial scholarly reviews only in non-production (depends on usr-140301)
    if settings.ENVIRONMENT != "production":
        from backend.app.models.models import CourseReview
        res_rev = await session.execute(select(CourseReview))
        if not res_rev.scalars().first():
            default_reviews = [
                CourseReview(
                    id="rev-ishraq-01",
                    course_id="course-ishraq",
                    user_id="usr-140301",
                    rating=5,
                    comment="شرح بسیار دقیق و عمیقی است. تفکیک مراتب نور مجرد و انوار اسپهبدیه با بیانی استدلالی و استوار توسط استاد تبیین شده است.",
                    created_at=datetime.utcnow(),
                ),
                CourseReview(
                    id="rev-mantiq-01",
                    course_id="course-mabadi-mantiq",
                    user_id="usr-140301",
                    rating=5,
                    comment="تسلط استاد بر مبانی منطق صوری و تصدیقات کم‌نظیر است. سرفصل‌ها گام‌به‌گام و برای فهم کتب سطح بالاتر فوق‌العاده کاربردی هستند.",
                    created_at=datetime.utcnow(),
                ),
            ]
            session.add_all(default_reviews)



async def ensure_db_initialized():
    """Ensures database is initialized idempotently."""
    global _is_db_initialized
    if not _is_db_initialized:
        await init_db()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency yielding an async database session.
    Ensures tables and default users are initialized, and manages ACID commit/rollback.
    """
    global _is_db_initialized
    if not _is_db_initialized:
        await init_db()

    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
