# -*- coding: utf-8 -*-
"""
Targeted regression tests for production media uploads, chapter video DRM streaming,
and database-backed coupon hydration fields.
"""
import asyncio
import os
import uuid
from sqlalchemy import delete, select

from backend.app.models.database import async_session
from backend.app.models.models import Coupon, Course, Lesson
from backend.app.services.coupon_service import coupon_service


def _cleanup_upload(up_dir: str, object_key: str) -> None:
    if not object_key:
        return
    up_path = os.path.join(up_dir, object_key.replace("/", os.sep))
    if os.path.exists(up_path):
        try:
            os.remove(up_path)
        except OSError:
            pass
    parent_dir = os.path.dirname(up_path)
    if parent_dir != up_dir and os.path.isdir(parent_dir) and not os.listdir(parent_dir):
        try:
            os.rmdir(parent_dir)
        except OSError:
            pass


def test_admin_upload_public_flag_routes_pdf_to_public_and_private(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    up_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "app", "static", "uploads")
    )
    created_keys = []
    try:
        # 1. Default PDF upload (public omitted) -> private/
        priv_res = client.post(
            "/api/v1/admin/upload",
            files={"file": ("handout_priv.pdf", b"%PDF-1.4\n%test\n", "application/pdf")},
            headers=headers,
        )
        assert priv_res.status_code == 200
        priv_data = priv_res.json()
        assert priv_data["is_private"] is True
        assert priv_data["object_key"].startswith("private/")
        created_keys.append(priv_data["object_key"])

        # 2. Explicit public=true PDF upload -> public/
        pub_res = client.post(
            "/api/v1/admin/upload",
            files={"file": ("article_pub.pdf", b"%PDF-1.4\n%pub\n", "application/pdf")},
            data={"public": "true"},
            headers=headers,
        )
        assert pub_res.status_code == 200
        pub_data = pub_res.json()
        assert pub_data["is_private"] is False
        assert pub_data["object_key"].startswith("public/")
        created_keys.append(pub_data["object_key"])
    finally:
        for key in created_keys:
            _cleanup_upload(up_dir, key)


def test_update_chapter_persists_video_stream_url_and_allows_drm_playback(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    up_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "app", "static", "uploads")
    )
    course_id = f"course-drm-vid-{uuid.uuid4().hex[:8]}"
    uploaded_key = ""

    async def _seed_course():
        async with async_session() as db:
            db.add(
                Course(
                    id=course_id,
                    slug=course_id,
                    title_fa="دوره آزمون پخش امن ویدیو",
                    desc_fa="آزمون ذخیره ویدیوی جلسه و پخش با توکن DRM",
                    author_name="حجت الاسلام دکتر زنجیرزن حسینی",
                    level="مقدماتی",
                    is_published=True,
                )
            )
            db.add(
                Lesson(
                    id=f"les-{course_id}-1",
                    course_id=course_id,
                    session_number=1,
                    title_fa="جلسه نخست",
                    audio_url="/audio/sample_lecture.wav",
                    duration_seconds=120,
                    is_free_sample=True,
                )
            )
            await db.commit()

    async def _read_lesson_url() -> str:
        async with async_session() as db:
            res = await db.execute(
                select(Lesson.audio_url).where(
                    Lesson.course_id == course_id,
                    Lesson.session_number == 1,
                )
            )
            return res.scalar_one()

    async def _cleanup_course():
        async with async_session() as db:
            await db.execute(delete(Lesson).where(Lesson.course_id == course_id))
            await db.execute(delete(Course).where(Course.id == course_id))
            await db.commit()

    try:
        asyncio.run(_seed_course())

        # Upload a private MP4 file
        up_res = client.post(
            "/api/v1/admin/upload",
            files={"file": ("lecture.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128, "video/mp4")},
            headers=headers,
        )
        assert up_res.status_code == 200
        up_data = up_res.json()
        assert up_data["is_private"] is True
        uploaded_key = up_data["object_key"]

        # Update chapter with video_stream_url
        upd_res = client.put(
            f"/api/v1/admin/courses/{course_id}/chapters/1",
            json={"video_stream_url": uploaded_key},
            headers=headers,
        )
        assert upd_res.status_code == 200

        # Confirm Lesson.audio_url persisted the video_stream_url in DB
        assert asyncio.run(_read_lesson_url()) == uploaded_key

        # Issue DRM token for this course chapter
        tok_res = client.post(
            "/api/v1/stream/token",
            json={"user_id": "adm-001", "course_id": course_id, "chapter_id": 1},
            headers=headers,
        )
        assert tok_res.status_code == 200
        drm_tok = tok_res.json()["token"]

        # Verify unauthenticated request is rejected (401)
        unauth_res = client.get(f"/api/v1/stream/video-quality?src={uploaded_key}&quality=original")
        assert unauth_res.status_code == 401

        # Verify signed DRM token streams the private video with HTTP 206 Range
        stream_res = client.get(
            f"/api/v1/stream/video-quality?src={uploaded_key}&quality=original&token={drm_tok}",
            headers={"Range": "bytes=0-15"},
        )
        assert stream_res.status_code == 206
        assert stream_res.headers.get("content-range", "").startswith("bytes 0-15/")
        assert len(stream_res.content) == 16
    finally:
        asyncio.run(_cleanup_course())
        _cleanup_upload(up_dir, uploaded_key)


def test_list_coupons_async_returns_max_uses_and_used_count():
    coupon_code = f"TST{uuid.uuid4().hex[:6].upper()}"

    async def _run():
        async with async_session() as db:
            db.add(
                Coupon(
                    code=coupon_code,
                    discount_percent=15,
                    max_uses=42,
                    used_count=7,
                    is_active=True,
                )
            )
            await db.commit()
        try:
            async with async_session() as db:
                items = await coupon_service.list_coupons_async(db)
            matched = [c for c in items if c.get("code") == coupon_code]
            assert len(matched) == 1
            assert matched[0]["max_uses"] == 42
            assert matched[0]["used_count"] == 7
        finally:
            async with async_session() as db:
                await db.execute(delete(Coupon).where(Coupon.code == coupon_code))
                await db.commit()

    asyncio.run(_run())
