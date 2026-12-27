# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 regression tests for real bugs caught during live browser E2E."""
import uuid

from backend.app.services.course_service import course_service


def test_summary_and_subtitles_resolve_db_only_course(client, admin_token):
    """DB-created courses missing from in-memory catalog must NOT 404 on /summary or /subtitles."""
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    cid = f"course-dbonly-{uuid.uuid4().hex[:6]}"

    res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره آزمایشی فقط دیتابیس",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "20000",
            "price_tomans": 20000,
            "type": "offline",
            "content_kind": "studio_course",
        },
        headers=adm_hdr,
    )
    assert res.status_code in (200, 201), res.text

    # Simulate another worker / process restart where in-memory catalog does not have this course
    original_courses = list(course_service.courses)
    course_service.courses = [c for c in course_service.courses if c.get("id") != cid]
    try:
        sum_res = client.get(f"/api/v1/courses/{cid}/chapters/1/summary", headers=adm_hdr)
        assert sum_res.status_code == 200, sum_res.text

        sub_res = client.get(f"/api/v1/courses/{cid}/chapters/1/subtitles?format=json", headers=adm_hdr)
        assert sub_res.status_code == 200, sub_res.text
        assert sub_res.json().get("cues") == []
    finally:
        course_service.courses = original_courses
