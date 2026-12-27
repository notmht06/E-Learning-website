"""
Student Notifications, Online Class Reminders & SMS Dispatch Endpoints.
Complies with BACKEND_SYSTEM_DESIGN.md and Persian Writing Standards.
"""
import hashlib
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user, get_current_admin
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException
from backend.app.core.queue import QUEUE_NOTIFICATIONS_SMS, enqueue_job
import backend.app.core.worker  # noqa: F401 - ensure task handlers are registered
from backend.app.models.database import get_db
from backend.app.models.models import Course, Enrollment, StudentNotification, User

router = APIRouter()


class ClassReminderRequest(BaseModel):
    course_id: str = Field(..., min_length=1, description="Target course ID")
    session_time_label: str = Field(..., min_length=2, max_length=120, description="Persian date/time label")
    custom_message: Optional[str] = Field(default=None, max_length=500)
    send_sms: bool = Field(default=True)
    idempotency_key: Optional[str] = Field(default=None, max_length=150)


@router.get("/my", summary="Get student notifications and upcoming class alerts")
async def get_my_notifications(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Returns persisted StudentNotification entries for the logged-in user,
    plus upcoming online class alerts derived from active enrollments.
    """
    res_notifs = await db.execute(
        select(StudentNotification)
        .where(
            (StudentNotification.user_id == user["id"]) | (StudentNotification.user_id.is_(None))
        )
        .order_by(desc(StudentNotification.created_at))
        .limit(20)
    )
    from backend.app.core.redis_client import redis_service

    persisted = []
    for n in res_notifs.scalars().all():
        n_dict = n.to_dict()
        if n.user_id is None and not n_dict.get("is_read"):
            if await redis_service.get(f"notif_read:{user['id']}:{n.id}") == "1":
                n_dict["is_read"] = True
        persisted.append(n_dict)

    # Derive live class alerts for active enrolled online courses
    res_enr = await db.execute(
        select(Enrollment).where(
            Enrollment.user_id == user["id"],
            Enrollment.status == "active",
        )
    )
    enrolled_ids = [e.course_id for e in res_enr.scalars().all()]

    derived_alerts: List[Dict[str, Any]] = []
    if enrolled_ids:
        res_courses = await db.execute(
            select(Course).where(Course.id.in_(enrolled_ids))
        )
        for c in res_courses.scalars().all():
            if c.course_type == "online" or c.schedule:
                live_id = f"live-{c.id}"
                is_live_read = (await redis_service.get(f"notif_read:{user['id']}:{live_id}")) == "1"
                derived_alerts.append({
                    "id": live_id,
                    "user_id": user["id"],
                    "course_id": c.id,
                    "title": f"برنامه کلاس آنلاین: {c.title_fa}",
                    "message": f"زمان برگزاری: {c.schedule or 'طبق برنامه هفتگی'} — با حضور حجت الاسلام دکتر زنجیرزن حسینی",
                    "channel": "in_app",
                    "scheduled_for": c.schedule,
                    "is_read": is_live_read,
                    "created_at": datetime.utcnow().isoformat(),
                })

    combined = persisted + derived_alerts
    unread_count = sum(1 for item in combined if not item.get("is_read"))

    return {
        "notifications": combined,
        "unread_count": unread_count,
    }


@router.patch("/{notif_id}/read", summary="Mark a notification as read")
async def mark_notification_read(
    notif_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Marks a persisted student notification as read."""
    from backend.app.core.redis_client import redis_service

    if notif_id.startswith("live-"):
        await redis_service.set(f"notif_read:{user['id']}:{notif_id}", "1", ex=86400 * 30)
        return {"success": True, "id": notif_id, "is_read": True}

    res = await db.execute(
        select(StudentNotification).where(
            StudentNotification.id == notif_id,
            (StudentNotification.user_id == user["id"]) | (StudentNotification.user_id.is_(None)),
        )
    )
    notif = res.scalar_one_or_none()
    if not notif:
        raise AppException(
            message="اعلان مورد نظر یافت نشد.",
            code="NOTIFICATION_NOT_FOUND",
            status_code=404,
        )
    if notif.user_id is None:
        await redis_service.set(f"notif_read:{user['id']}:{notif_id}", "1", ex=86400 * 30)
    else:
        notif.is_read = True
        await db.commit()
    return {"success": True, "id": notif_id, "is_read": True}


@router.post("/send-class-reminder", summary="Send class reminder notification and SMS to enrolled students")
async def send_class_reminder(
    req: ClassReminderRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Admin endpoint: creates in-app StudentNotification rows for every active student enrolled in
    the target course and optionally dispatches SMS reminders.
    """
    res_course = await db.execute(select(Course).where(Course.id == req.course_id))
    course = res_course.scalar_one_or_none()
    course_title = course.title_fa if course else req.course_id

    from backend.app.services.course_service import course_service
    candidate_ids = {req.course_id}
    alias_target = course_service.COURSE_ID_ALIASES.get(req.course_id)
    if alias_target:
        candidate_ids.add(alias_target)
    for k, v in course_service.COURSE_ID_ALIASES.items():
        if v == req.course_id:
            candidate_ids.add(k)

    res_enr = await db.execute(
        select(Enrollment, User)
        .join(User, Enrollment.user_id == User.id)
        .where(
            Enrollment.course_id.in_(list(candidate_ids)),
            Enrollment.status == "active",
        )
    )
    rows = res_enr.all()

    reminder_body = req.custom_message.strip() if req.custom_message else (
        f"یادآوری کلاس «{course_title}» در زمان {req.session_time_label} با حضور حجت الاسلام دکتر زنجیرزن حسینی.\n"
        f"ورود به جلسه: {settings.SITE_URL.rstrip('/')}/courses/{req.course_id}"
    )

    sms_recipients: List[str] = [
        student.mobile for _enr, student in rows if req.send_sms and student.mobile
    ]

    sms_job_id = None
    sms_mode = "disabled"
    sms_deduplicated = False
    sms_idem_key = None
    if req.send_sms and sms_recipients:
        if req.idempotency_key and req.idempotency_key.strip():
            sms_idem_key = f"sms_reminder:{req.course_id}:{req.idempotency_key.strip()}"
        else:
            raw_sig = f"{req.course_id}|{req.session_time_label}|{reminder_body}|{','.join(sorted(sms_recipients))}"
            digest = hashlib.sha256(raw_sig.encode("utf-8")).hexdigest()[:24]
            sms_idem_key = f"sms_reminder:{req.course_id}:{digest}"

        job = await enqueue_job(
            db=db,
            queue_name=QUEUE_NOTIFICATIONS_SMS,
            task_name="dispatch_bulk_sms",
            payload={
                "phone_numbers": sms_recipients,
                "message_text": reminder_body,
                "course_id": req.course_id,
                "course_title": course_title,
                "session_time_label": req.session_time_label,
            },
            idempotency_key=sms_idem_key,
        )
        sms_job_id = job.get("job_id")
        sms_deduplicated = bool(job.get("deduplicated"))
        sms_mode = "queued"

    notified_count = 0
    if not sms_deduplicated:
        for _enr, student in rows:
            db.add(
                StudentNotification(
                    id=f"notif-{uuid.uuid4().hex[:10]}",
                    user_id=student.id,
                    course_id=req.course_id,
                    title=f"یادآوری جلسه: {course_title}",
                    message=reminder_body,
                    channel="both" if req.send_sms else "in_app",
                    scheduled_for=req.session_time_label,
                    is_read=False,
                    created_at=datetime.utcnow(),
                )
            )
            notified_count += 1

    await db.commit()

    return {
        "success": True,
        "course_id": req.course_id,
        "course_title": course_title,
        "notified_students_count": notified_count,
        "sms_dispatched_count": len(sms_recipients),
        "sms_mode": sms_mode,
        "queued": bool(sms_job_id),
        "deduplicated": sms_deduplicated,
        "idempotency_key": sms_idem_key,
        "job_id": sms_job_id,
        "queue": QUEUE_NOTIFICATIONS_SMS if sms_job_id else None,
        "message": f"یادآوری جلسه برای {notified_count} دانشجوی ثبت‌نام‌شده ثبت شد.",
    }
