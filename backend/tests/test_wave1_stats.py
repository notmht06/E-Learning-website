# -*- coding: utf-8 -*-
"""Wave 1 Item 3 regression tests: real DB analytics, 'بدون داده' growth, and student overview."""
import asyncio
import uuid
from datetime import datetime, timedelta
from backend.app.models.database import async_session
from backend.app.models.models import Order, User, Enrollment, StudyNote, LessonProgress
from backend.app.core.security import hash_password


def test_admin_analytics_no_fake_growth_and_zero_streams(client, admin_token):
    res = client.get("/api/v1/admin/analytics", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["monthly_sales_growth"] != "+18.4%"
    assert data["monthly_sales_growth"] in ("بدون داده",) or data["monthly_sales_growth"].endswith("%")
    assert len(data["revenue_7days"]) == 7
    assert len(data["revenue_30days"]) == 4


def test_admin_analytics_growth_no_data_when_prev_month_empty(client, admin_token):
    from sqlalchemy import delete

    async def _clean_and_seed():
        async with async_session() as db:
            await db.execute(delete(Order))
            await db.execute(delete(LessonProgress))
            await db.commit()
            db.add(
                Order(
                    id=f"ord-stat-{uuid.uuid4().hex[:8]}",
                    user_id="usr-140301",
                    tracking_number=f"TRK-{uuid.uuid4().hex[:8]}",
                    total_amount=50000,
                    status="paid",
                    created_at=datetime.utcnow() - timedelta(days=1),
                )
            )
            await db.commit()

    asyncio.run(_clean_and_seed())
    res = client.get("/api/v1/admin/analytics", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["monthly_sales_growth"] == "بدون داده"
    assert body["active_streams_today"] == 0
    assert body["total_books_shipped"] == 0
    assert body["total_revenue_value"] == 50000


def test_student_overview_returns_real_db_counts(client):
    phone = f"0917{uuid.uuid4().int % 10_000_000:07d}"
    pw = "StudentOverview!1"
    uid = f"usr-ov-{uuid.uuid4().hex[:8]}"

    async def _seed():
        async with async_session() as db:
            db.add(
                User(
                    id=uid,
                    mobile=phone,
                    full_name="دانشجوی آزمون آمار",
                    role="student",
                    is_active=True,
                    hashed_password=hash_password(pw),
                )
            )
            await db.flush()
            db.add(
                StudyNote(
                    id=f"note-ov-{uuid.uuid4().hex[:8]}",
                    user_id=uid,
                    course_id="course-mantiq-mabadi",
                    chapter_id=1,
                    title="عنوان آزمون",
                    content="یادداشت واقعی آزمون",
                )
            )
            await db.commit()

    asyncio.run(_seed())
    tok = client.post("/api/v1/auth/login", json={"phone": phone, "password": pw}).json()["access_token"]
    assert client.get("/api/v1/auth/me/overview").status_code == 401
    res = client.get("/api/v1/auth/me/overview", headers={"Authorization": f"Bearer {tok}"})
    assert res.status_code == 200, res.text
    ov = res.json()
    assert ov["enrolled_courses_count"] == 0
    assert ov["overall_progress_percent"] == 0
    assert ov["notes_count"] == 1
    assert ov["paid_orders_count"] == 0
    assert len(ov["activity_7days"]) == 7
    assert all(p["value"] == 0 for p in ov["activity_7days"])
