# -*- coding: utf-8 -*-
"""Security regression tests for Phase 1 Critical Audit Fixes."""
import uuid
from unittest.mock import patch

import pytest

from backend.app.core.config import Settings, settings
from backend.app.core.security import create_access_token
from backend.tests.test_adversarial_m2_challenger2 import create_fresh_student


def test_production_config_rejects_placeholder_and_repo_secrets():
    for bad_secret in (
        "REPLACE_WITH_64_CHAR_RANDOM_SECRET",
        "production_secure_secret_key_zanjirzan_2024",
    ):
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            Settings(ENVIRONMENT="production", SECRET_KEY=bad_secret, OTP_MODE="production")


def test_production_jwt_requires_jti_claim(client):
    _, user_id, _ = create_fresh_student("sec_jti_check")
    token_without_jti = create_access_token({"sub": user_id, "role": "student"})
    with patch.object(settings, "ENVIRONMENT", "production"):
        res = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token_without_jti}"},
        )
        assert res.status_code == 401


def test_paid_course_direct_enroll_blocked_without_payment(client):
    from backend.app.services.course_service import course_service

    paid_id = f"course-paid-sec-{uuid.uuid4().hex[:8]}"
    course_service.courses.append(
        {
            "id": paid_id,
            "title": "دوره پولی آزمون ثبت‌نام",
            "price": "480,000 تومان",
            "syllabus": [{"id": 1, "title": "جلسه ۱"}],
        }
    )
    try:
        _, _, student_token = create_fresh_student("sec_paid_enroll")
        res = client.post(
            f"/api/v1/courses/{paid_id}/enroll",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert res.status_code == 402
    finally:
        course_service.courses = [c for c in course_service.courses if c.get("id") != paid_id]


def test_stream_video_quality_blocks_local_file_disclosure(client):
    for malicious_src in (
        ".env",
        "backend/app/core/config.py",
        "/videos/../../.env",
        "/static/uploads/../../../.env",
        "https://evil.example.com/payload.mp4",
    ):
        res = client.get(f"/api/v1/stream/video-quality?src={malicious_src}")
        assert res.status_code == 404, f"Expected 404 for {malicious_src}, got {res.status_code}"
