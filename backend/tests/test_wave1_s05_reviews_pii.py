# -*- coding: utf-8 -*-
"""Wave 1 S-05 regression test: public reviews must never expose user_phone, user_id, or is_user_banned."""
import asyncio
import uuid
from backend.app.models.database import async_session
from backend.app.models.models import CourseReview, Enrollment


def test_public_reviews_strip_pii_while_admin_reviews_keep_moderation_fields(client, student_token, admin_token):
    course_id = "course-mantiq-mabadi"
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {student_token}"}).json()
    uid = me["id"]
    phone = me["phone"]

    async def _seed():
        async with async_session() as db:
            db.add(
                CourseReview(
                    id=f"rev-s05-{uuid.uuid4().hex[:8]}",
                    course_id=course_id,
                    user_id=uid,
                    rating=5,
                    comment="درس‌گفتاری بسیار دقیق و برهانی",
                )
            )
            await db.commit()

    asyncio.run(_seed())

    pub = client.get(f"/api/v1/courses/{course_id}/reviews")
    assert pub.status_code == 200
    body = pub.json()
    assert len(body["reviews"]) >= 1
    for rev in body["reviews"]:
        assert "user_phone" not in rev
        assert "user_id" not in rev
        assert "is_user_banned" not in rev
        assert phone not in str(rev)

    # Admin moderation route retains user_id, user_phone, and is_user_banned
    adm = client.get("/api/v1/admin/reviews", headers={"Authorization": f"Bearer {admin_token}"})
    assert adm.status_code == 200
    adm_rows = [r for r in adm.json() if r["course_id"] == course_id and r.get("user_id") == uid]
    assert adm_rows
    assert adm_rows[0]["user_phone"] == phone
    assert "is_user_banned" in adm_rows[0]
