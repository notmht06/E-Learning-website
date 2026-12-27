# -*- coding: utf-8 -*-
"""Shared test helpers for Wave 1 updated contracts (strictly test-only)."""
import asyncio
import os
import sqlite3
import struct
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from backend.app.models.database import async_session
from backend.app.models.models import Coupon, Lesson, LessonProgress, Quiz, QuizSubmission


def seed_coupon_db(
    code: str,
    discount_percent: int = 20,
    max_uses: int = 100,
    expires_at: str | None = "2030-12-30T23:59:59",
    is_active: bool = True,
) -> None:
    """Seeds or resets a coupon directly in DB (for tests expecting a coupon to exist)."""
    async def _run():
        async with async_session() as db:
            existing = (await db.execute(select(Coupon).where(Coupon.code == code.upper()))).scalar_one_or_none()
            if existing:
                existing.discount_percent = discount_percent
                existing.max_uses = max_uses
                existing.used_count = 0
                existing.reserved_count = 0
                existing.expires_at = expires_at
                existing.is_active = is_active
            else:
                db.add(
                    Coupon(
                        code=code.upper(),
                        discount_percent=discount_percent,
                        max_uses=max_uses,
                        used_count=0,
                        reserved_count=0,
                        expires_at=expires_at,
                        is_active=is_active,
                    )
                )
            await db.commit()

    asyncio.run(_run())


def make_test_wav_bytes(num_samples: int = 22050) -> bytes:
    """Creates valid minimal PCM WAV bytes for RFC 7233 range-streaming tests."""
    sample_rate = 22050
    data = b"\x00\x00" * num_samples
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(data),
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        sample_rate * 2,
        2,
        16,
        b"data",
        len(data),
    )
    return header + data


def attach_temp_wav_to_lesson(course_id: str, chapter_id: int, num_samples: int = 22050) -> tuple[Path, str, str]:
    """Writes a real WAV under static/uploads and sets lessons.audio_url; returns (path, url, prev_url)."""
    uploads_dir = Path(__file__).resolve().parents[1] / "app" / "static" / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    fname = f"test_wave1_{course_id}_{chapter_id}_{uuid.uuid4().hex[:6]}.wav"
    fpath = uploads_dir / fname
    fpath.write_bytes(make_test_wav_bytes(num_samples))
    media_url = f"/static/uploads/{fname}"

    from backend.app.services.course_service import course_service
    resolved_cid = course_service.COURSE_ID_ALIASES.get(course_id, course_id)
    prev_holder = {"url": "", "cid": resolved_cid}

    async def _update():
        async with async_session() as db:
            # Prefer exact course_id if present in courses table, else resolved alias
            from backend.app.models.models import Course
            target_cid = course_id
            exists_c = (await db.execute(select(Course.id).where(Course.id == course_id))).scalar_one_or_none()
            if not exists_c:
                exists_alias = (await db.execute(select(Course.id).where(Course.id == resolved_cid))).scalar_one_or_none()
                if exists_alias:
                    target_cid = resolved_cid
                else:
                    db.add(Course(id=course_id, slug=course_id, title_fa=f"دوره آزمایشی {course_id}", price_tomans=0))
                    await db.flush()
            prev_holder["cid"] = target_cid

            row = (
                await db.execute(
                    select(Lesson).where(Lesson.course_id == target_cid, Lesson.session_number == chapter_id)
                )
            ).scalar_one_or_none()
            if row:
                prev_holder["url"] = row.audio_url or ""
                row.audio_url = media_url
            else:
                db.add(
                    Lesson(
                        id=f"les-tmp-{target_cid}-{chapter_id}-{uuid.uuid4().hex[:6]}",
                        course_id=target_cid,
                        session_number=chapter_id,
                        title_fa=f"جلسه {chapter_id}",
                        audio_url=media_url,
                        duration_seconds=60,
                        is_free_sample=(chapter_id == 1),
                    )
                )
            await db.commit()

    asyncio.run(_update())
    return fpath, media_url, prev_holder["url"]


def restore_lesson_media(fpath: Path, course_id: str, chapter_id: int, prev_url: str) -> None:
    try:
        fpath.unlink(missing_ok=True)
    except OSError:
        pass

    from backend.app.services.course_service import course_service
    resolved_cid = course_service.COURSE_ID_ALIASES.get(course_id, course_id)

    async def _restore():
        async with async_session() as db:
            for cid in {course_id, resolved_cid}:
                row = (
                    await db.execute(
                        select(Lesson).where(Lesson.course_id == cid, Lesson.session_number == chapter_id)
                    )
                ).scalar_one_or_none()
                if row and row.id.startswith("les-tmp-"):
                    await db.delete(row)
                elif row:
                    row.audio_url = prev_url
            await db.commit()

    asyncio.run(_restore())


def delete_coupon_db(code: str) -> None:
    """Removes a test-seeded coupon from DB so tests never pollute shared state."""
    async def _del():
        async with async_session() as db:
            existing = (await db.execute(select(Coupon).where(Coupon.code == code.upper()))).scalar_one_or_none()
            if existing:
                await db.delete(existing)
                await db.commit()

    asyncio.run(_del())


def complete_course_lessons_and_quizzes_for_user(user_id: str, course_id: str) -> None:
    """Marks all DB lessons >= 95% complete and passes any active course quizzes (for cert tests)."""
    from backend.app.services.course_service import course_service
    candidate_ids = course_service.resolve_course_alias_ids(course_id)

    async def _run():
        now = datetime.utcnow()
        async with async_session() as db:
            lessons = (await db.execute(select(Lesson).where(Lesson.course_id.in_(candidate_ids)))).scalars().all()
            for l in lessons:
                existing = (
                    await db.execute(
                        select(LessonProgress).where(
                            LessonProgress.user_id == user_id,
                            LessonProgress.course_id == l.course_id,
                            LessonProgress.chapter_id == l.session_number,
                        )
                    )
                ).scalar_one_or_none()
                if existing:
                    existing.progress_percent = 100
                    existing.last_pos_sec = l.duration_seconds or 60
                    existing.updated_at = now
                else:
                    db.add(
                        LessonProgress(
                            id=f"lp-w1-{uuid.uuid4().hex[:10]}",
                            user_id=user_id,
                            course_id=l.course_id,
                            chapter_id=l.session_number,
                            progress_percent=100,
                            last_pos_sec=l.duration_seconds or 60,
                            updated_at=now,
                        )
                    )
            quizzes = (await db.execute(select(Quiz).where(Quiz.course_id.in_(candidate_ids)))).scalars().all()
            for qz in quizzes:
                db.add(
                    QuizSubmission(
                        id=f"qs-w1-{uuid.uuid4().hex[:10]}",
                        user_id=user_id,
                        course_id=qz.course_id,
                        chapter_id=qz.chapter_id,
                        score_percent=100,
                        passed=True,
                        answers_json=[0],
                        created_at=now,
                    )
                )
            await db.commit()

    asyncio.run(_run())


def backdate_progress_updated_at(user_id: str, course_id: str, chapter_id: int, seconds_ago: int = 3600) -> None:
    """Moves LessonProgress.updated_at into the past so elapsed-time progress tests stay realistic."""
    async def _run():
        async with async_session() as db:
            row = (
                await db.execute(
                    select(LessonProgress).where(
                        LessonProgress.user_id == user_id,
                        LessonProgress.course_id == course_id,
                        LessonProgress.chapter_id == chapter_id,
                    )
                )
            ).scalar_one_or_none()
            if row:
                row.updated_at = datetime.utcnow() - timedelta(seconds=seconds_ago)
                await db.commit()

    asyncio.run(_run())
