"""
Tests for LMS Chapter Quizzes, Auto-Certificate Issuance, and Class Notification/SMS Dispatch.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.abspath("."))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.security import create_access_token

client = TestClient(app)


def _register_student():
    phone = f"0916{uuid.uuid4().int % 10000000:07d}"
    from backend.tests.auth_helpers import register_and_verify_student
    res = register_and_verify_student(
        client,
        full_name="دانشجوی آزمون",
        phone=phone,
        password="Password123!",
    )
    assert res.status_code == 200, res.text
    data = res.json()
    return data["id"], data["access_token"]


def test_lms_endpoints_require_auth():
    assert client.get("/api/v1/quizzes/course-falsafe-asfar-1/1").status_code == 401
    assert client.post("/api/v1/quizzes/course-falsafe-asfar-1/1/submit", json={"answers": [1, 1, 1]}).status_code == 401
    assert client.get("/api/v1/notifications/my").status_code == 401
    assert (
        client.post(
            "/api/v1/notifications/send-class-reminder",
            json={"course_id": "course-falsafe-asfar-1", "session_time_label": "چهارشنبه ۱۸:۰۰", "send_sms": False},
        ).status_code
        == 401
    )


def test_student_cannot_send_class_reminder():
    _, token = _register_student()
    res = client.post(
        "/api/v1/notifications/send-class-reminder",
        json={"course_id": "course-falsafe-asfar-1", "session_time_label": "چهارشنبه ۱۸:۰۰", "send_sms": False},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403


def test_chapter_quiz_auto_certificate_and_class_reminder_flow():
    user_id, student_token = _register_student()
    headers = {"Authorization": f"Bearer {student_token}"}

    # Enroll student in free course
    enroll_res = client.post("/api/v1/courses/course-ishraq/enroll", headers=headers)
    assert enroll_res.status_code == 200, enroll_res.text

    # Seed DB quiz for course-ishraq/1 (Wave 1 removed fake hardcoded quiz bank)
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"phone": "09120000000", "password": "admin_secret_2026"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_token = admin_login.json()["access_token"]
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    assert client.put(
        "/api/v1/quizzes/course-ishraq/1/admin",
        json={
            "title": "آزمونک حکمت اشراق",
            "pass_threshold": 70,
            "questions": [
                {"id": "q1", "question": "سؤال ۱؟", "options": ["الف", "ب"], "correct_index": 1, "explanation": "توضیح ۱"},
                {"id": "q2", "question": "سؤال ۲؟", "options": ["الف", "ب"], "correct_index": 1, "explanation": "توضیح ۲"},
                {"id": "q3", "question": "سؤال ۳؟", "options": ["الف", "ب"], "correct_index": 1, "explanation": "توضیح ۳"},
            ],
        },
        headers=adm_hdr,
    ).status_code == 200

    # Complete all lessons >=90% so certificate auto-issuance succeeds under S-14
    from backend.tests.wave1_test_helpers import complete_course_lessons_and_quizzes_for_user
    complete_course_lessons_and_quizzes_for_user(user_id, "course-ishraq")

    # 1. Fetch chapter quiz (correct_index must NOT be leaked)
    quiz_res = client.get("/api/v1/quizzes/course-ishraq/1", headers=headers)
    assert quiz_res.status_code == 200, quiz_res.text
    quiz_data = quiz_res.json()
    assert len(quiz_data["questions"]) == 3
    assert "correct_index" not in quiz_data["questions"][0]

    # 2. Submit passing answers [1, 1, 1] for philosophy/ishraq bank
    sub_res = client.post(
        "/api/v1/quizzes/course-ishraq/1/submit",
        json={"answers": [1, 1, 1]},
        headers=headers,
    )
    assert sub_res.status_code == 200, sub_res.text
    sub_data = sub_res.json()
    assert sub_data["passed"] is True
    assert sub_data["score_percent"] == 100
    assert sub_data["certificate_issued"] is True
    assert sub_data["certificate_code"]

    # 3. Admin sends class reminder notification + sandbox SMS
    rem_res = client.post(
        "/api/v1/notifications/send-class-reminder",
        json={
            "course_id": "course-ishraq",
            "session_time_label": "پنجشنبه ساعت ۱۸:۰۰",
            "send_sms": True,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert rem_res.status_code == 200, rem_res.text
    rem_data = rem_res.json()
    assert rem_data["success"] is True
    assert rem_data["notified_students_count"] >= 1
    assert rem_data["sms_dispatched_count"] >= 1

    # 4. Student sees both certificate notification and class reminder in /notifications/my
    notif_res = client.get("/api/v1/notifications/my", headers=headers)
    assert notif_res.status_code == 200, notif_res.text
    notifs = notif_res.json()["notifications"]
    assert len(notifs) >= 2
    first_id = notifs[0]["id"]

    # 5. Mark notification read
    read_res = client.patch(f"/api/v1/notifications/{first_id}/read", headers=headers)
    assert read_res.status_code == 200, read_res.text
    assert read_res.json()["is_read"] is True


def test_admin_custom_chapter_quiz_builder_lifecycle():
    _, student_token = _register_student()
    student_headers = {"Authorization": f"Bearer {student_token}"}

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"phone": "09120000000", "password": "admin_secret_2026"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    test_course_id = "course-ishraq"
    test_chapter_id = 99

    # 1. Student cannot access admin quiz endpoints
    assert client.get(f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/admin", headers=student_headers).status_code == 403
    assert client.put(
        f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/admin",
        json={
            "title": "آزمونک تستی",
            "pass_threshold": 60,
            "questions": [
                {
                    "question": "پرسش اول؟",
                    "options": ["الف", "ب"],
                    "correct_index": 0,
                    "explanation": "توضیح",
                }
            ],
        },
        headers=student_headers,
    ).status_code == 403

    # 2. Admin creates custom 2-question quiz
    put_res = client.put(
        f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/admin",
        json={
            "title": "آزمونک سفارشی فصل ۹۹",
            "pass_threshold": 50,
            "questions": [
                {
                    "question": "نخستین اصل در حکمت اشراق چیست؟",
                    "options": ["نور الانوار", "هیولای اولی", "طبعیت"],
                    "correct_index": 0,
                    "explanation": "نور الانوار مبدأ همه انوار است.",
                },
                {
                    "question": "بنیان‌گذار حکمت اشراق کیست؟",
                    "options": ["ابن سینا", "شیخ شهاب‌الدین سهروردی"],
                    "correct_index": 1,
                    "explanation": "شیخ اشراق سهروردی.",
                },
            ],
        },
        headers=admin_headers,
    )
    assert put_res.status_code == 200, put_res.text
    assert put_res.json()["is_custom"] is True

    # 3. Admin GET returns full questions with correct_index
    admin_get = client.get(f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/admin", headers=admin_headers)
    assert admin_get.status_code == 200, admin_get.text
    assert admin_get.json()["is_custom"] is True
    assert len(admin_get.json()["questions"]) == 2
    assert admin_get.json()["questions"][1]["correct_index"] == 1

    # 4. Enroll student first (Wave 1 requires active enrollment to view quiz)
    assert client.post(f"/api/v1/courses/{test_course_id}/enroll", headers=student_headers).status_code == 200
    stu_get = client.get(f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}", headers=student_headers)
    assert stu_get.status_code == 200, stu_get.text
    assert len(stu_get.json()["questions"]) == 2
    assert "correct_index" not in stu_get.json()["questions"][0]

    # 5. Submit custom quiz answers [0, 1] -> 100%
    sub_res = client.post(
        f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/submit",
        json={"answers": [0, 1]},
        headers=student_headers,
    )
    assert sub_res.status_code == 200, sub_res.text
    assert sub_res.json()["score_percent"] == 100
    assert sub_res.json()["passed"] is True

    # 6. Admin deletes quiz -> empty DB state (no fake fallback bank)
    del_res = client.delete(f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/admin", headers=admin_headers)
    assert del_res.status_code == 200, del_res.text
    after_reset = client.get(f"/api/v1/quizzes/{test_course_id}/{test_chapter_id}/admin", headers=admin_headers)
    assert after_reset.status_code == 200
    assert after_reset.json()["is_custom"] is False
    assert len(after_reset.json()["questions"]) == 0
