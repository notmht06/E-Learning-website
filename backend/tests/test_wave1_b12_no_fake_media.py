# -*- coding: utf-8 -*-
"""Wave 1 Item 7 (B-12) regression tests: no silent WAV, fake HLS, fake AI fallbacks, or sample_lecture DB rows."""
import asyncio
import sqlite3
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from backend.app.core.exceptions import AppException
from backend.app.core.security import hash_password
from backend.app.models.database import async_session
from backend.app.models.models import Course, Enrollment, Lesson, User
from backend.app.services.ai_service import ai_service
from backend.app.services.auto_media_pipeline import summarize_transcript_via_llm
from backend.app.services.drm_service import drm_service


def _make_enrolled_course_without_media(client):
    cid = f"course-b12-{uuid.uuid4().hex[:6]}"
    uid = f"usr-b12-{uuid.uuid4().hex[:8]}"
    phone = f"0916{uuid.uuid4().int % 10_000_000:07d}"
    pw = "MediaTest!123"

    async def _seed():
        async with async_session() as db:
            db.add(User(id=uid, mobile=phone, full_name="دانشجوی رسانه", role="student", is_active=True, hashed_password=hash_password(pw)))
            db.add(Course(id=cid, slug=cid, title_fa="دوره بدون صوت", price_tomans=0))
            await db.flush()
            db.add(Lesson(id=f"les-{cid}-1", course_id=cid, session_number=1, title_fa="جلسه بدون فایل", audio_url="", duration_seconds=60))
            db.add(Enrollment(id=f"enr-{uuid.uuid4().hex[:8]}", user_id=uid, course_id=cid, status="active"))
            await db.commit()

    asyncio.run(_seed())
    token = drm_service.issue_token(user_id=uid, course_id=cid, chapter_id=1)["token"]
    return cid, token


def test_stream_audio_and_hls_return_404_instead_of_silent_wav_or_fake_manifest(client):
    cid, drm_token = _make_enrolled_course_without_media(client)

    audio_res = client.get(f"/api/v1/stream/audio/{cid}/1?token={drm_token}")
    assert audio_res.status_code == 404, f"Expected 404, got {audio_res.status_code}"
    assert b"RIFF____WAVE" not in audio_res.content

    hls_res = client.get(f"/api/v1/stream/hls/{cid}/1/master.m3u8?token={drm_token}")
    assert hls_res.status_code == 404, f"Expected 404, got {hls_res.status_code}"
    assert b"segment0.ts" not in hls_res.content


def test_no_cliche_summary_or_fake_ai_document_analysis():
    summary = asyncio.run(summarize_transcript_via_llm("دوره آزمایشی", "جلسه ۱", ""))
    assert summary is None

    with pytest.raises(AppException) as exc_info:
        ai_service.analyze_document("متن نمونه فلسفی", title="آزمایش")
    assert exc_info.value.status_code == 503


def test_alembic_0009_clears_sample_lecture_rows(tmp_path):
    db_file = tmp_path / "mig_0009.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "0008_coupon_reservations")

    con = sqlite3.connect(str(db_file))
    con.execute("INSERT INTO courses (id, slug, title_fa, price_tomans) VALUES ('c1', 'c1', 'تست', 0)")
    con.execute(
        "INSERT INTO lessons (id, course_id, session_number, title_fa, audio_url, duration_seconds, is_free_sample) "
        "VALUES ('l1', 'c1', 1, 'نمونه', '/audio/sample_lecture.wav', 60, 1)"
    )
    con.execute(
        "INSERT INTO lessons (id, course_id, session_number, title_fa, audio_url, duration_seconds, is_free_sample) "
        "VALUES ('l2', 'c1', 2, 'واقعی', '/static/uploads/real_lecture.mp3', 60, 0)"
    )
    con.commit()
    con.close()

    command.upgrade(cfg, "0009_clear_sample_media")

    con = sqlite3.connect(str(db_file))
    rows = dict(con.execute("SELECT id, audio_url FROM lessons").fetchall())
    con.close()

    assert rows["l1"] == ""
    assert rows["l2"] == "/static/uploads/real_lecture.mp3"
