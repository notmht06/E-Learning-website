"""
Admin Cockpit and Platform Management Service.
Complies with Clean Architecture, RBAC, and BACKEND_SYSTEM_DESIGN.md.
"""
from typing import Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.services.course_service import course_service
from backend.app.services.book_service import book_service
from backend.app.services.order_service import order_service
from backend.app.core.exceptions import EntityNotFoundException, AppException
from backend.app.models.models import Course, Lesson, Order
from backend.app.schemas.admin import to_chapter_dict


class AdminService:
    async def get_analytics(self, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Calculates real-time platform metrics and revenue series strictly from database tables."""
        if db is None:
            raise AppException(
                message="اتصال پایگاه داده برای محاسبه آمار در دسترس نیست.",
                code="DB_REQUIRED",
                status_code=503,
            )

        from datetime import datetime, timedelta
        from sqlalchemy import func, distinct
        from backend.app.models.models import (
            User,
            Order,
            OrderItem,
            Enrollment,
            LessonProgress,
            Course,
            UserSession,
        )

        now = datetime.utcnow()
        start_today = datetime(now.year, now.month, now.day)
        start_30d = now - timedelta(days=30)
        start_60d = now - timedelta(days=60)

        total_students = await db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0
        total_revenue = int(
            await db.scalar(select(func.coalesce(func.sum(Order.total_amount), 0)).where(Order.status == "paid")) or 0
        )
        total_courses_sold = int(
            await db.scalar(select(func.count(Enrollment.id)).where(Enrollment.status == "active")) or 0
        )
        total_books_shipped = int(
            await db.scalar(
                select(func.count(distinct(Order.id)))
                .join(OrderItem, OrderItem.order_id == Order.id)
                .where(
                    OrderItem.item_type == "book",
                    Order.status.in_(["shipped", "delivered"]),
                )
            )
            or 0
        )
        total_orders_count = int(await db.scalar(select(func.count(Order.id))) or 0)
        total_courses_count = int(await db.scalar(select(func.count(Course.id))) or 0)
        active_sessions_count = int(
            await db.scalar(select(func.count(UserSession.id)).where(UserSession.is_active == True)) or 0
        )
        active_streams_today = int(
            await db.scalar(
                select(func.count(distinct(LessonProgress.user_id))).where(
                    LessonProgress.updated_at >= start_today
                )
            )
            or 0
        )

        # Monthly sales growth (last 30 days vs previous 30 days) — show "بدون داده" when previous month has no sales
        current_30d_rev = int(
            await db.scalar(
                select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                    Order.status == "paid",
                    Order.created_at >= start_30d,
                )
            )
            or 0
        )
        prev_30d_rev = int(
            await db.scalar(
                select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                    Order.status == "paid",
                    Order.created_at >= start_60d,
                    Order.created_at < start_30d,
                )
            )
            or 0
        )
        if prev_30d_rev <= 0:
            monthly_sales_growth = "بدون داده"
        else:
            growth_pct = ((current_30d_rev - prev_30d_rev) / prev_30d_rev) * 100.0
            sign = "+" if growth_pct > 0 else ""
            monthly_sales_growth = f"{sign}{growth_pct:.1f}%"

        # Real daily revenue buckets for the last 7 days
        paid_orders_res = await db.execute(
            select(Order.total_amount, Order.created_at).where(
                Order.status == "paid",
                Order.created_at >= (start_today - timedelta(days=27)),
            )
        )
        paid_rows = paid_orders_res.all()

        fa_weekdays = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
        revenue_7days = []
        for offset in range(6, -1, -1):
            day_start = start_today - timedelta(days=offset)
            day_end = day_start + timedelta(days=1)
            day_sum = sum(
                int(amt or 0)
                for amt, ts in paid_rows
                if ts is not None and day_start <= ts < day_end
            )
            revenue_7days.append(
                {
                    "id": f"d-{day_start.strftime('%Y%m%d')}",
                    "label": fa_weekdays[day_start.weekday()],
                    "value": float(day_sum),
                }
            )

        revenue_30days = []
        for w_idx in range(4):
            w_start = start_today - timedelta(days=(27 - w_idx * 7))
            w_end = w_start + timedelta(days=7)
            w_sum = sum(
                int(amt or 0)
                for amt, ts in paid_rows
                if ts is not None and w_start <= ts < w_end
            )
            revenue_30days.append(
                {
                    "id": f"w-{w_idx + 1}",
                    "label": f"هفته {w_idx + 1}",
                    "value": float(w_sum),
                }
            )

        rev_formatted = f"{total_revenue:,}" if total_revenue > 0 else "۰"

        return {
            "total_students": int(total_students),
            "total_revenue_tomans": rev_formatted,
            "total_revenue_value": total_revenue,
            "total_courses_sold": total_courses_sold,
            "total_books_shipped": total_books_shipped,
            "total_orders_count": total_orders_count,
            "total_courses_count": total_courses_count,
            "active_sessions_count": active_sessions_count,
            "active_streams_today": active_streams_today,
            "monthly_sales_growth": monthly_sales_growth,
            "revenue_7days": revenue_7days,
            "revenue_30days": revenue_30days,
        }

    async def create_course(self, data: Dict[str, Any], db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Publishes a new academic lecture series into PostgreSQL/SQLite (SSOT) and invalidates cache."""
        import uuid
        from backend.app.core.exceptions import AppException
        from backend.app.core.pricing import PriceParseError, format_original_price_fa, format_toman_price_fa, parse_toman_price
        from backend.app.services.course_service import _db_course_to_dict

        raw_price = data.get("price") if data.get("price") is not None else "رایگان"
        raw_orig = data.get("original_price") if data.get("original_price") is not None else "۰"
        try:
            price_tomans = parse_toman_price(raw_price)
            orig_tomans = parse_toman_price(raw_orig)
        except PriceParseError as exc:
            raise AppException(message=f"قیمت دوره نامعتبر است: {exc}", code="INVALID_PRICE", status_code=422)

        course_id = data.get("id") or f"course-{uuid.uuid4().hex[:8]}"
        raw_slug = str(data.get("slug") or data.get("title", "new-course")).strip().lower().replace(" ", "-")
        raw_hours = str(data.get("hours", "۲۰ ساعت"))
        hours_digits = "".join(ch for ch in raw_hours.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")) if ch.isdigit())
        total_hours = int(data.get("total_duration_hours") if data.get("total_duration_hours") is not None else (hours_digits or 20))
        tags_val = data.get("tags") if isinstance(data.get("tags"), list) else ["حکمت", "فلسفه اسلامی"]
        badge_val = data.get("badge") or "دوره جدید"
        media_type_val = data.get("media_type") or "hybrid"
        content_kind_val = data.get("content_kind") or "lecture_session"

        new_course = {
            "id": course_id,
            "title": data.get("title", "درس جدید"),
            "slug": raw_slug,
            "instructor": data.get("instructor") or "حجت الاسلام دکتر زنجیرزن حسینی",
            "level": data.get("level", "متوسط"),
            "hours": raw_hours,
            "sessions_count": 0,
            "rating": 5.0,
            "students_count": int(data.get("enrolled_count") or 0),
            "original_price": format_original_price_fa(orig_tomans),
            "price": format_toman_price_fa(price_tomans),
            "original_price_tomans": orig_tomans,
            "price_tomans": price_tomans,
            "discount_percent": int(data.get("discount_percent") or 0),
            "badge": badge_val,
            "thumbnail": data.get("thumbnail") or "/images/ostad_zanjirzan.jpg",
            "media_type": media_type_val,
            "course_type": data.get("course_type", "offline"),
            "content_kind": content_kind_val,
            "description": data.get("description", ""),
            "tags": tags_val,
            "syllabus": [],
            "capacity": int(data.get("capacity") or 50),
            "enrolled_count": int(data.get("enrolled_count") or 0),
            "skyroom_url": data.get("skyroom_url"),
            "schedule": data.get("schedule"),
        }

        if db is not None:
            stmt = select(Course).where(Course.id == course_id)
            res = await db.execute(stmt)
            existing = res.scalar_one_or_none()
            if not existing:
                db_slug = f"{course_id}-{raw_slug[:30]}" if raw_slug else course_id
                db_course = Course(
                    id=course_id,
                    title_fa=new_course["title"],
                    slug=db_slug,
                    course_type=new_course["course_type"],
                    desc_fa=new_course["description"],
                    author_name=new_course["instructor"],
                    level=new_course["level"],
                    price_tomans=price_tomans,
                    original_price_tomans=orig_tomans,
                    discount_percent=new_course["discount_percent"],
                    badge=badge_val,
                    media_type=media_type_val,
                    content_kind=content_kind_val,
                    tags_json=tags_val,
                    cover_image=new_course["thumbnail"],
                    total_duration_hours=total_hours,
                    capacity=new_course["capacity"],
                    enrolled_count=new_course["enrolled_count"],
                    skyroom_url=data.get("skyroom_url"),
                    schedule=data.get("schedule"),
                    is_published=True,
                )
                db.add(db_course)
                await db.flush()
                new_course = _db_course_to_dict(db_course)
            else:
                new_course = _db_course_to_dict(existing)
        else:
            course_service.courses.append(new_course)

        await course_service.invalidate_courses_cache(course_id)
        return new_course

    async def update_course(self, course_id: str, data: Dict[str, Any], db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Updates course metadata and catalog pricing strictly in database (SSOT) and invalidates cache."""
        from backend.app.core.exceptions import AppException
        from backend.app.core.pricing import PriceParseError, format_original_price_fa, format_toman_price_fa, parse_toman_price
        from backend.app.services.course_service import _db_course_to_dict

        parsed_price_tomans: Optional[int] = None
        parsed_orig_tomans: Optional[int] = None
        if "price" in data and data["price"] is not None:
            try:
                parsed_price_tomans = parse_toman_price(data["price"])
            except PriceParseError as exc:
                raise AppException(message=f"قیمت دوره نامعتبر است: {exc}", code="INVALID_PRICE", status_code=422)
        if "original_price" in data and data["original_price"] is not None:
            try:
                parsed_orig_tomans = parse_toman_price(data["original_price"])
            except PriceParseError as exc:
                raise AppException(message=f"قیمت اولیه دوره نامعتبر است: {exc}", code="INVALID_PRICE", status_code=422)

        found = False
        target = None
        if db is not None:
            stmt = select(Course).options(selectinload(Course.lessons)).where(Course.id == course_id)
            res = await db.execute(stmt)
            db_course = res.scalar_one_or_none()
            if not db_course:
                alias_target = course_service.COURSE_ID_ALIASES.get(course_id)
                if alias_target:
                    stmt = select(Course).options(selectinload(Course.lessons)).where(Course.id == alias_target)
                    res = await db.execute(stmt)
                    db_course = res.scalar_one_or_none()
            if db_course:
                found = True
                if "title" in data and data["title"] is not None:
                    db_course.title_fa = data["title"]
                if "instructor" in data and data["instructor"] is not None:
                    db_course.author_name = data["instructor"]
                if "description" in data and data["description"] is not None:
                    db_course.desc_fa = data["description"]
                if "level" in data and data["level"] is not None:
                    db_course.level = data["level"]
                if "course_type" in data and data["course_type"] is not None:
                    db_course.course_type = data["course_type"]
                if "content_kind" in data and data["content_kind"] is not None:
                    db_course.content_kind = data["content_kind"]
                if "media_type" in data and data["media_type"] is not None:
                    db_course.media_type = data["media_type"]
                if "badge" in data and data["badge"] is not None:
                    db_course.badge = data["badge"]
                if "tags" in data and isinstance(data["tags"], list):
                    db_course.tags_json = data["tags"]
                if parsed_price_tomans is not None:
                    db_course.price_tomans = parsed_price_tomans
                if parsed_orig_tomans is not None:
                    db_course.original_price_tomans = parsed_orig_tomans
                if "discount_percent" in data and data["discount_percent"] is not None:
                    db_course.discount_percent = int(data["discount_percent"])
                if "capacity" in data and data["capacity"] is not None:
                    db_course.capacity = data["capacity"]
                if "skyroom_url" in data and data["skyroom_url"] is not None:
                    db_course.skyroom_url = data["skyroom_url"]
                if "schedule" in data and data["schedule"] is not None:
                    db_course.schedule = data["schedule"]
                if ("cover_image" in data and data["cover_image"]) or ("thumbnail" in data and data["thumbnail"]):
                    db_course.cover_image = data.get("cover_image") or data.get("thumbnail")
                if "enrolled_count" in data and data["enrolled_count"] is not None:
                    db_course.enrolled_count = int(data["enrolled_count"])
                await db.flush()
                target = _db_course_to_dict(db_course)
        else:
            for c in course_service.courses:
                if c.get("id") == course_id:
                    for k, v in data.items():
                        if v is not None:
                            c[k] = v
                    if parsed_price_tomans is not None:
                        c["price_tomans"] = parsed_price_tomans
                        c["price"] = format_toman_price_fa(parsed_price_tomans)
                    if parsed_orig_tomans is not None:
                        c["original_price_tomans"] = parsed_orig_tomans
                        c["original_price"] = format_original_price_fa(parsed_orig_tomans)
                    found = True
                    target = c
                    break

        if not found:
            raise EntityNotFoundException(message=f"Course '{course_id}' not found.")
        await course_service.invalidate_courses_cache(course_id)
        return target or {"id": course_id, **data}

    async def add_chapter(self, course_id: str, data: Dict[str, Any], db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Adds a new lecture session chapter to a course in memory and SQLite."""
        new_ch = None
        for c in course_service.courses:
            if c.get("id") == course_id:
                syllabus = c.setdefault("syllabus", [])
                target_id = len(syllabus) + 1
                new_ch = to_chapter_dict(data, chapter_id=target_id)
                syllabus.append(new_ch)
                c["sessions_count"] = len(syllabus)
                break

        if db is not None:
            stmt = select(Course).where(Course.id == course_id)
            res = await db.execute(stmt)
            db_course = res.scalar_one_or_none()
            if db_course:
                from sqlalchemy import func
                max_session = await db.scalar(select(func.max(Lesson.session_number)).where(Lesson.course_id == course_id)) or 0
                mem_ch_num = new_ch["id"] if new_ch else 1
                ch_num = max(max_session + 1, mem_ch_num)
                if new_ch:
                    new_ch["id"] = ch_num
                else:
                    new_ch = to_chapter_dict(data, chapter_id=ch_num)

                lesson_id = f"les-{course_id}-{ch_num}"
                existing_lesson = await db.scalar(select(Lesson.id).where(Lesson.id == lesson_id))
                if existing_lesson:
                    import uuid
                    lesson_id = f"les-{course_id}-{ch_num}-{uuid.uuid4().hex[:6]}"

                lesson = Lesson(
                    id=lesson_id,
                    course_id=course_id,
                    session_number=ch_num,
                    title_fa=new_ch["title"],
                    audio_url=new_ch.get("video_stream_url") or new_ch["audio_stream_url"],
                    duration_seconds=new_ch["duration_sec"],
                    audio_size_mb="0",
                    is_free_sample=new_ch["is_free"],
                )
                db.add(lesson)
                await db.flush()

        if not new_ch:
            raise EntityNotFoundException(message=f"Course '{course_id}' not found.")
        await course_service.invalidate_courses_cache(course_id)
        return new_ch

    async def update_chapter(self, course_id: str, chapter_id: int, data: Dict[str, Any], db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Modifies a chapter within a course in memory and SQLite."""
        # Normalize audio_stream_url <-> audio_url
        audio_val = data.get("audio_stream_url") or data.get("audio_url")
        if audio_val is not None:
            clean_audio = str(audio_val).strip() or "/audio/sample_lecture.wav"
            data["audio_stream_url"] = clean_audio
            data["audio_url"] = clean_audio

        # Normalize duration & duration_sec
        if "duration" in data or "duration_sec" in data:
            temp_ch = to_chapter_dict(data, chapter_id=chapter_id)
            data["duration"] = temp_ch["duration"]
            data["duration_sec"] = temp_ch["duration_sec"]

        # Normalize preview flags
        if "is_preview" in data or "is_free" in data:
            free_val = bool(data.get("is_preview") if "is_preview" in data else data.get("is_free"))
            data["is_preview"] = free_val
            data["is_free"] = free_val

        updated_ch = None
        for c in course_service.courses:
            if c.get("id") == course_id:
                for ch in c.get("syllabus", []):
                    if ch.get("id") == chapter_id:
                        for k, v in data.items():
                            if v is not None:
                                ch[k] = v
                        updated_ch = ch
                        break
                break

        if db is not None:
            stmt = select(Lesson).where(Lesson.course_id == course_id, Lesson.session_number == chapter_id)
            res = await db.execute(stmt)
            lesson = res.scalar_one_or_none()
            if lesson:
                if "title" in data and data["title"] is not None:
                    lesson.title_fa = str(data["title"]).strip()
                if "video_stream_url" in data and data["video_stream_url"]:
                    lesson.audio_url = str(data["video_stream_url"]).strip()
                elif "audio_url" in data and data["audio_url"] is not None:
                    lesson.audio_url = data["audio_url"]
                elif "audio_stream_url" in data and data["audio_stream_url"] is not None:
                    lesson.audio_url = data["audio_stream_url"]
                if "duration_sec" in data and data["duration_sec"] is not None:
                    lesson.duration_seconds = data["duration_sec"]
                if "is_free" in data and data["is_free"] is not None:
                    lesson.is_free_sample = data["is_free"]
                elif "is_preview" in data and data["is_preview"] is not None:
                    lesson.is_free_sample = data["is_preview"]
                await db.flush()
                if not updated_ch:
                    updated_ch = {
                        "id": chapter_id,
                        "title": lesson.title_fa,
                        "audio_url": lesson.audio_url,
                        "audio_stream_url": lesson.audio_url,
                        "duration_sec": lesson.duration_seconds,
                    }

        if not updated_ch:
            raise EntityNotFoundException(message=f"Chapter '{chapter_id}' in course '{course_id}' not found.")
        await course_service.invalidate_courses_cache(course_id)
        return updated_ch

    def update_book(self, book_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Updates book metadata and inventory status."""
        for b in book_service.books:
            if b.get("id") == book_id:
                for k, v in data.items():
                    if v is not None:
                        b[k] = v
                return b
        raise EntityNotFoundException(message=f"Book '{book_id}' not found.")

    async def update_order_status_db(
        self,
        order_id: str,
        status: str,
        postal_barcode: Optional[str] = None,
        db: Optional[AsyncSession] = None,
    ) -> Dict[str, Any]:
        """Updates delivery and fulfillment status for student order in memory and SQLite."""
        if not order_id:
            raise AppException("شناسه سفارش الزامی است.", status_code=400)
        if not status:
            raise AppException("وضعیت جدید سفارش الزامی است.", status_code=400)

        found_order = None
        for ord_data in order_service.orders.values():
            if ord_data.get("order_id") == order_id:
                ord_data["status"] = status
                if postal_barcode:
                    ord_data["postal_barcode_24digit"] = postal_barcode
                found_order = ord_data
                break

        if db is not None:
            stmt = select(Order).where(Order.id == order_id)
            res = await db.execute(stmt)
            db_order = res.scalar_one_or_none()
            if db_order:
                db_order.status = status
                if postal_barcode:
                    db_order.postal_barcode_24digit = postal_barcode
                await db.flush()
                if not found_order:
                    found_order = {
                        "order_id": db_order.id,
                        "status": db_order.status,
                        "postal_barcode_24digit": db_order.postal_barcode_24digit,
                        "total_amount": db_order.total_amount,
                    }
                    order_service.orders[order_id] = found_order

        if not found_order:
            raise EntityNotFoundException(message=f"Order '{order_id}' not found.")
        return found_order

    def update_order_status(self, order_id: str, status: str, postal_barcode: Optional[str] = None) -> Dict[str, Any]:
        """Updates delivery and fulfillment status for student order."""
        if not order_id:
            raise AppException("شناسه سفارش الزامی است.", status_code=400)
        if not status:
            raise AppException("وضعیت جدید سفارش الزامی است.", status_code=400)

        for ord_data in order_service.orders.values():
            if ord_data.get("order_id") == order_id:
                ord_data["status"] = status
                if postal_barcode:
                    ord_data["postal_barcode_24digit"] = postal_barcode
                return ord_data
        raise EntityNotFoundException(message=f"Order '{order_id}' not found.")

    async def delete_course(self, course_id: str, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Deletes a course from catalog and SQLite database."""
        deleted = None
        for i, c in enumerate(course_service.courses):
            if c.get("id") == course_id:
                deleted = course_service.courses.pop(i)
                break

        if db is not None:
            stmt = select(Course).where(Course.id == course_id)
            res = await db.execute(stmt)
            db_course = res.scalar_one_or_none()
            if db_course:
                await db.delete(db_course)
                await db.flush()
                if not deleted:
                    deleted = {"id": course_id, "title": db_course.title_fa}

        if not deleted:
            raise EntityNotFoundException(message=f"Course '{course_id}' not found.")
        await course_service.invalidate_courses_cache(course_id)
        return deleted


admin_service = AdminService()

