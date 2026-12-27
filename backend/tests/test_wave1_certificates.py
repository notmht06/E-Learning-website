# -*- coding: utf-8 -*-
"""Wave 1 Item 5 (S-14) regression tests: strict 90% all lessons + quiz gate, admin included, random cert code."""
import asyncio
import hashlib
import re
import uuid
from datetime import datetime

from backend.app.core.security import hash_password
from backend.app.models.database import async_session
from backend.app.models.models import (
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    Quiz,
    QuizQuestion,
    QuizSubmission,
    User,
)


def _seed_course_with_lessons_and_quiz(course_id: str, lessons_count: int = 2, with_quiz: bool = True):
    async def _seed():
        async with async_session() as db:
            db.add(Course(id=course_id, slug=course_id, title_fa="دوره آزمون گواهی", price_tomans=0))
            await db.flush()
            for n in range(1, lessons_count + 1):
                db.add(
                    Lesson(
                        id=f"les-{course_id}-{n}",
                        course_id=course_id,
                        session_number=n,
                        title_fa=f"جلسه {n}",
                        audio_url="",
                        duration_seconds=300,
                    )
                )
            if with_quiz:
                qz_id = f"qz-{uuid.uuid4().hex[:10]}"
                db.add(
                    Quiz(
                        id=qz_id,
                        course_id=course_id,
                        chapter_id=1,
                        title="آزمونک گواهی",
                        pass_threshold=70,
                    )
                )
                await db.flush()
                db.add(
                    QuizQuestion(
                        id=f"qq-{uuid.uuid4().hex[:10]}",
                        quiz_id=qz_id,
                        question_key="q1",
                        order_index=0,
                        question_text="پرسش آزمون گواهی؟",
                        options_json=["الف", "ب"],
                        correct_index=1,
                        explanation="توضیح",
                    )
                )
            await db.commit()

    asyncio.run(_seed())


def _seed_student(client, course_id: str):
    phone = f"0919{uuid.uuid4().int % 10_000_000:07d}"
    pw = "CertStudent!123"
    uid = f"usr-ct-{uuid.uuid4().hex[:8]}"

    async def _seed():
        async with async_session() as db:
            db.add(
                User(
                    id=uid,
                    mobile=phone,
                    full_name="دانشجوی گواهی",
                    role="student",
                    is_active=True,
                    hashed_password=hash_password(pw),
                )
            )
            await db.flush()
            db.add(
                Enrollment(
                    id=f"enr-ct-{uuid.uuid4().hex[:8]}",
                    user_id=uid,
                    course_id=course_id,
                    status="active",
                )
            )
            await db.commit()

    asyncio.run(_seed())
    tok = client.post("/api/v1/auth/login", json={"phone": phone, "password": pw}).json()["access_token"]
    return uid, tok


def test_certificate_requires_all_lessons_90_percent_and_quizzes_even_for_admin(client, admin_token):
    course_empty = f"course-ct-empty-{uuid.uuid4().hex[:6]}"
    _seed_course_with_lessons_and_quiz(course_empty, lessons_count=0, with_quiz=False)
    _, tok_empty = _seed_student(client, course_empty)

    # Course with 0 lessons must NEVER issue a certificate (no error bypass)
    assert client.post(
        "/api/v1/certificates/issue",
        json={"course_id": course_empty, "score": "عالی (۱۰۰ از ۱۰۰)"},
        headers={"Authorization": f"Bearer {tok_empty}"},
    ).status_code == 400

    course_id = f"course-ct-{uuid.uuid4().hex[:6]}"
    _seed_course_with_lessons_and_quiz(course_id, lessons_count=2, with_quiz=True)
    uid, tok = _seed_student(client, course_id)
    stu_hdr = {"Authorization": f"Bearer {tok}"}
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Admin also blocked when incomplete (Decision 1)
    assert client.post(
        "/api/v1/certificates/issue",
        json={"course_id": course_id, "score": "عالی (۱۰۰ از ۱۰۰)"},
        headers=adm_hdr,
    ).status_code == 400

    # Only 1 of 2 lessons at 95% -> blocked 400
    async def _set_progress(sessions_pct):
        async with async_session() as db:
            for ch, pct in sessions_pct:
                db.add(
                    LessonProgress(
                        id=f"lp-ct-{uuid.uuid4().hex[:8]}",
                        user_id=uid,
                        course_id=course_id,
                        chapter_id=ch,
                        progress_percent=pct,
                        updated_at=datetime.utcnow(),
                    )
                )
            await db.commit()

    asyncio.run(_set_progress([(1, 95)]))
    assert client.post("/api/v1/certificates/issue", json={"course_id": course_id}, headers=stu_hdr).status_code == 400

    # Both lessons >=90%, but quiz NOT passed -> blocked 400
    asyncio.run(_set_progress([(2, 90)]))
    assert client.post("/api/v1/certificates/issue", json={"course_id": course_id}, headers=stu_hdr).status_code == 400

    # Pass quiz (score=100) via DB submission -> eligible, code is random 24 hex (not sha256(uid:course_id))
    async def _pass_quiz():
        async with async_session() as db:
            db.add(
                QuizSubmission(
                    id=f"qs-ct-{uuid.uuid4().hex[:8]}",
                    user_id=uid,
                    course_id=course_id,
                    chapter_id=1,
                    score_percent=100,
                    passed=True,
                    answers_json=[1],
                    created_at=datetime.utcnow(),
                )
            )
            await db.commit()

    asyncio.run(_pass_quiz())

    # Client sends fake score label; server must ignore it and compute from quiz
    issued = client.post(
        "/api/v1/certificates/issue",
        json={"course_id": course_id, "score": "تقلبی"},
        headers=stu_hdr,
    )
    assert issued.status_code == 200, issued.text
    cert = issued.json()
    code = cert["certificate_code"]
    assert re.match(r"^ZAN-CERT-\d{4}-[0-9A-F]{24}$", code), code
    predictable = hashlib.sha256(f"{uid}:{course_id}".encode()).hexdigest()[:10].upper()
    assert predictable not in code
    assert cert["score"] == "عالی (۱۰۰ از ۱۰۰)"

    # Re-issuing returns the exact same certificate (idempotent + UniqueConstraint)
    again = client.post("/api/v1/certificates/issue", json={"course_id": course_id}, headers=stu_hdr)
    assert again.status_code == 200
    assert again.json()["certificate_code"] == code
