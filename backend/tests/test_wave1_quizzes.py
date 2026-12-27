# -*- coding: utf-8 -*-
"""Wave 1 Item 4 regression tests: DB quizzes, SiteConfig migration, enrollment guard, no answer leak, daily attempt cap."""
import asyncio
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config

from backend.app.core.config import settings
from backend.app.core.security import hash_password
from backend.app.models.database import async_session
from backend.app.models.models import Course, Enrollment, User


def _make_student(client, course_id: str | None = None):
    phone = f"0918{uuid.uuid4().int % 10_000_000:07d}"
    pw = "QuizStudent!123"
    uid = f"usr-qz-{uuid.uuid4().hex[:8]}"

    async def _seed():
        async with async_session() as db:
            db.add(
                User(
                    id=uid,
                    mobile=phone,
                    full_name="دانشجوی آزمونک",
                    role="student",
                    is_active=True,
                    hashed_password=hash_password(pw),
                )
            )
            if course_id:
                db.add(Course(id=course_id, slug=course_id, title_fa="دوره آزمون آزمونک", price_tomans=0))
                await db.flush()
                db.add(
                    Enrollment(
                        id=f"enr-qz-{uuid.uuid4().hex[:8]}",
                        user_id=uid,
                        course_id=course_id,
                        status="active",
                    )
                )
            await db.commit()

    asyncio.run(_seed())
    tok = client.post("/api/v1/auth/login", json={"phone": phone, "password": pw}).json()["access_token"]
    return uid, tok


def test_db_quiz_crud_no_answer_leak_and_daily_cap(client, admin_token, monkeypatch):
    monkeypatch.setattr(settings, "QUIZ_DAILY_ATTEMPT_LIMIT", 2)
    course_id = f"course-qz-{uuid.uuid4().hex[:6]}"
    _, tok_enrolled = _make_student(client, course_id=course_id)
    _, tok_other = _make_student(client, course_id=None)

    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    stu_hdr = {"Authorization": f"Bearer {tok_enrolled}"}
    oth_hdr = {"Authorization": f"Bearer {tok_other}"}

    # Unenrolled rejected 403
    assert client.get(f"/api/v1/quizzes/{course_id}/1", headers=oth_hdr).status_code == 403

    # No fake default quiz bank when admin hasn't added questions
    empty = client.get(f"/api/v1/quizzes/{course_id}/1", headers=stu_hdr)
    assert empty.status_code == 200
    assert empty.json()["has_quiz"] is False
    assert empty.json()["questions"] == []
    assert client.post(f"/api/v1/quizzes/{course_id}/1/submit", json={"answers": [0]}, headers=stu_hdr).status_code == 404

    # Admin creates quiz in DB
    put_res = client.put(
        f"/api/v1/quizzes/{course_id}/1/admin",
        json={
            "title": "آزمونک منطق صوری",
            "pass_threshold": 70,
            "questions": [
                {
                    "id": "q1",
                    "question": "کدام تعریف درست است؟",
                    "options": ["گزینه الف", "گزینه ب"],
                    "correct_index": 1,
                    "explanation": "توضیح سری علمی",
                }
            ],
        },
        headers=adm_hdr,
    )
    assert put_res.status_code == 200, put_res.text

    # Student GET hides correct_index & explanation
    q_res = client.get(f"/api/v1/quizzes/{course_id}/1", headers=stu_hdr)
    assert q_res.status_code == 200
    q_body = q_res.json()
    assert q_body["has_quiz"] is True
    assert len(q_body["questions"]) == 1
    assert "correct_index" not in q_body["questions"][0]
    assert "explanation" not in q_body["questions"][0]

    # Failed submit MUST NOT leak correct_index or explanation
    fail_res = client.post(f"/api/v1/quizzes/{course_id}/1/submit", json={"answers": [0]}, headers=stu_hdr)
    assert fail_res.status_code == 200, fail_res.text
    f_body = fail_res.json()
    assert f_body["passed"] is False
    assert "correct_index" not in f_body["results"][0]
    assert "explanation" not in f_body["results"][0]
    assert f_body["certificate_issued"] is False

    # Second attempt passes and reveals explanation
    pass_res = client.post(f"/api/v1/quizzes/{course_id}/1/submit", json={"answers": [1]}, headers=stu_hdr)
    assert pass_res.status_code == 200, pass_res.text
    p_body = pass_res.json()
    assert p_body["passed"] is True
    assert p_body["results"][0]["correct_index"] == 1
    assert p_body["results"][0]["explanation"] == "توضیح سری علمی"

    # Third attempt on same day blocked by daily cap (429)
    capped = client.post(f"/api/v1/quizzes/{course_id}/1/submit", json={"answers": [1]}, headers=stu_hdr)
    assert capped.status_code == 429

    # Admin delete permanently removes quiz (no fallback bank)
    del_res = client.delete(f"/api/v1/quizzes/{course_id}/1/admin", headers=adm_hdr)
    assert del_res.status_code == 200
    after = client.get(f"/api/v1/quizzes/{course_id}/1", headers=stu_hdr)
    assert after.json()["has_quiz"] is False
    assert after.json()["questions"] == []


def test_migration_0006_migrates_site_config_quizzes(tmp_path: Path):
    db_file = tmp_path / "mig_0006.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "0005_payment_state_machine")

    # Seed legacy SiteConfig quiz row
    con = sqlite3.connect(str(db_file))
    payload = json.dumps(
        {
            "title": "آزمونک مهاجرت‌یافته",
            "pass_threshold": 80,
            "questions": [
                {
                    "id": "mq1",
                    "question": "پرسش مهاجرت‌یافته؟",
                    "options": ["الف", "ب", "ج"],
                    "correct_index": 2,
                    "explanation": "توضیح",
                }
            ],
        },
        ensure_ascii=False,
    )
    con.execute(
        "INSERT INTO site_configs (key, value_json, updated_at) VALUES (?, ?, ?)",
        ("quiz:course-legacy-1:2", payload, datetime.utcnow().isoformat()),
    )
    con.commit()
    con.close()

    command.upgrade(cfg, "0006_quiz_tables")

    con = sqlite3.connect(str(db_file))
    q_rows = con.execute("SELECT course_id, chapter_id, title, pass_threshold FROM quizzes").fetchall()
    qq_rows = con.execute("SELECT question_key, question_text, correct_index FROM quiz_questions").fetchall()
    con.close()
    assert q_rows == [("course-legacy-1", 2, "آزمونک مهاجرت‌یافته", 80)]
    assert qq_rows == [("mq1", "پرسش مهاجرت‌یافته؟", 2)]
