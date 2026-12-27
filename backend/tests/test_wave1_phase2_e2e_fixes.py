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


def test_dashboard_live_cards_no_catalog_leak_or_fake_topic():
    """Student live cards must only show enrolled online courses and contain no fake topic/schedule."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    cal_text = (root / "frontend/src/components/dashboard/OnlineClassesCalendarCard.tsx").read_text(encoding="utf-8")
    cd_text = (root / "frontend/src/components/dashboard/shared/LiveClassCountdownCard.tsx").read_text(encoding="utf-8")
    adm_text = (root / "frontend/src/components/admin/tabs/AdminCoursesTab.tsx").read_text(encoding="utf-8")

    assert "academyOnline" not in cal_text
    assert "academyOnline" not in cd_text
    assert "تبیین برهان امکان و وجوب و قاعده الواحد" not in cal_text
    assert "سلسله مباحث معرفت‌شناسی و نهایة الحکمة" not in cal_text
    assert "|| Boolean(c.schedule)" not in cal_text
    assert "|| Boolean(c.schedule)" not in cd_text
    assert "useState('دوشنبه‌ها ساعت ۱۸:۰۰ الی ۱۹:۳۰')" not in adm_text
    assert "useState('https://www.skyroom.online/ch/zanjirzan/live')" not in adm_text


def test_orders_my_endpoint_requires_auth_and_isolates_users(client, student_token, admin_token):
    """GET /api/v1/orders/my returns only the caller's real DB orders and blocks anonymous access."""
    assert client.get("/api/v1/orders/my").status_code == 401

    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    stu_hdr = {"Authorization": f"Bearer {student_token}"}

    cid = f"course-ord-{uuid.uuid4().hex[:6]}"
    c_res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره سفارش واقعی",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "15000",
            "price_tomans": 15000,
            "type": "offline",
            "content_kind": "studio_course",
        },
        headers=adm_hdr,
    )
    assert c_res.status_code in (200, 201), c_res.text

    o_res = client.post(
        "/api/v1/orders/create",
        json={
            "items": [{"item_id": cid, "item_type": "course", "title": "دوره سفارش واقعی", "price": 15000, "quantity": 1}],
            "recipient_name": "دانشجو تست",
            "recipient_phone": "09121112233",
        },
        headers=stu_hdr,
    )
    assert o_res.status_code == 200, o_res.text
    order_id = o_res.json()["order_id"]

    stu_orders = client.get("/api/v1/orders/my", headers=stu_hdr)
    assert stu_orders.status_code == 200, stu_orders.text
    stu_ids = [o["order_id"] for o in stu_orders.json()]
    assert order_id in stu_ids

    adm_orders = client.get("/api/v1/orders/my", headers=adm_hdr)
    assert adm_orders.status_code == 200, adm_orders.text
    adm_ids = [o["order_id"] for o in adm_orders.json()]
    assert order_id not in adm_ids


def test_session_one_not_unconditionally_free_preview():
    """First lesson of a paid course must only show free preview when explicitly flagged."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    acc = (root / "frontend/src/components/course/CourseSyllabusAccordion.tsx").read_text(encoding="utf-8")
    lst = (root / "frontend/src/components/course/CourseSyllabusList.tsx").read_text(encoding="utf-8")
    sb = (root / "frontend/src/components/course/CoursePlaylistSidebar.tsx").read_text(encoding="utf-8")
    lrn = (root / "frontend/src/app/courses/[id]/learn/page.tsx").read_text(encoding="utf-8")

    assert "idx === 0 || ch.is_preview" not in acc
    assert "idx === 0 || ch.is_preview" not in lst
    assert "!!ch.isFreePreview || idx === 0" not in sb
    assert "activeChapterIndex === 0 || isFree" not in lrn


def test_orphaned_quiz_ignored_for_certificate_and_no_fake_40h(client, student_token, admin_token):
    """Orphaned quiz for a non-existent chapter must not block certificates; no fake 40h in UI."""
    import re
    from pathlib import Path

    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    stu_hdr = {"Authorization": f"Bearer {student_token}"}
    cid = f"course-cert-{uuid.uuid4().hex[:6]}"

    c_res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره گواهی بدون آزمونک یتیم",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "رایگان",
            "price_tomans": 0,
            "type": "offline",
            "content_kind": "studio_course",
        },
        headers=adm_hdr,
    )
    assert c_res.status_code in (200, 201), c_res.text

    ch_res = client.post(
        f"/api/v1/admin/courses/{cid}/chapters",
        json={"title": "جلسه اول", "duration": "00:10", "isFreePreview": True},
        headers=adm_hdr,
    )
    assert ch_res.status_code == 200, ch_res.text
    ch1_id = ch_res.json()["chapter"]["id"]

    # Valid quiz on real lesson 1
    q1 = client.put(
        f"/api/v1/quizzes/{cid}/{ch1_id}/admin",
        json={
            "title": "آزمونک جلسه اول",
            "pass_threshold": 70,
            "questions": [{"id": "q1", "question": "سوال؟", "options": ["الف", "ب"], "correct_index": 0}],
        },
        headers=adm_hdr,
    )
    assert q1.status_code == 200, q1.text

    # Orphaned quiz pointing to non-existent lesson 99
    q99 = client.put(
        f"/api/v1/quizzes/{cid}/99/admin",
        json={
            "title": "آزمونک یتیم",
            "pass_threshold": 70,
            "questions": [{"id": "q99", "question": "سوال؟", "options": ["الف", "ب"], "correct_index": 0}],
        },
        headers=adm_hdr,
    )
    assert q99.status_code == 200, q99.text

    enr = client.post(f"/api/v1/courses/{cid}/enroll", headers=stu_hdr)
    assert enr.status_code in (200, 201), enr.text

    sub = client.post(
        f"/api/v1/quizzes/{cid}/{ch1_id}/submit",
        json={"answers": [0]},
        headers=stu_hdr,
    )
    assert sub.status_code == 200, sub.text
    body = sub.json()
    assert body["passed"] is True
    assert body["certificate_issued"] is True
    assert re.match(r"^ZAN-CERT-\d{4}-[0-9A-F]{24}$", body["certificate_code"])

    root = Path(__file__).resolve().parents[2]
    cert_tab = (root / "frontend/src/components/dashboard/tabs/DashboardCertificatesTab.tsx").read_text(encoding="utf-8")
    assert "toLocaleDigits(40" not in cert_tab
    assert "'2024-09-11'" not in cert_tab




