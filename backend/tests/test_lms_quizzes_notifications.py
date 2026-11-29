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
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "دانشجوی آزمون",
            "phone": phone,
            "password": "Password123!",
        },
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
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"phone": "09120000000", "password": "admin_secret_2026"},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_token = admin_login.json()["access_token"]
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
