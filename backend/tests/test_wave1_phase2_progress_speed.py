# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 regression tests: 1.5x / 2.0x playback speed and seek+resume work while anti-cheat stays strict."""
import asyncio
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select

from backend.app.core.security import hash_password
from backend.app.models.database import async_session
from backend.app.models.models import Course, Enrollment, Lesson, LessonProgress, User


def _seed_student_and_course(client, duration_sec: int = 600):
    cid = f"course-spd-{uuid.uuid4().hex[:6]}"
    uid = f"usr-spd-{uuid.uuid4().hex[:8]}"
    phone = f"0915{uuid.uuid4().int % 10_000_000:07d}"
    pw = "SpeedTest!123"

    async def _seed():
        async with async_session() as db:
            db.add(User(id=uid, mobile=phone, full_name="دانشجوی سرعت", role="student", is_active=True, hashed_password=hash_password(pw)))
            db.add(Course(id=cid, slug=cid, title_fa="دوره آزمون سرعت", price_tomans=0))
            await db.flush()
            db.add(Lesson(id=f"les-{cid}-1", course_id=cid, session_number=1, title_fa="جلسه ۱", audio_url="", duration_seconds=duration_sec))
            db.add(Enrollment(id=f"enr-{uuid.uuid4().hex[:8]}", user_id=uid, course_id=cid, status="active"))
            await db.commit()

    asyncio.run(_seed())
    tok = client.post("/api/v1/auth/login", json={"phone": phone, "password": pw}).json()["access_token"]
    return cid, uid, {"Authorization": f"Bearer {tok}"}


def _backdate(uid: str, cid: str, seconds_ago: int):
    async def _run():
        async with async_session() as db:
            row = (
                await db.execute(
                    select(LessonProgress).where(
                        LessonProgress.user_id == uid,
                        LessonProgress.course_id == cid,
                        LessonProgress.chapter_id == 1,
                    )
                )
            ).scalar_one()
            row.updated_at = datetime.utcnow() - timedelta(seconds=seconds_ago)
            await db.commit()

    asyncio.run(_run())


def test_playback_1_5x_and_2x_speeds_accepted_while_instant_jump_rejected(client):
    cid, uid, hdr = _seed_student_and_course(client, duration_sec=600)

    # Forged instant jump 0 -> 90% must still be rejected 400
    bad = client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 90, "last_position_sec": 540},
        headers=hdr,
    )
    assert bad.status_code == 400

    # Initial legitimate tick (5% / 30s)
    r0 = client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 5, "last_position_sec": 30},
        headers=hdr,
    )
    assert r0.status_code == 200, r0.text

    # 1.5x playback: 120s real elapsed -> 180s media (+30% -> 35%)
    _backdate(uid, cid, seconds_ago=120)
    r15 = client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 35, "last_position_sec": 210},
        headers=hdr,
    )
    assert r15.status_code == 200, r15.text
    assert r15.json()["progress_percent"] == 35

    # 2.0x playback: 120s real elapsed -> 240s media (+40% -> 75%)
    _backdate(uid, cid, seconds_ago=120)
    r20 = client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 75, "last_position_sec": 450},
        headers=hdr,
    )
    assert r20.status_code == 200, r20.text
    assert r20.json()["progress_percent"] == 75


def test_seek_forward_saves_resume_position_without_losing_elapsed_window(client):
    cid, uid, hdr = _seed_student_and_course(client, duration_sec=600)

    assert client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 5, "last_position_sec": 30},
        headers=hdr,
    ).status_code == 200

    # Student had 60s elapsed already, then seeks forward to 480s (bookmark saved, credited pct stays 5%)
    _backdate(uid, cid, seconds_ago=60)
    before = None

    async def _get_row():
        async with async_session() as db:
            return (
                await db.execute(
                    select(LessonProgress).where(
                        LessonProgress.user_id == uid,
                        LessonProgress.course_id == cid,
                        LessonProgress.chapter_id == 1,
                    )
                )
            ).scalar_one()

    before = asyncio.run(_get_row()).updated_at

    seek = client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 5, "last_position_sec": 480},
        headers=hdr,
    )
    assert seek.status_code == 200, seek.text
    assert seek.json()["last_pos_sec"] == 480
    assert seek.json()["progress_percent"] == 5

    # Seek-only bookmark must NOT reset updated_at elapsed window
    after = asyncio.run(_get_row()).updated_at
    assert after == before

    # Continuing playback at 2x from the seeked position accumulates credit normally (60s * 2 = 120s = +20%)
    resumed = client.post(
        f"/api/v1/courses/{cid}/progress",
        json={"chapter_id": 1, "progress_percent": 25, "last_position_sec": 540},
        headers=hdr,
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["progress_percent"] == 25
    assert resumed.json()["last_pos_sec"] == 540
