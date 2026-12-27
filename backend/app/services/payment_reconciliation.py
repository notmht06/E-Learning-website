"""
Payment Reconciliation Service & Admin Manual Resolution Engine.
- Exponential backoff for inconclusive/in-bank transactions.
- Conditional atomic lease_token claims so multiple instances never double-process a transaction.
- Deduplicated admin alerts when a transaction exceeds retry threshold, stays stuck, or requires refund.
- Admin manual 'mark_failed' ALWAYS re-queries Zarinpal inquiry.json and refuses PAID/VERIFIED/IN_BANK/UNKNOWN.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from backend.app.core.config import settings
from backend.app.core.exceptions import AppException
from backend.app.core.queue import OutboxPublisher
from backend.app.models.database import async_session
from backend.app.models.models import (
    Course,
    Enrollment,
    Order,
    OutboxEvent,
    PaymentTransaction,
    StudentNotification,
    User,
)
from backend.app.services.payment_gateway_service import payment_gateway

logger = logging.getLogger("platform.payment.reconciler")

BACKOFF_SCHEDULE_SECONDS = (30, 60, 120, 300, 900, 1800, 3600)
ALERT_ATTEMPT_THRESHOLD = 3
ALERT_AGE_MINUTES = 15


def compute_backoff_seconds(attempts: int) -> int:
    idx = max(0, min(int(attempts) - 1, len(BACKOFF_SCHEDULE_SECONDS) - 1))
    return BACKOFF_SCHEDULE_SECONDS[idx]


async def create_admin_payment_alert(
    authority: str,
    order_id: str,
    title: str,
    message: str,
    event_key: str,
    *,
    event_type: str = "payment.alert_admin",
    payload: Optional[Dict[str, Any]] = None,
) -> bool:
    """Creates a deduplicated admin alert (OutboxEvent + in-app StudentNotification for active admins)."""
    async with async_session() as db:
        existing = (
            await db.execute(select(OutboxEvent.id).where(OutboxEvent.idempotency_key == event_key))
        ).scalar_one_or_none()
        if existing:
            return False

        await OutboxPublisher.record_event(
            db=db,
            event_type=event_type,
            aggregate_type="payment",
            aggregate_id=authority,
            payload=payload or {"authority": authority, "order_id": order_id, "message": message},
            idempotency_key=event_key,
        )

        admin_ids = (
            await db.execute(select(User.id).where(User.role == "admin", User.is_active == True))  # noqa: E712
        ).scalars().all()
        now = datetime.utcnow()
        for aid in admin_ids:
            db.add(
                StudentNotification(
                    id=f"ntf-{uuid.uuid4().hex[:10]}",
                    user_id=aid,
                    course_id=None,
                    title=title[:255],
                    message=message,
                    channel="in_app",
                    is_read=False,
                    created_at=now,
                )
            )
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return False
    logger.warning("ADMIN PAYMENT ALERT [%s] order=%s auth=%s: %s", event_type, order_id, authority, message)
    return True


async def _settle_reconciled_paid(
    *,
    authority: str,
    lease_token: str,
    order_id: str,
    tx_user_id: Optional[str],
    tx_amount: int,
    ref_id: str,
    card_mask: str,
) -> Dict[str, Any]:
    """Short atomic settlement transaction after gateway verified a payment during reconciliation."""
    from backend.app.api.v1.endpoints.payment import _load_order_for_update, _process_order_paid_and_enroll
    from backend.app.services.order_service import order_service

    now = datetime.utcnow()
    try:
        async with async_session() as db:
            settled_order = await _load_order_for_update(db, order_id) if order_id else None
            if order_id:
                other_paid = (
                    await db.execute(
                        select(PaymentTransaction.authority).where(
                            PaymentTransaction.order_id == order_id,
                            PaymentTransaction.authority != authority,
                            PaymentTransaction.status.in_(["paid", "verified"]),
                        )
                    )
                ).scalar_one_or_none()
                if other_paid:
                    await db.rollback()
                    return await _park_needs_reconciliation(
                        authority=authority,
                        lease_token=lease_token,
                        gateway_status="DUPLICATE_ORDER_PAID",
                        last_error="برای این سفارش تراکنش موفق دیگری ثبت شده است.",
                        reference_id=ref_id,
                        card_mask=card_mask,
                    )
            if settled_order is not None and int(settled_order.total_amount or 0) != tx_amount:
                await db.rollback()
                return await _park_needs_reconciliation(
                    authority=authority,
                    lease_token=lease_token,
                    gateway_status="ORDER_AMOUNT_MISMATCH",
                    last_error="مبلغ سفارش با مبلغ تراکنش مطابقت ندارد.",
                    reference_id=ref_id,
                    card_mask=card_mask,
                )

            upd = await db.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.authority == authority,
                    PaymentTransaction.status == "verifying",
                    PaymentTransaction.lease_token == lease_token,
                )
                .values(
                    status="paid",
                    reference_id=ref_id[:100],
                    card_mask=card_mask[:50],
                    paid_at=now,
                    gateway_status="VERIFIED",
                    last_error=None,
                    lease_token=None,
                    lease_expires_at=None,
                    next_reconcile_at=None,
                    updated_at=now,
                )
            )
            if upd.rowcount != 1:
                await db.rollback()
                return {"authority": authority, "outcome": "skipped_lease_lost"}

            effective_uid = (settled_order.user_id if settled_order else None) or tx_user_id or ""
            dup_courses = await _process_order_paid_and_enroll(
                db,
                order_id,
                effective_uid,
                commit=False,
                locked_order=settled_order,
                paid_amount=tx_amount,
                authority=authority,
            )
            needs_refund = bool(dup_courses and tx_amount > 0)
            if needs_refund:
                await db.execute(
                    update(PaymentTransaction)
                    .where(PaymentTransaction.authority == authority)
                    .values(
                        needs_refund=True,
                        refund_reason=f"DUPLICATE_COURSE_PURCHASE:{','.join(sorted(dup_courses))}",
                    )
                )
            await db.commit()
    except Exception as exc:
        logger.error("Reconciliation settlement error for %s: %s", authority, exc)
        return await _park_needs_reconciliation(
            authority=authority,
            lease_token=lease_token,
            gateway_status="VERIFIED_SETTLEMENT_ERROR",
            last_error=str(exc),
            reference_id=ref_id,
            card_mask=card_mask,
        )

    if needs_refund:
        await create_admin_payment_alert(
            authority=authority,
            order_id=order_id,
            title="هشدار پرداخت تکراری نیازمند بازپرداخت",
            message=(
                f"سفارش {order_id} (شناسه {authority}) برای دورهٔ تملک‌شده "
                f"({', '.join(sorted(dup_courses))}) تطبیق و پرداخت شد و باید بازپرداخت شود."
            ),
            event_key=f"payment.refund_alert:{authority}",
            event_type="payment.refund_alert",
        )

    if order_id in order_service.orders:
        order_service.orders[order_id]["status"] = "refund_required" if needs_refund else "paid"
    return {
        "authority": authority,
        "outcome": "paid",
        "reference_id": ref_id,
        "needs_refund": needs_refund,
    }


async def _park_needs_reconciliation(
    *,
    authority: str,
    lease_token: str,
    gateway_status: str,
    last_error: str,
    reference_id: Optional[str] = None,
    card_mask: Optional[str] = None,
) -> Dict[str, Any]:
    now = datetime.utcnow()
    alert_needed = False
    order_id = ""
    attempts = 0

    async with async_session() as db:
        tx = (
            await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == authority))
        ).scalar_one_or_none()
        if not tx:
            return {"authority": authority, "outcome": "not_found"}
        attempts = int(tx.reconcile_attempts or 0) + 1
        order_id = tx.order_id or ""
        created_at = tx.created_at or now
        backoff_sec = compute_backoff_seconds(attempts)
        values: Dict[str, Any] = {
            "status": "needs_reconciliation",
            "reconcile_attempts": attempts,
            "next_reconcile_at": now + timedelta(seconds=backoff_sec),
            "gateway_status": gateway_status[:40],
            "last_error": str(last_error)[:1000],
            "lease_token": None,
            "lease_expires_at": None,
            "updated_at": now,
        }
        if reference_id:
            values["reference_id"] = reference_id[:100]
        if card_mask is not None and card_mask != "":
            values["card_mask"] = card_mask[:50]

        res = await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == authority,
                PaymentTransaction.status == "verifying",
                PaymentTransaction.lease_token == lease_token,
            )
            .values(**values)
        )
        if res.rowcount != 1:
            await db.rollback()
            return {"authority": authority, "outcome": "skipped_lease_lost"}
        await db.commit()

        age_minutes = (now - created_at).total_seconds() / 60.0
        alert_needed = attempts >= ALERT_ATTEMPT_THRESHOLD or age_minutes >= ALERT_AGE_MINUTES

    alert_created = False
    if alert_needed:
        alert_created = await create_admin_payment_alert(
            authority=authority,
            order_id=order_id,
            title="هشدار تراکنش بانکی نیازمند بررسی",
            message=(
                f"تراکنش سفارش {order_id} با شناسه {authority} پس از {attempts} تلاش "
                f"در وضعیت نیاز به بررسی باقی مانده است ({gateway_status})."
            ),
            event_key=f"payment.alert_admin:{authority}:stuck",
        )

    return {
        "authority": authority,
        "outcome": "reconciling",
        "gateway_status": gateway_status,
        "attempts": attempts,
        "backoff_seconds": backoff_sec,
        "alert_created": alert_created,
    }


async def _mark_reconciled_failed(
    *,
    authority: str,
    lease_token: str,
    gateway_status: str,
    last_error: str,
) -> Dict[str, Any]:
    now = datetime.utcnow()
    async with async_session() as db:
        res = await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == authority,
                PaymentTransaction.status == "verifying",
                PaymentTransaction.lease_token == lease_token,
            )
            .values(
                status="failed",
                gateway_status=gateway_status[:40],
                last_error=str(last_error)[:1000],
                card_mask="",
                paid_at=now,
                lease_token=None,
                lease_expires_at=None,
                next_reconcile_at=None,
                updated_at=now,
            )
        )
        if res.rowcount != 1:
            await db.rollback()
            return {"authority": authority, "outcome": "skipped_lease_lost"}
        tx_order_id = (
            await db.execute(
                select(PaymentTransaction.order_id).where(PaymentTransaction.authority == authority)
            )
        ).scalar_one_or_none()
        if tx_order_id:
            from backend.app.services.coupon_service import coupon_service
            await coupon_service.release_coupon_reservation_tx(db, order_id=tx_order_id)
        await db.commit()
    return {"authority": authority, "outcome": "failed", "gateway_status": gateway_status}


async def reconcile_single_payment(authority: str, *, force: bool = False) -> Dict[str, Any]:
    """
    Atomically claims and reconciles a single payment transaction against Zarinpal inquiry.json / verify.json.
    Safe to execute concurrently from multiple workers or scheduler processes.
    """
    now = datetime.utcnow()
    lease_token = uuid.uuid4().hex
    lease_expires = now + timedelta(seconds=settings.PAYMENT_VERIFY_LEASE_SECONDS)

    # Short TX 1: load & conditionally claim with fresh lease_token
    async with async_session() as db:
        tx = (
            await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == authority))
        ).scalar_one_or_none()
        if not tx:
            return {"authority": authority, "outcome": "not_found"}

        status = tx.status
        order_id = tx.order_id or ""
        tx_user_id = tx.user_id
        tx_amount = int(tx.amount or 0)
        old_lease_token = tx.lease_token
        existing_ref = (tx.reference_id or "").strip()
        existing_card = (tx.card_mask or "").strip()

        if status in ("paid", "failed"):
            return {"authority": authority, "outcome": status, "skipped": True}

        if status == "initiating":
            if tx.lease_expires_at is None or tx.lease_expires_at > now:
                return {"authority": authority, "outcome": "skipped_locked"}
            exp_res = await db.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.authority == authority,
                    PaymentTransaction.status == "initiating",
                    PaymentTransaction.lease_token == old_lease_token,
                    PaymentTransaction.lease_expires_at <= now,
                )
                .values(
                    status="failed",
                    gateway_status="INIT_LEASE_EXPIRED",
                    last_error="مهلت ایجاد تراکنش در درگاه به پایان رسید.",
                    lease_token=None,
                    lease_expires_at=None,
                    updated_at=now,
                )
            )
            if exp_res.rowcount != 1:
                await db.rollback()
                return {"authority": authority, "outcome": "skipped_locked"}
            if order_id:
                from backend.app.services.coupon_service import coupon_service
                await coupon_service.release_coupon_reservation_tx(db, order_id=order_id)
            await db.commit()
            return {"authority": authority, "outcome": "initiating_expired"}

        # Never steal an active verifying lease
        if status == "verifying" and (tx.lease_expires_at is None or tx.lease_expires_at > now):
            return {"authority": authority, "outcome": "skipped_locked"}

        legacy_cutoff = now - timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS)
        if not force:
            if status == "pending":
                is_pending_expired = (
                    (tx.expires_at is not None and tx.expires_at <= now)
                    or (
                        tx.expires_at is None
                        and tx.created_at is not None
                        and tx.created_at <= legacy_cutoff
                    )
                )
                if not is_pending_expired:
                    return {"authority": authority, "outcome": "skipped_not_due"}
            if status == "needs_reconciliation" and tx.next_reconcile_at is not None and tx.next_reconcile_at > now:
                return {"authority": authority, "outcome": "skipped_backoff"}

        where_conds = [
            PaymentTransaction.authority == authority,
            PaymentTransaction.status == status,
        ]
        if status == "verifying":
            where_conds.append(PaymentTransaction.lease_expires_at <= now)
            if old_lease_token is not None:
                where_conds.append(PaymentTransaction.lease_token == old_lease_token)
        elif status == "pending" and not force:
            where_conds.append(
                or_(
                    PaymentTransaction.expires_at <= now,
                    and_(
                        PaymentTransaction.expires_at.is_(None),
                        PaymentTransaction.created_at.is_not(None),
                        PaymentTransaction.created_at <= legacy_cutoff,
                    ),
                )
            )
        elif status == "needs_reconciliation" and not force:
            where_conds.append(
                or_(
                    PaymentTransaction.next_reconcile_at.is_(None),
                    PaymentTransaction.next_reconcile_at <= now,
                )
            )

        claim_res = await db.execute(
            update(PaymentTransaction)
            .where(*where_conds)
            .values(
                status="verifying",
                lease_token=lease_token,
                lease_expires_at=lease_expires,
                updated_at=now,
            )
        )
        if claim_res.rowcount != 1:
            await db.rollback()
            return {"authority": authority, "outcome": "skipped_locked"}
        await db.commit()  # <-- release DB lock BEFORE gateway HTTP!

    # If we already captured a valid ref_id before a settlement DB outage (R2), settle immediately!
    if existing_ref:
        return await _settle_reconciled_paid(
            authority=authority,
            lease_token=lease_token,
            order_id=order_id,
            tx_user_id=tx_user_id,
            tx_amount=tx_amount,
            ref_id=existing_ref,
            card_mask=existing_card,
        )

    # Free authority without bank charge
    if tx_amount == 0 or authority.startswith("FREE-AUTH-"):
        return await _settle_reconciled_paid(
            authority=authority,
            lease_token=lease_token,
            order_id=order_id,
            tx_user_id=tx_user_id,
            tx_amount=0,
            ref_id=f"FREE-{uuid.uuid4().hex[:8]}",
            card_mask="رایگان (بدون تراکنش بانکی)",
        )

    # Outside DB TX: query official inquiry.json
    inq_res = await payment_gateway.inquire_payment(authority)
    inq_status = str(inq_res.get("status") or "UNKNOWN").upper()

    if inq_status in ("FAILED", "REVERSED"):
        return await _mark_reconciled_failed(
            authority=authority,
            lease_token=lease_token,
            gateway_status=inq_status,
            last_error=str(inq_res.get("message") or inq_status),
        )

    if inq_status in ("PAID", "VERIFIED"):
        try:
            ver_res = await payment_gateway.verify_payment(authority, tx_amount)
        except Exception as exc:
            return await _park_needs_reconciliation(
                authority=authority,
                lease_token=lease_token,
                gateway_status=f"INQ_{inq_status}_VERIFY_ERR",
                last_error=str(exc),
            )
        outcome = str(ver_res.get("outcome") or ("paid" if ver_res.get("success") else "failed"))
        if outcome == "paid":
            ref_id = str(ver_res.get("reference_id") or "").strip()
            card_mask = str(ver_res.get("card_mask") or "").strip()[:50]
            if not ref_id:
                return await _park_needs_reconciliation(
                    authority=authority,
                    lease_token=lease_token,
                    gateway_status="MISSING_REF_ID",
                    last_error="پاسخ درگاه فاقد کد مرجع معتبر است.",
                    card_mask=card_mask,
                )
            ver_amt = ver_res.get("amount")
            if ver_amt is not None and int(ver_amt) != tx_amount:
                return await _park_needs_reconciliation(
                    authority=authority,
                    lease_token=lease_token,
                    gateway_status="AMOUNT_MISMATCH",
                    last_error=f"مغایرت مبلغ درگاه ({ver_amt}) با تراکنش ({tx_amount}).",
                    reference_id=ref_id,
                    card_mask=card_mask,
                )
            return await _settle_reconciled_paid(
                authority=authority,
                lease_token=lease_token,
                order_id=order_id,
                tx_user_id=tx_user_id,
                tx_amount=tx_amount,
                ref_id=ref_id,
                card_mask=card_mask,
            )
        if outcome == "failed":
            return await _mark_reconciled_failed(
                authority=authority,
                lease_token=lease_token,
                gateway_status=str(ver_res.get("gateway_status") or "FAILED"),
                last_error=str(ver_res.get("message") or "تراکنش توسط بانک رد شد."),
            )
        return await _park_needs_reconciliation(
            authority=authority,
            lease_token=lease_token,
            gateway_status=str(ver_res.get("gateway_status") or "VERIFY_INCONCLUSIVE"),
            last_error=str(ver_res.get("message") or "پاسخ درگاه غیرقطعی بود."),
        )

    # IN_BANK or UNKNOWN -> keep in needs_reconciliation with exponential backoff
    return await _park_needs_reconciliation(
        authority=authority,
        lease_token=lease_token,
        gateway_status=inq_status,
        last_error=str(inq_res.get("message") or "وضعیت تراکنش هنوز قطعی نشده است."),
    )


async def reconcile_stale_payments(batch_size: int = 50) -> Dict[str, Any]:
    """Sweeps expired initiating/pending/verifying and due needs_reconciliation rows safely."""
    now = datetime.utcnow()
    legacy_cutoff = now - timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS)
    summary: Dict[str, Any] = {
        "scanned": 0,
        "initiating_expired": 0,
        "paid": 0,
        "failed": 0,
        "reconciling": 0,
        "skipped_locked": 0,
        "alerts_created": 0,
        "timestamp": now.isoformat(),
    }

    async with async_session() as db:
        cand_res = await db.execute(
            select(PaymentTransaction.authority)
            .where(
                or_(
                    and_(
                        PaymentTransaction.status == "initiating",
                        PaymentTransaction.lease_expires_at <= now,
                    ),
                    and_(
                        PaymentTransaction.status == "verifying",
                        PaymentTransaction.lease_expires_at <= now,
                    ),
                    and_(
                        PaymentTransaction.status == "pending",
                        or_(
                            and_(
                                PaymentTransaction.expires_at.is_not(None),
                                PaymentTransaction.expires_at <= now,
                            ),
                            and_(
                                PaymentTransaction.expires_at.is_(None),
                                PaymentTransaction.created_at.is_not(None),
                                PaymentTransaction.created_at <= legacy_cutoff,
                            ),
                        ),
                    ),
                    and_(
                        PaymentTransaction.status == "needs_reconciliation",
                        or_(
                            PaymentTransaction.next_reconcile_at.is_(None),
                            PaymentTransaction.next_reconcile_at <= now,
                        ),
                    ),
                )
            )
            .order_by(PaymentTransaction.updated_at.asc())
            .limit(batch_size)
        )
        authorities = list(cand_res.scalars().all())

    summary["scanned"] = len(authorities)
    for auth in authorities:
        try:
            r = await reconcile_single_payment(auth, force=False)
            out = r.get("outcome")
            if out in ("initiating_expired", "paid", "failed", "reconciling", "skipped_locked"):
                summary[out] = summary.get(out, 0) + 1
            if r.get("alert_created"):
                summary["alerts_created"] += 1
        except Exception as exc:
            logger.error("Unexpected error reconciling %s: %s", auth, exc)

    return summary


async def resolve_payment_manually(
    authority: str,
    action: str,
    admin_user_id: str,
    admin_note: str,
) -> Dict[str, Any]:
    """
    Admin manual resolution for stuck/needs_refund payments.
    Refinement 3: Before allowing action='mark_failed', ALWAYS re-queries gateway inquiry.json
    and refuses with 409 if gateway says PAID, VERIFIED, IN_BANK, or inconclusive UNKNOWN.
    """
    note = (admin_note or "").strip()
    if not note:
        raise AppException(
            message="ثبت یادداشت توضیحی مدیر برای تعیین تکلیف تراکنش الزامی است.",
            code="ADMIN_NOTE_REQUIRED",
            status_code=400,
        )
    if action not in ("mark_failed", "mark_refunded", "dismiss_needs_refund"):
        raise AppException(
            message="عملیات انتخاب‌شده نامعتبر است.",
            code="INVALID_ADMIN_ACTION",
            status_code=400,
        )

    now = datetime.utcnow()
    async with async_session() as db:
        tx = (
            await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == authority))
        ).scalar_one_or_none()
        if not tx:
            raise AppException(message="تراکنش مورد نظر یافت نشد.", code="PAYMENT_NOT_FOUND", status_code=404)
        cur_status = tx.status
        cur_order_id = tx.order_id or ""
        cur_lease_exp = tx.lease_expires_at
        cur_needs_refund = bool(tx.needs_refund)

    if action == "mark_failed":
        if cur_status == "paid":
            raise AppException(
                message="امکان ناموفق کردن تراکنش پرداخت‌شده وجود ندارد.",
                code="CANNOT_FAIL_PAID_TRANSACTION",
                status_code=409,
            )
        if cur_status == "failed":
            raise AppException(
                message="این تراکنش پیش از این ناموفق ثبت شده است.",
                code="PAYMENT_ALREADY_FAILED",
                status_code=409,
            )
        if cur_status in ("initiating", "verifying") and (cur_lease_exp is None or cur_lease_exp > now):
            raise AppException(
                message="این تراکنش هم‌اکنون در حال پردازش است؛ پس از پایان مهلت تلاش کنید.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=409,
            )

        # Always re-query gateway LIVE before permitting manual failed transition!
        inq_res = await payment_gateway.inquire_payment(authority)
        inq_status = str(inq_res.get("status") or "UNKNOWN").upper()
        if inq_status in ("PAID", "VERIFIED"):
            raise AppException(
                message="استعلام لحظه‌ای نشان می‌دهد این تراکنش در درگاه پرداخت یا تأیید شده است؛ امکان ثبت وضعیت ناموفق وجود ندارد. لطفاً از عملیات تطبیق استفاده کنید.",
                code="CANNOT_FAIL_PAID_TRANSACTION",
                status_code=409,
            )
        if inq_status not in ("FAILED", "REVERSED"):
            raise AppException(
                message=f"وضعیت لحظه‌ای درگاه ({inq_status}) هنوز قطعی نشده است؛ امکان ثبت دستی وضعیت ناموفق وجود ندارد.",
                code="GATEWAY_STATUS_NOT_FINAL",
                status_code=409,
            )

        async with async_session() as db:
            res = await db.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.authority == authority,
                    PaymentTransaction.status == cur_status,
                    or_(
                        PaymentTransaction.lease_expires_at.is_(None),
                        PaymentTransaction.lease_expires_at <= now,
                    ),
                )
                .values(
                    status="failed",
                    gateway_status=inq_status,
                    resolved_by_admin_id=admin_user_id,
                    admin_note=note,
                    lease_token=None,
                    lease_expires_at=None,
                    next_reconcile_at=None,
                    paid_at=now,
                    updated_at=now,
                )
            )
            if res.rowcount != 1:
                await db.rollback()
                raise AppException(
                    message="وضعیت تراکنش هم‌زمان تغییر کرد؛ لطفاً دوباره بررسی فرمایید.",
                    code="PAYMENT_CONCURRENT_PROCESSING",
                    status_code=409,
                )
            if cur_order_id:
                from backend.app.services.coupon_service import coupon_service
                await coupon_service.release_coupon_reservation_tx(db, order_id=cur_order_id)
            await db.commit()
            updated = (
                await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == authority))
            ).scalar_one()
            return {"success": True, "action": action, "transaction": updated.to_dict()}

    # Refund flag actions
    if not cur_needs_refund and action == "mark_refunded":
        raise AppException(
            message="این تراکنش علامت نیاز به بازپرداخت ندارد.",
            code="REFUND_NOT_REQUIRED",
            status_code=400,
        )
    async with async_session() as db:
        res = await db.execute(
            update(PaymentTransaction)
            .where(PaymentTransaction.authority == authority, PaymentTransaction.status == "paid")
            .values(
                needs_refund=False,
                resolved_by_admin_id=admin_user_id,
                admin_note=note,
                updated_at=now,
            )
        )
        if res.rowcount != 1:
            await db.rollback()
            raise AppException(
                message="فقط تراکنش‌های پرداخت‌شده قابل تعیین تکلیف بازپرداخت هستند.",
                code="INVALID_PAYMENT_STATE",
                status_code=409,
            )
        if cur_order_id:
            target_order_status = "refunded" if action == "mark_refunded" else "paid"
            await db.execute(
                update(Order)
                .where(Order.id == cur_order_id, Order.status == "refund_required")
                .values(status=target_order_status)
            )
        await db.commit()
        updated = (
            await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == authority))
        ).scalar_one()
        return {"success": True, "action": action, "transaction": updated.to_dict()}
