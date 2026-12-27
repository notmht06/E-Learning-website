# -*- coding: utf-8 -*-
"""Wave 1 heartbeat & progress hardening tests."""
import asyncio
import uuid
from datetime import datetime, timedelta
from sqlalchemy import select
from backend.app.models.database import async_session
from backend.app.models.models import Enrollment, LessonProgress, User
from backend.app.core.security import hash_password


def _make_user(client, enrolled_course: str | None = None):
    phone = f"0916{uuid.uuid4().int % 10_000_000:07d}"
    pw = "StrongStudent!123"
    uid = f"usr-hp-{uuid.uuid4().hex[:8]}"

    async def _seed():
        async with async_session() as db:
            db.add(
                User(
                    id=uid,
                    mobile=phone,
                    full_name="دانشجوی آزمون پیشرفت",
                    role="student",
                    is_active=True,
                    hashed_password=hash_password(pw),
                )
            )
            if enrolled_course:
                db.add(
                    Enrollment(
                        id=f"enr-hp-{uuid.uuid4().hex[:8]}",
                        user_id=uid,
                        course_id=enrolled_course,
                        status="active",
                    )
                )
            await db.commit()

    asyncio.run(_seed())
    res = client.post("/api/v1/auth/login", json={"phone": phone, "password": pw})
    assert res.status_code == 200
    return uid, res.json()["access_token"]


def test_heartbeat_requires_auth_enrollment_and_matching_user(client):
    course_id = "course-mantiq-mabadi"
    uid_enrolled, tok_enrolled = _make_user(client, enrolled_course=course_id)
    uid_other, tok_other = _make_user(client, enrolled_course=None)

    tok_res = client.post(
        "/api/v1/stream/token",
        json={"user_id": uid_enrolled, "course_id": course_id, "chapter_id": 1},
        headers={"Authorization": f"Bearer {tok_enrolled}"},
    )
    assert tok_res.status_code == 200, tok_res.text
    drm_tok = tok_res.json()["token"]

    payload = {
        "token": drm_tok,
        "user_id": uid_enrolled,
        "course_id": course_id,
        "chapter_id": 1,
        "playback_position_sec": 30,
    }
    # Anonymous rejected 401
    assert client.post("/api/v1/stream/heartbeat", json=payload).status_code == 401
    # Unenrolled / wrong user rejected 403
    assert client.post("/api/v1/stream/heartbeat", json=payload, headers={"Authorization": f"Bearer {tok_other}"}).status_code == 403
    assert client.post(
        "/api/v1/stream/heartbeat",
        json={**payload, "user_id": uid_other},
        headers={"Authorization": f"Bearer {tok_enrolled}"},
    ).status_code == 403
    # Owner + enrolled succeeds
    ok = client.post("/api/v1/stream/heartbeat", json=payload, headers={"Authorization": f"Bearer {tok_enrolled}"})
    assert ok.status_code == 200
    assert ok.json()["valid"] is True


def test_progress_requires_enrollment_and_rejects_unrealistic_jump(client):
    course_id = "course-mantiq-mabadi"
    uid_enrolled, tok_enrolled = _make_user(client, enrolled_course=course_id)
    _, tok_other = _make_user(client, enrolled_course=None)

    # Unenrolled student rejected 403
    r_unenrolled = client.post(
        f"/api/v1/courses/{course_id}/progress",
        json={"chapter_id": 1, "progress_percent": 5, "last_position_sec": 10},
        headers={"Authorization": f"Bearer {tok_other}"},
    )
    assert r_unenrolled.status_code == 403

    # Instant 0% -> 100% jump rejected 400
    r_jump = client.post(
        f"/api/v1/courses/{course_id}/progress",
        json={"chapter_id": 1, "progress_percent": 100, "last_position_sec": 1200},
        headers={"Authorization": f"Bearer {tok_enrolled}"},
    )
    assert r_jump.status_code == 400, r_jump.text

    # Small initial progress succeeds
    r_ok1 = client.post(
        f"/api/v1/courses/{course_id}/progress",
        json={"chapter_id": 1, "progress_percent": 5, "last_position_sec": 15},
        headers={"Authorization": f"Bearer {tok_enrolled}"},
    )
    assert r_ok1.status_code == 200, r_ok1.text

    # Immediate jump 5% -> 95% rejected 400
    r_jump2 = client.post(
        f"/api/v1/courses/{course_id}/progress",
        json={"chapter_id": 1, "progress_percent": 95, "last_position_sec": 1100},
        headers={"Authorization": f"Bearer {tok_enrolled}"},
    )
    assert r_jump2.status_code == 400, r_jump2.text

    # Backdate updated_at by 20 minutes -> forward jump to 95% now allowed
    async def _backdate():
        async with async_session() as db:
            res = await db.execute(
                select(LessonProgress).where(
                    LessonProgress.user_id == uid_enrolled,
                    LessonProgress.course_id == course_id,
                    LessonProgress.chapter_id == 1,
                )
            )
            lp = res.scalar_one()
            lp.updated_at = datetime.utcnow() - timedelta(minutes=20)
            await db.commit()

    asyncio.run(_backdate())
    r_ok2 = client.post(
        f"/api/v1/courses/{course_id}/progress",
        json={"chapter_id": 1, "progress_percent": 95, "last_position_sec": 1100},
        headers={"Authorization": f"Bearer {tok_enrolled}"},
    )
    assert r_ok2.status_code == 200, r_ok2.text
