"""
Banking Gateway and Shaparak Settlement API Endpoints with Zarinpal v4 Integration.
Implements a strict conditional state machine (initiating -> pending -> verifying -> paid | failed | needs_reconciliation)
with lease tokens so no DB transaction or lock is ever held across gateway HTTP calls.
"""
import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import and_, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_user
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException
from backend.app.core.queue import OutboxPublisher
import backend.app.core.worker  # noqa: F401 - ensure task handlers are registered
from backend.app.models.database import async_session, get_db
from backend.app.models.models import Course, Enrollment, Order, OrderItem, PaymentTransaction
from backend.app.schemas.payment import (
    PaymentInitRequest,
    PaymentInitResponse,
    PaymentVerifyRequest,
    PaymentVerifyResponse,
)
from backend.app.services.auth_service import auth_service
from backend.app.services.course_service import course_service
from backend.app.services.order_service import (
    canonical_course_id,
    expand_course_id_aliases,
    order_service,
)
from backend.app.services.payment_gateway_service import payment_gateway

logger = logging.getLogger("platform.payment")
router = APIRouter()

ACTIVE_PAYMENT_STATUSES = ("initiating", "pending", "verifying", "needs_reconciliation", "paid", "verified")
RECONCILE_INITIAL_BACKOFF_SECONDS = 30


def _validate_return_url(return_url: str) -> str:
    raw = (return_url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme.lower() in ("javascript", "data", "vbscript"):
        raise AppException(message="نشانی بازگشت پرداخت نامعتبر است.", code="INVALID_RETURN_URL", status_code=400)
    if settings.ENVIRONMENT == "production":
        if parsed.scheme.lower() != "https" or not parsed.netloc:
            raise AppException(
                message="نشانی بازگشت پرداخت در محیط عملیاتی باید با HTTPS باشد.",
                code="INVALID_RETURN_URL",
                status_code=400,
            )
        hostname = (parsed.hostname or "").lower()
        if hostname in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
            raise AppException(
                message="استفاده از نشانی محلی در محیط عملیاتی مجاز نیست.",
                code="FORBIDDEN_RETURN_URL",
                status_code=400,
            )
        allowed_hosts = {
            urlparse(o).netloc.lower()
            for o in settings.ALLOWED_ORIGINS
            if o and urlparse(o).scheme.lower() == "https"
        }
        if parsed.netloc.lower() not in allowed_hosts:
            raise AppException(message="دامنه نشانی بازگشت مجاز نیست.", code="FORBIDDEN_RETURN_URL", status_code=400)
    return raw


def _is_postgres(db: AsyncSession) -> bool:
    try:
        bind = db.get_bind()
        return bind is not None and bind.dialect.name == "postgresql"
    except Exception:
        return "postgresql" in str(settings.DATABASE_URL).lower()


async def _load_order_for_update(db: AsyncSession, order_id: str) -> Optional[Order]:
    """Loads Order (with items) using SELECT ... FOR UPDATE on PostgreSQL for short DB transactions only."""
    if not order_id:
        return None
    stmt = select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    if _is_postgres(db):
        stmt = stmt.with_for_update()
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


def _order_init_response_for_existing(authority: str, amount: int, order_id: str, return_url: str) -> dict:
    sep = "&" if "?" in return_url else "?"
    if amount <= 0:
        redirect_url = f"{return_url}{sep}Authority={authority}&Status=OK"
    else:
        redirect_url = payment_gateway.build_start_pay_url(authority, return_url)
    return {
        "payment_token": authority,
        "gateway_redirect_url": redirect_url,
        "order_id": order_id,
        "amount": amount,
    }


def _reconciling_response(
    amount: int,
    order_id: str,
    message: str,
    *,
    reference_id: str = "",
    card_mask: str = "",
    paid_at: Optional[datetime] = None,
) -> JSONResponse:
    ts = (paid_at or datetime.utcnow()).isoformat()
    payload = PaymentVerifyResponse(
        success=False,
        status="needs_reconciliation",
        reference_id=reference_id,
        amount=amount,
        order_id=order_id,
        card_mask=card_mask,
        paid_at=ts,
        message=message,
        needs_refund=False,
    )
    return JSONResponse(status_code=202, content=payload.model_dump())


async def _mark_tx_needs_reconciliation_safely(
    *,
    authority: str,
    lease_token: str,
    gateway_status: str,
    last_error: str,
    reference_id: Optional[str] = None,
    card_mask: Optional[str] = None,
) -> bool:
    """Uses a fresh isolated session so DB pool/session errors never leave a tx stuck in 'verifying'."""
    now = datetime.utcnow()
    next_at = now + timedelta(seconds=RECONCILE_INITIAL_BACKOFF_SECONDS)
    values: Dict[str, Any] = {
        "status": "needs_reconciliation",
        "gateway_status": gateway_status[:40],
        "last_error": str(last_error)[:1000],
        "next_reconcile_at": next_at,
        "lease_token": None,
        "lease_expires_at": None,
        "updated_at": now,
    }
    if reference_id:
        values["reference_id"] = reference_id[:100]
    if card_mask is not None and card_mask != "":
        values["card_mask"] = card_mask[:50]

    async with async_session() as rec_db:
        res = await rec_db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == authority,
                PaymentTransaction.status == "verifying",
                PaymentTransaction.lease_token == lease_token,
            )
            .values(**values)
        )
        await rec_db.commit()
        return res.rowcount == 1


async def _mark_tx_failed_conditional(
    db: AsyncSession,
    *,
    authority: str,
    expected_status: str,
    lease_token: str,
    gateway_status: str,
    last_error: str,
) -> bool:
    now = datetime.utcnow()
    res = await db.execute(
        update(PaymentTransaction)
        .where(
            PaymentTransaction.authority == authority,
            PaymentTransaction.status == expected_status,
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
            updated_at=now,
        )
    )
    if res.rowcount == 1:
        tx_order_id = (
            await db.execute(
                select(PaymentTransaction.order_id).where(PaymentTransaction.authority == authority)
            )
        ).scalar_one_or_none()
        if tx_order_id:
            from backend.app.services.coupon_service import coupon_service
            await coupon_service.release_coupon_reservation_tx(db, order_id=tx_order_id)
    await db.commit()
    return res.rowcount == 1


def _extract_order_course_ids(items) -> list:
    out = []
    for it in items or []:
        itype = str(getattr(it, "item_type", None) or (it.get("item_type") if isinstance(it, dict) else "")).lower()
        iid = str(getattr(it, "item_id", None) or (it.get("item_id") if isinstance(it, dict) else "")).strip()
        if iid and (itype == "course" or iid.startswith("course-")):
            out.append(iid)
    return out


async def _check_duplicate_course_before_init(
    db: AsyncSession,
    *,
    order_id: str,
    user_id: str,
    items,
) -> None:
    """
    Blocks paying for an already-owned course OR a course that already has an active
    payment transaction on a different order owned by the same user.
    Uses a short PostgreSQL advisory xact lock (auto-released on commit BEFORE gateway HTTP).
    """
    course_ids = _extract_order_course_ids(items)
    if not course_ids or not user_id:
        return

    canon_keys = sorted({canonical_course_id(cid) for cid in course_ids})
    if _is_postgres(db):
        for ck in canon_keys:
            await db.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:lk))"),
                {"lk": f"course_pay:{user_id}:{ck}"},
            )

    all_candidates = set()
    for cid in course_ids:
        all_candidates.update(expand_course_id_aliases(cid))

    # 1. Check existing active enrollment
    existing_enr = (
        await db.execute(
            select(Enrollment.course_id).where(
                Enrollment.user_id == user_id,
                Enrollment.course_id.in_(list(all_candidates)),
                Enrollment.status == "active",
            ).limit(1)
        )
    ).scalar_one_or_none()
    if existing_enr:
        raise AppException(
            message="شما پیش از این در این دوره ثبت‌نام کرده‌اید و نیازی به پرداخت مجدد نیست.",
            code="COURSE_ALREADY_OWNED",
            status_code=409,
        )

    # 2. Check OTHER orders owned by this user with active payment transactions for the same course
    other_res = await db.execute(
        select(PaymentTransaction.status, PaymentTransaction.order_id, OrderItem.item_id)
        .join(Order, Order.id == PaymentTransaction.order_id)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .where(
            Order.user_id == user_id,
            Order.id != order_id,
            OrderItem.item_id.in_(list(all_candidates)),
            PaymentTransaction.status.in_(ACTIVE_PAYMENT_STATUSES),
        )
        .limit(1)
    )
    conflict = other_res.first()
    if conflict:
        c_status = conflict[0]
        if c_status in ("paid", "verified"):
            raise AppException(
                message="این دوره در سفارش دیگری خریداری شده است و نیازی به پرداخت مجدد نیست.",
                code="COURSE_ALREADY_OWNED",
                status_code=409,
            )
        raise AppException(
            message="برای این دوره هم‌اکنون در سفارش دیگری یک پرداخت در حال انجام یا بررسی است. لطفاً تا پایان بررسی پرداخت مجدد انجام ندهید.",
            code="COURSE_PAYMENT_ALREADY_IN_PROGRESS",
            status_code=409,
        )


async def _process_order_paid_and_enroll(
    db: AsyncSession,
    order_id: str,
    tx_user_id: str,
    *,
    commit: bool = True,
    locked_order: Optional[Order] = None,
    paid_amount: Optional[int] = None,
    authority: Optional[str] = None,
) -> list:
    """
    Marks order paid (or 'refund_required' if a paid order duplicates an already-owned course),
    enrolls student in any newly purchased courses, and records outbox events atomically.
    Returns list of course_ids that were ALREADY actively owned before this settlement.
    """
    if not order_id:
        return []
    already_owned_courses = []
    try:
        order_obj = locked_order
        if order_obj is None:
            stmt = select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
            res = await db.execute(stmt)
            order_obj = res.scalar_one_or_none()
        if order_obj:
            if not order_obj.user_id and tx_user_id:
                order_obj.user_id = tx_user_id
            effective_user_id = order_obj.user_id or tx_user_id
            items_to_process = order_obj.items
            eff_amount = int(paid_amount if paid_amount is not None else (getattr(order_obj, "total_amount", 0) or 0))
        else:
            effective_user_id = tx_user_id
            mem_order = order_service.orders.get(order_id)
            items_to_process = mem_order.get("items", []) if mem_order else []
            eff_amount = int(paid_amount or 0)

        if effective_user_id and items_to_process:
            now = datetime.utcnow()
            for it in items_to_process:
                itype = str(
                    getattr(it, "item_type", None) or (it.get("item_type") if isinstance(it, dict) else "")
                ).lower()
                iid = str(getattr(it, "item_id", None) or (it.get("item_id") if isinstance(it, dict) else ""))
                if itype == "course" or iid.startswith("course-"):
                    candidates = list(expand_course_id_aliases(iid))
                    enr_chk = await db.execute(
                        select(Enrollment).where(
                            Enrollment.user_id == effective_user_id,
                            Enrollment.course_id.in_(candidates),
                            Enrollment.status == "active",
                        ).limit(1)
                    )
                    if enr_chk.scalar_one_or_none():
                        if eff_amount > 0:
                            already_owned_courses.append(iid)
                    else:
                        c_chk = await db.execute(select(Course).where(Course.id == iid))
                        if not c_chk.scalar_one_or_none():
                            try:
                                cat_c = course_service.get_course_by_id(iid)
                                ctitle = cat_c.get("title", iid)
                                cslug = cat_c.get("slug", iid)
                            except Exception:
                                ctitle = (
                                    getattr(it, "title", None)
                                    or (it.get("title") if isinstance(it, dict) else iid)
                                    or iid
                                )
                                cslug = iid
                            db_c = Course(
                                id=iid,
                                title_fa=ctitle,
                                slug=cslug,
                                author_name="حجت الاسلام دکتر زنجیرزن حسینی",
                                desc_fa="",
                                level="سطوح عالی و خارج",
                                is_published=True,
                            )
                            db.add(db_c)
                            await db.flush()

                        auto_enr = Enrollment(
                            id=f"enr-{uuid.uuid4().hex[:8]}",
                            user_id=effective_user_id,
                            course_id=iid,
                            status="active",
                            enrolled_at=now,
                        )
                        db.add(auto_enr)

        if order_obj:
            order_obj.status = "refund_required" if already_owned_courses else "paid"
            from backend.app.services.coupon_service import coupon_service
            await coupon_service.confirm_coupon_reservation_tx(
                db=db,
                order_id=order_id,
                coupon_code=getattr(order_obj, "coupon_code", None),
            )

        await OutboxPublisher.record_event(
            db=db,
            event_type="payment.refund_required" if already_owned_courses else "order.paid",
            aggregate_type="order",
            aggregate_id=order_id,
            payload={
                "order_id": order_id,
                "user_id": effective_user_id,
                "amount": eff_amount,
                "authority": authority,
                "duplicate_courses": already_owned_courses,
            },
            idempotency_key=(
                f"payment.refund_required:{order_id}" if already_owned_courses else f"order.paid:{order_id}"
            ),
        )
        if commit:
            await db.commit()
    except Exception as exc:
        if commit:
            await db.rollback()
        logger.error("Error processing order payment and enrollment for %s: %s", order_id, exc)
        raise exc

    if commit and order_id in order_service.orders:
        order_service.orders[order_id]["status"] = "refund_required" if already_owned_courses else "paid"
    return already_owned_courses


@router.post("/init", response_model=PaymentInitResponse, summary="Initiate real bank payment")
async def initiate_payment(
    req: PaymentInitRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Initiates a payment session WITHOUT holding any DB lock or transaction during the Zarinpal HTTP call.
    1) Short TX: validate order, claim 'initiating' row with lease_token, commit & release connection.
    2) Outside DB TX: call payment_gateway.request_payment().
    3) Short TX: conditionally promote initiating -> pending (verifying status + lease_token).
    """
    req.return_url = _validate_return_url(req.return_url)
    user_id = current_user["id"]
    user_phone = current_user.get("phone")
    user_role = current_user.get("role")
    now = datetime.utcnow()

    # --- Short TX 1: Validate order and reserve 'initiating' slot ---
    locked_order_obj = await _load_order_for_update(db, req.order_id)
    order = (
        locked_order_obj
        if locked_order_obj is not None
        else await order_service.get_order_by_id_tx(db, req.order_id)
    )
    if not order:
        try:
            order = order_service.get_order_by_id(req.order_id)
        except Exception:
            order = None

    if not order:
        raise AppException(
            message="سفارش مورد نظر جهت پرداخت یافت نشد.",
            code="ORDER_NOT_FOUND",
            status_code=404,
        )

    order_uid = order.get("user_id") if isinstance(order, dict) else getattr(order, "user_id", None)
    order_phone = (
        order.get("recipient_phone") if isinstance(order, dict) else getattr(order, "recipient_phone", None)
    )
    if not order_uid and user_id:
        norm_user_phone = auth_service.normalize_phone(user_phone or "")
        norm_order_phone = auth_service.normalize_phone(order_phone or "")
        if user_role != "admin" and not (
            norm_order_phone and norm_user_phone and norm_order_phone == norm_user_phone
        ):
            raise AppException(
                message="دسترسی غیرمجاز: شما مالک این سفارش مهمان نیستید.",
                code="ORDER_FORBIDDEN",
                status_code=403,
            )
        await db.execute(
            update(Order)
            .where(Order.id == req.order_id, Order.user_id.is_(None))
            .values(user_id=user_id)
        )
        await db.flush()
        if isinstance(order, dict):
            order["user_id"] = user_id
        elif locked_order_obj is not None:
            locked_order_obj.user_id = user_id
        order_uid = user_id

    if order_uid and user_role != "admin" and order_uid != user_id:
        raise AppException(
            message="دسترسی غیرمجاز: شما مالک این سفارش نیستید.",
            code="ORDER_FORBIDDEN",
            status_code=403,
        )

    order_status = order.get("status") if isinstance(order, dict) else getattr(order, "status", None)
    if order_status in ("paid", "completed", "refund_required"):
        raise AppException(
            message="این سفارش پیش از این پرداخت و تکمیل شده است.",
            code="ORDER_ALREADY_PAID",
            status_code=400,
        )

    raw_amount = order.get("total_amount", 0) if isinstance(order, dict) else getattr(order, "total_amount", 0)
    amount = int(raw_amount if raw_amount is not None else 0)
    if amount < 0:
        raise AppException(
            message="مبلغ سفارش نامعتبر است.",
            code="INVALID_ORDER_AMOUNT",
            status_code=400,
        )

    active_res = await db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.order_id == req.order_id,
            PaymentTransaction.status.in_(ACTIVE_PAYMENT_STATUSES),
        )
        .order_by(PaymentTransaction.created_at.desc())
        .limit(1)
    )
    active_tx = active_res.scalar_one_or_none()
    if active_tx:
        if active_tx.status in ("paid", "verified"):
            raise AppException(
                message="تراکنش پرداخت موفق برای این سفارش قبلاً ثبت شده است.",
                code="ORDER_ALREADY_PAID",
                status_code=400,
            )
        if active_tx.status == "needs_reconciliation":
            raise AppException(
                message="پرداخت قبلی این سفارش در حال بررسی با درگاه بانکی است. لطفاً پیش از پایان بررسی، پرداخت مجدد انجام ندهید.",
                code="PAYMENT_NEEDS_RECONCILIATION",
                status_code=409,
            )
        if active_tx.status == "verifying":
            raise AppException(
                message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )
        if active_tx.status == "initiating":
            if active_tx.lease_expires_at is None or active_tx.lease_expires_at > now:
                raise AppException(
                    message="درخواست اتصال به درگاه پرداخت برای این سفارش در حال انجام است. لطفاً لحظاتی دیگر تلاش فرمایید.",
                    code="PAYMENT_CONCURRENT_PROCESSING",
                    status_code=409,
                )
            # Expired initiating lease: conditionally mark failed before creating a new reservation
            exp_res = await db.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.authority == active_tx.authority,
                    PaymentTransaction.status == "initiating",
                    PaymentTransaction.lease_token == active_tx.lease_token,
                    PaymentTransaction.lease_expires_at <= now,
                )
                .values(
                    status="failed",
                    gateway_status="INIT_LEASE_EXPIRED",
                    last_error="مهلت ایجاد تراکنش پیش از دریافت پاسخ درگاه به پایان رسید.",
                    lease_token=None,
                    lease_expires_at=None,
                    updated_at=now,
                )
            )
            if exp_res.rowcount != 1:
                await db.rollback()
                raise AppException(
                    message="وضعیت تراکنش در حال تغییر است. لطفاً لحظاتی دیگر مجدداً تلاش فرمایید.",
                    code="PAYMENT_CONCURRENT_PROCESSING",
                    status_code=409,
                )
            await db.flush()
            from backend.app.services.coupon_service import coupon_service
            await coupon_service.release_coupon_reservation_tx(db, order_id=active_tx.order_id)
        elif active_tx.status == "pending":
            if int(active_tx.amount or 0) != amount:
                raise AppException(
                    message="تراکنش فعالی با مبلغ متفاوت برای این سفارش ثبت شده است.",
                    code="PAYMENT_AMOUNT_MISMATCH",
                    status_code=409,
                )
            existing_auth = active_tx.authority
            legacy_cutoff = now - timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS)
            is_expired = (
                (active_tx.expires_at is not None and active_tx.expires_at <= now)
                or (
                    active_tx.expires_at is None
                    and active_tx.created_at is not None
                    and active_tx.created_at <= legacy_cutoff
                )
            )
            if not is_expired:
                await db.commit()
                return _order_init_response_for_existing(existing_auth, amount, req.order_id, req.return_url)

            # Expired pending authority (including legacy rows where expires_at IS NULL):
            # inquire gateway BEFORE marking failed or issuing a new authority!
            inq_lease = uuid.uuid4().hex
            claim_exp = await db.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.authority == existing_auth,
                    PaymentTransaction.status == "pending",
                    or_(
                        PaymentTransaction.expires_at <= now,
                        and_(
                            PaymentTransaction.expires_at.is_(None),
                            PaymentTransaction.created_at.is_not(None),
                            PaymentTransaction.created_at <= legacy_cutoff,
                        ),
                    ),
                )
                .values(
                    status="verifying",
                    lease_token=inq_lease,
                    lease_expires_at=now + timedelta(seconds=settings.PAYMENT_VERIFY_LEASE_SECONDS),
                    updated_at=now,
                )
            )
            if claim_exp.rowcount != 1:
                await db.rollback()
                raise AppException(
                    message="وضعیت تراکنش قبلی در حال استعلام است. لطفاً لحظاتی دیگر تلاش فرمایید.",
                    code="PAYMENT_CONCURRENT_PROCESSING",
                    status_code=409,
                )
            await db.commit()  # release lock before inquiry HTTP!

            inq_res = await payment_gateway.inquire_payment(existing_auth)
            inq_status = str(inq_res.get("status") or "UNKNOWN").upper()
            if inq_status in ("FAILED", "REVERSED"):
                await _mark_tx_failed_conditional(
                    db,
                    authority=existing_auth,
                    expected_status="verifying",
                    lease_token=inq_lease,
                    gateway_status=inq_status,
                    last_error=str(inq_res.get("message") or "تراکنش منقضی‌شده توسط درگاه ناموفق اعلام شد."),
                )
                # Fall through to create a fresh 'initiating' reservation and new authority
            elif inq_status in ("PAID", "VERIFIED"):
                try:
                    ver_res = await payment_gateway.verify_payment(existing_auth, amount)
                except Exception as exc:
                    await _mark_tx_needs_reconciliation_safely(
                        authority=existing_auth,
                        lease_token=inq_lease,
                        gateway_status=f"EXP_INQ_{inq_status}_ERR",
                        last_error=str(exc),
                    )
                    raise AppException(
                        message="تراکنش قبلی در درگاه پرداخت شده و در حال تطبیق نهایی است. لطفاً مجدداً پرداخت نکنید.",
                        code="PAYMENT_NEEDS_RECONCILIATION",
                        status_code=409,
                    )
                if ver_res.get("outcome") == "paid" and str(ver_res.get("reference_id") or "").strip():
                    ref_id_old = str(ver_res["reference_id"]).strip()
                    card_old = str(ver_res.get("card_mask") or "").strip()[:50]
                    paid_now = datetime.utcnow()
                    try:
                        settled_ord = await _load_order_for_update(db, req.order_id)
                        upd_old = await db.execute(
                            update(PaymentTransaction)
                            .where(
                                PaymentTransaction.authority == existing_auth,
                                PaymentTransaction.status == "verifying",
                                PaymentTransaction.lease_token == inq_lease,
                            )
                            .values(
                                status="paid",
                                reference_id=ref_id_old,
                                card_mask=card_old,
                                paid_at=paid_now,
                                gateway_status="VERIFIED",
                                lease_token=None,
                                lease_expires_at=None,
                                updated_at=paid_now,
                            )
                        )
                        if upd_old.rowcount == 1:
                            await _process_order_paid_and_enroll(
                                db, req.order_id, user_id, commit=False, locked_order=settled_ord
                            )
                            await db.commit()
                    except Exception as exc:
                        await db.rollback()
                        await _mark_tx_needs_reconciliation_safely(
                            authority=existing_auth,
                            lease_token=inq_lease,
                            gateway_status="EXP_SETTLEMENT_ERROR",
                            last_error=str(exc),
                            reference_id=ref_id_old,
                            card_mask=card_old,
                        )
                        raise AppException(
                            message="تراکنش قبلی تأیید شده و ثبت نهایی آن در حال بررسی است. لطفاً مجدداً پرداخت نکنید.",
                            code="PAYMENT_NEEDS_RECONCILIATION",
                            status_code=409,
                        )
                    raise AppException(
                        message="تراکنش قبلی این سفارش با موفقیت پرداخت و تأیید شده است.",
                        code="ORDER_ALREADY_PAID",
                        status_code=400,
                    )
                await _mark_tx_needs_reconciliation_safely(
                    authority=existing_auth,
                    lease_token=inq_lease,
                    gateway_status=str(ver_res.get("gateway_status") or f"EXP_INQ_{inq_status}"),
                    last_error=str(ver_res.get("message") or "تأیید تراکنش قبلی غیرقطعی بود."),
                )
                raise AppException(
                    message="تراکنش قبلی در حال بررسی با درگاه بانکی است. لطفاً پرداخت مجدد انجام ندهید.",
                    code="PAYMENT_NEEDS_RECONCILIATION",
                    status_code=409,
                )
            else:
                await _mark_tx_needs_reconciliation_safely(
                    authority=existing_auth,
                    lease_token=inq_lease,
                    gateway_status=inq_status,
                    last_error=str(inq_res.get("message") or "وضعیت تراکنش منقضی‌شده نامشخص است."),
                )
                raise AppException(
                    message="وضعیت تراکنش قبلی این سفارش در حال بررسی با درگاه بانکی است. لطفاً پرداخت مجدد انجام ندهید.",
                    code="PAYMENT_NEEDS_RECONCILIATION",
                    status_code=409,
                )

    # Prevent paying for an already-owned course or a course with an active payment on another order
    order_items_for_chk = order.get("items", []) if isinstance(order, dict) else getattr(order, "items", [])
    await _check_duplicate_course_before_init(
        db,
        order_id=req.order_id,
        user_id=user_id,
        items=order_items_for_chk,
    )

    # Free orders settle locally with zero external HTTP calls (must also reserve/enforce coupon cap atomically!)
    if amount == 0:
        from backend.app.services.coupon_service import coupon_service

        order_coupon = getattr(locked_order_obj, "coupon_code", None) if locked_order_obj else None
        if order_coupon:
            await coupon_service.reserve_coupon_for_init_tx(
                db,
                order_id=req.order_id,
                coupon_code=order_coupon,
                user_id=user_id,
                expires_at=now + timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS),
            )
        token = f"FREE-AUTH-{uuid.uuid4().hex[:12]}"
        db_tx = PaymentTransaction(
            authority=token,
            order_id=req.order_id,
            user_id=user_id,
            gateway=req.gateway,
            amount=0,
            return_url=req.return_url,
            status="pending",
            reference_id=None,
            card_mask="رایگان (بدون تراکنش بانکی)",
            expires_at=now + timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS),
            created_at=now,
            updated_at=now,
            paid_at=None,
        )
        db.add(db_tx)
        try:
            await db.flush()
            await _process_order_paid_and_enroll(
                db, req.order_id, user_id, commit=False, locked_order=locked_order_obj
            )
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return await _handle_init_integrity_conflict(db, req, amount)

        if req.order_id in order_service.orders:
            order_service.orders[req.order_id]["status"] = "paid"

        sep = "&" if "?" in req.return_url else "?"
        return {
            "payment_token": token,
            "gateway_redirect_url": f"{req.return_url}{sep}Authority={token}&Status=OK",
            "order_id": req.order_id,
            "amount": 0,
        }

    # Paid order: reserve coupon capacity + 'initiating' row and COMMIT BEFORE gateway HTTP
    from backend.app.services.coupon_service import coupon_service

    init_authority = f"INIT-{uuid.uuid4().hex}"
    init_lease_token = uuid.uuid4().hex
    init_lease_expires = now + timedelta(seconds=settings.PAYMENT_INIT_LEASE_SECONDS)
    order_coupon = getattr(locked_order_obj, "coupon_code", None) if locked_order_obj else None
    if order_coupon:
        await coupon_service.reserve_coupon_for_init_tx(
            db,
            order_id=req.order_id,
            coupon_code=order_coupon,
            user_id=user_id,
            expires_at=now + timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS),
            authority=init_authority,
        )
    init_tx = PaymentTransaction(
        authority=init_authority,
        order_id=req.order_id,
        user_id=user_id,
        gateway=req.gateway,
        amount=amount,
        return_url=req.return_url,
        status="initiating",
        lease_token=init_lease_token,
        lease_expires_at=init_lease_expires,
        created_at=now,
        updated_at=now,
    )
    db.add(init_tx)
    try:
        await db.commit()  # <-- releases DB lock & returns connection to pool BEFORE gateway HTTP!
    except IntegrityError:
        await db.rollback()
        return await _handle_init_integrity_conflict(db, req, amount)

    # --- Outside any DB transaction: call payment gateway HTTP ---
    try:
        res = await payment_gateway.request_payment(
            amount_tomans=amount,
            callback_url=req.return_url,
            description=f"پرداخت سفارش پستی و آموزشی حیات (فاکتور: {req.order_id})",
            mobile=user_phone,
            order_id=req.order_id,
        )
    except Exception as exc:
        await _mark_tx_failed_conditional(
            db,
            authority=init_authority,
            expected_status="initiating",
            lease_token=init_lease_token,
            gateway_status="INIT_FAILED",
            last_error=str(exc),
        )
        raise

    real_authority = str(res["payment_token"]).strip()
    redirect_url = str(res["gateway_redirect_url"])
    promo_now = datetime.utcnow()
    expires_at = promo_now + timedelta(seconds=settings.PAYMENT_AUTHORITY_TTL_SECONDS)

    # --- Short TX 2: conditionally promote initiating -> pending (only if we still hold the lease!) ---
    try:
        promo_res = await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == init_authority,
                PaymentTransaction.status == "initiating",
                PaymentTransaction.lease_token == init_lease_token,
            )
            .values(
                authority=real_authority,
                status="pending",
                expires_at=expires_at,
                lease_token=None,
                lease_expires_at=None,
                updated_at=promo_now,
            )
        )
        if promo_res.rowcount != 1:
            await db.rollback()
            logger.critical(
                "Late request.json response arrived after initiating lease was lost; "
                "refusing to promote order=%s init=%s abandoned_authority=%s",
                req.order_id,
                init_authority,
                real_authority,
            )
            raise AppException(
                message="مهلت اتصال به درگاه پرداخت به پایان رسید. لطفاً مجدداً اقدام فرمایید.",
                code="PAYMENT_LEASE_LOST",
                status_code=409,
            )
        if order_coupon:
            await coupon_service.attach_authority_tx(
                db, order_id=req.order_id, authority=real_authority
            )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        await _mark_tx_failed_conditional(
            db,
            authority=init_authority,
            expected_status="initiating",
            lease_token=init_lease_token,
            gateway_status="DUPLICATE_AUTHORITY",
            last_error="شناسه پرداخت تکراری از درگاه دریافت شد.",
        )
        raise AppException(
            message="تراکنش فعالی برای این سفارش ثبت شده است.",
            code="PAYMENT_ALREADY_ACTIVE",
            status_code=409,
        )

    return {
        "payment_token": real_authority,
        "gateway_redirect_url": redirect_url,
        "order_id": req.order_id,
        "amount": amount,
    }


async def _handle_init_integrity_conflict(db: AsyncSession, req: PaymentInitRequest, amount: int) -> dict:
    winner_res = await db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.order_id == req.order_id,
            PaymentTransaction.status.in_(ACTIVE_PAYMENT_STATUSES),
        )
        .order_by(PaymentTransaction.created_at.desc())
        .limit(1)
    )
    winner = winner_res.scalar_one_or_none()
    if winner:
        if winner.status in ("paid", "verified"):
            raise AppException(
                message="تراکنش پرداخت موفق برای این سفارش قبلاً ثبت شده است.",
                code="ORDER_ALREADY_PAID",
                status_code=400,
            )
        if winner.status == "needs_reconciliation":
            raise AppException(
                message="پرداخت قبلی این سفارش در حال بررسی با درگاه بانکی است. لطفاً پرداخت مجدد انجام ندهید.",
                code="PAYMENT_NEEDS_RECONCILIATION",
                status_code=409,
            )
        if winner.status in ("verifying", "initiating"):
            raise AppException(
                message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400 if winner.status == "verifying" else 409,
            )
        if winner.status == "pending" and int(winner.amount or 0) == amount:
            return _order_init_response_for_existing(winner.authority, amount, req.order_id, req.return_url)
    raise AppException(
        message="تراکنش فعالی برای این سفارش ثبت شده است.",
        code="PAYMENT_ALREADY_ACTIVE",
        status_code=409,
    )


@router.post("/verify", response_model=PaymentVerifyResponse, summary="Verify bank transaction")
async def verify_payment(
    req: PaymentVerifyRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Verifies bank callback authority with Zarinpal v4 using conditional lease_token transitions.
    Never holds DB locks across gateway HTTP calls and never leaves a transaction stuck in 'verifying'.
    """
    now = datetime.utcnow()

    # 1. Fetch transaction from DB (Single Source of Truth)
    tx_res = await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == req.authority))
    db_tx = tx_res.scalar_one_or_none()
    if not db_tx:
        raise AppException(
            message="شناسه پرداخت (Authority) یافت نشد.",
            code="PAYMENT_NOT_FOUND",
            status_code=400,
        )

    # 2. Authorization check (blocks non-admin access to orphan user_id=None transactions)
    if current_user.get("role") != "admin" and (not db_tx.user_id or db_tx.user_id != current_user.get("id")):
        raise AppException(
            message="دسترسی غیرمجاز: شما مالک این تراکنش پرداخت نیستید.",
            code="PAYMENT_FORBIDDEN",
            status_code=403,
        )

    # 3. Check tracking code uniqueness in DB
    if req.tracking_code:
        trk_res = await db.execute(
            select(PaymentTransaction.authority).where(
                PaymentTransaction.tracking_code == req.tracking_code,
                PaymentTransaction.authority != req.authority,
            )
        )
        if trk_res.scalar_one_or_none():
            raise AppException(
                message="کد پیگیری ارائه شده قبلاً ثبت شده است.",
                code="DUPLICATE_TRACKING_CODE",
                status_code=400,
            )

    # 4. Reject terminal or actively leased states
    if db_tx.status == "paid":
        raise AppException(
            message="این تراکنش قبلاً تایید شده است و امکان استفاده مجدد از آن وجود ندارد.",
            code="PAYMENT_REPLAY_ATTACK",
            status_code=400,
        )
    if db_tx.status == "failed":
        raise AppException(
            message="این تراکنش قبلاً ناموفق ثبت شده است و امکان تغییر وضعیت یا استفاده مجدد از آن وجود ندارد.",
            code="PAYMENT_ALREADY_FAILED",
            status_code=400,
        )
    if db_tx.status == "initiating":
        raise AppException(
            message="این تراکنش هنوز در مرحله ایجاد است.",
            code="INVALID_PAYMENT_STATE",
            status_code=400,
        )
    if db_tx.status == "verifying":
        if db_tx.lease_expires_at is None or db_tx.lease_expires_at > now:
            raise AppException(
                message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )

    is_success = str(req.status).strip().upper() == "OK"
    tx_amount = int(db_tx.amount or 0)
    tx_order_id = db_tx.order_id or ""
    tx_user_id = db_tx.user_id or current_user["id"]
    prev_status = db_tx.status
    is_free_auth = tx_amount == 0 or str(req.authority).startswith("FREE-AUTH-")

    # Validate order invariants in short TX, then commit & release BEFORE any gateway HTTP
    locked_order_obj = await _load_order_for_update(db, tx_order_id) if tx_order_id else None

    if not is_success and is_free_auth:
        paid_dt_fail = datetime.utcnow()
        stmt_atomic_fail = (
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == req.authority,
                PaymentTransaction.status == "pending",
            )
            .values(
                status="failed",
                paid_at=paid_dt_fail,
                card_mask="",
                gateway_status="CLIENT_NOK",
                updated_at=paid_dt_fail,
            )
        )
        fail_res = await db.execute(stmt_atomic_fail)
        if fail_res.rowcount != 1:
            await db.rollback()
            raise AppException(
                message="این تراکنش در وضعیت قابل لغو قرار ندارد.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )
        if tx_order_id:
            from backend.app.services.coupon_service import coupon_service
            await coupon_service.release_coupon_reservation_tx(db, order_id=tx_order_id)
        await db.commit()
        return {
            "success": False,
            "status": "failed",
            "reference_id": "",
            "amount": tx_amount,
            "order_id": tx_order_id,
            "card_mask": "",
            "paid_at": paid_dt_fail.isoformat(),
        }

    # Cross-authority protection & amount integrity check
    if tx_order_id:
        other_paid_res = await db.execute(
            select(PaymentTransaction.authority).where(
                PaymentTransaction.order_id == tx_order_id,
                PaymentTransaction.authority != req.authority,
                PaymentTransaction.status.in_(["paid", "verified"]),
            )
        )
        if other_paid_res.scalar_one_or_none():
            raise AppException(
                message="برای این سفارش پیش از این تراکنش موفق دیگری ثبت شده است.",
                code="ORDER_ALREADY_PAID",
                status_code=400,
            )
        if not is_free_auth and locked_order_obj is not None:
            if locked_order_obj.status in ("paid", "completed", "refund_required"):
                raise AppException(
                    message="این سفارش پیش از این پرداخت و تکمیل شده است.",
                    code="ORDER_ALREADY_PAID",
                    status_code=400,
                )
            if int(locked_order_obj.total_amount or 0) != tx_amount:
                raise AppException(
                    message="مبلغ تراکنش با مبلغ سفارش همخوانی ندارد.",
                    code="PAYMENT_AMOUNT_MISMATCH",
                    status_code=400,
                )

    # Atomic conditional claim -> 'verifying' with fresh lease_token
    verify_lease_token = uuid.uuid4().hex
    lease_expires = now + timedelta(seconds=settings.PAYMENT_VERIFY_LEASE_SECONDS)
    claim_where = [PaymentTransaction.authority == req.authority]
    if prev_status == "pending":
        claim_where.append(PaymentTransaction.status == "pending")
    elif prev_status == "needs_reconciliation":
        claim_where.append(PaymentTransaction.status == "needs_reconciliation")
    else:
        # Expired verifying lease takeover
        claim_where.append(PaymentTransaction.status == "verifying")
        claim_where.append(PaymentTransaction.lease_expires_at <= now)

    try:
        atomic_res = await db.execute(
            update(PaymentTransaction)
            .where(*claim_where)
            .values(
                status="verifying",
                lease_token=verify_lease_token,
                lease_expires_at=lease_expires,
                tracking_code=req.tracking_code if req.tracking_code else PaymentTransaction.tracking_code,
                updated_at=now,
            )
        )
        if atomic_res.rowcount != 1:
            await db.rollback()
            return await _raise_for_failed_claim(db, req.authority)
        await db.commit()  # <-- releases DB lock & connection BEFORE gateway HTTP!
    except IntegrityError:
        await db.rollback()
        raise AppException(
            message="کد پیگیری ارائه شده قبلاً ثبت شده است.",
            code="DUPLICATE_TRACKING_CODE",
            status_code=400,
        )

    # 5. Verify with banking gateway (outside DB transaction!)
    if is_free_auth:
        verify_res = {
            "success": True,
            "outcome": "paid",
            "gateway_status": "VERIFIED",
            "reference_id": f"FREE-{uuid.uuid4().hex[:8]}",
            "amount": 0,
            "card_mask": "رایگان (بدون تراکنش بانکی)",
        }
    elif not is_success:
        # Client-reported Status=NOK is NOT definitive: always inquire gateway first!
        inq_res = await payment_gateway.inquire_payment(req.authority)
        inq_status = str(inq_res.get("status") or "UNKNOWN").upper()
        if inq_status in ("PAID", "VERIFIED"):
            try:
                verify_res = await payment_gateway.verify_payment(
                    authority=req.authority,
                    amount_tomans=tx_amount,
                )
            except Exception as exc:
                logger.warning("Gateway verify failed after NOK->%s for %s: %s", inq_status, req.authority, exc)
                await _mark_tx_needs_reconciliation_safely(
                    authority=req.authority,
                    lease_token=verify_lease_token,
                    gateway_status=f"INQ_{inq_status}_VERIFY_ERR",
                    last_error=str(exc),
                )
                return _reconciling_response(
                    tx_amount,
                    tx_order_id,
                    "تراکنش شما در درگاه پرداخت شده و در حال تطبیق نهایی است. لطفاً مجدداً پرداخت نکنید.",
                )
        elif inq_status in ("FAILED", "REVERSED"):
            paid_dt_fail = datetime.utcnow()
            await _mark_tx_failed_conditional(
                db,
                authority=req.authority,
                expected_status="verifying",
                lease_token=verify_lease_token,
                gateway_status=inq_status,
                last_error=str(inq_res.get("message") or "تراکنش توسط درگاه ناموفق اعلام شد."),
            )
            return {
                "success": False,
                "status": "failed",
                "reference_id": "",
                "amount": tx_amount,
                "order_id": tx_order_id,
                "card_mask": "",
                "paid_at": paid_dt_fail.isoformat(),
                "message": "تراکنش بانکی توسط درگاه ناموفق اعلام شد.",
            }
        else:
            await _mark_tx_needs_reconciliation_safely(
                authority=req.authority,
                lease_token=verify_lease_token,
                gateway_status=inq_status,
                last_error=str(inq_res.get("message") or "استعلام پس از بازگشت از بانک غیرقطعی بود."),
            )
            return _reconciling_response(
                tx_amount,
                tx_order_id,
                "وضعیت تراکنش شما هنوز توسط درگاه بانکی قطعی نشده و در حال بررسی است. لطفاً پرداخت مجدد انجام ندهید.",
            )
    else:
        try:
            verify_res = await payment_gateway.verify_payment(
                authority=req.authority,
                amount_tomans=tx_amount,
            )
        except Exception as exc:
            logger.warning("Payment gateway inconclusive/network error for %s: %s", req.authority, exc)
            await _mark_tx_needs_reconciliation_safely(
                authority=req.authority,
                lease_token=verify_lease_token,
                gateway_status="GATEWAY_ERROR",
                last_error=str(exc),
            )
            return _reconciling_response(
                tx_amount,
                tx_order_id,
                "وضعیت تراکنش در حال بررسی با درگاه بانکی است. لطفاً پرداخت مجدد انجام ندهید.",
            )

    outcome = str(verify_res.get("outcome") or ("paid" if verify_res.get("success") else "failed"))
    if outcome == "needs_reconciliation":
        await _mark_tx_needs_reconciliation_safely(
            authority=req.authority,
            lease_token=verify_lease_token,
            gateway_status=str(verify_res.get("gateway_status") or "INCONCLUSIVE"),
            last_error=str(verify_res.get("message") or "پاسخ درگاه غیرقطعی بود."),
        )
        return _reconciling_response(
            tx_amount,
            tx_order_id,
            "وضعیت تراکنش در حال بررسی با درگاه بانکی است. لطفاً پیش از پایان بررسی، پرداخت مجدد انجام ندهید.",
        )

    if not verify_res.get("success", False):
        paid_dt_fail = datetime.utcnow()
        await _mark_tx_failed_conditional(
            db,
            authority=req.authority,
            expected_status="verifying",
            lease_token=verify_lease_token,
            gateway_status=str(verify_res.get("gateway_status") or "FAILED"),
            last_error=str(verify_res.get("message") or "تراکنش توسط بانک تأیید نشد."),
        )
        return {
            "success": False,
            "status": "failed",
            "reference_id": "",
            "amount": tx_amount,
            "order_id": tx_order_id,
            "card_mask": "",
            "paid_at": paid_dt_fail.isoformat(),
            "message": verify_res.get("message"),
        }

    verified_amount = verify_res.get("amount")
    ref_id = str(verify_res.get("reference_id") or "").strip()
    card_mask = str(verify_res.get("card_mask") or "").strip()[:50]

    if not ref_id:
        await _mark_tx_needs_reconciliation_safely(
            authority=req.authority,
            lease_token=verify_lease_token,
            gateway_status="MISSING_REF_ID",
            last_error="پاسخ درگاه بانکی فاقد کد مرجع (ref_id) معتبر است.",
            card_mask=card_mask,
        )
        return _reconciling_response(
            tx_amount,
            tx_order_id,
            "کد مرجع بانکی هنوز دریافت نشده است. تراکنش در حال بررسی است؛ لطفاً مجدداً پرداخت نکنید.",
            card_mask=card_mask,
        )

    if verified_amount is not None and int(verified_amount) != tx_amount:
        # Money may already have been captured: route to needs_reconciliation, NOT failed!
        await _mark_tx_needs_reconciliation_safely(
            authority=req.authority,
            lease_token=verify_lease_token,
            gateway_status="AMOUNT_MISMATCH",
            last_error=f"مبلغ درگاه ({verified_amount}) با مبلغ تراکنش ({tx_amount}) مطابقت ندارد.",
            reference_id=ref_id,
            card_mask=card_mask,
        )
        raise AppException(
            message="مبلغ تأییدشده توسط درگاه بانکی با مبلغ سفارش مطابقت ندارد. تراکنش برای بررسی ثبت شد.",
            code="PAYMENT_AMOUNT_MISMATCH",
            status_code=400,
        )

    # 6. Short settlement transaction: re-lock Order, guard lease_token, commit atomically
    paid_dt = datetime.utcnow()
    try:
        settled_order = await _load_order_for_update(db, tx_order_id) if tx_order_id else None
        if tx_order_id:
            other_paid_chk = await db.execute(
                select(PaymentTransaction.authority).where(
                    PaymentTransaction.order_id == tx_order_id,
                    PaymentTransaction.authority != req.authority,
                    PaymentTransaction.status.in_(["paid", "verified"]),
                )
            )
            if other_paid_chk.scalar_one_or_none():
                await db.rollback()
                await _mark_tx_needs_reconciliation_safely(
                    authority=req.authority,
                    lease_token=verify_lease_token,
                    gateway_status="DUPLICATE_ORDER_PAID",
                    last_error="برای این سفارش تراکنش موفق دیگری ثبت شده است.",
                    reference_id=ref_id,
                    card_mask=card_mask,
                )
                raise AppException(
                    message="برای این سفارش پیش از این تراکنش موفق دیگری ثبت شده است.",
                    code="ORDER_ALREADY_PAID",
                    status_code=400,
                )
            if not is_free_auth and settled_order is not None:
                if settled_order.status in ("paid", "completed", "refund_required"):
                    await db.rollback()
                    await _mark_tx_needs_reconciliation_safely(
                        authority=req.authority,
                        lease_token=verify_lease_token,
                        gateway_status="ORDER_ALREADY_PAID",
                        last_error="سفارش پیش از تسویه پرداخت شده بود.",
                        reference_id=ref_id,
                        card_mask=card_mask,
                    )
                    raise AppException(
                        message="این سفارش پیش از این پرداخت و تکمیل شده است.",
                        code="ORDER_ALREADY_PAID",
                        status_code=400,
                    )
                if int(settled_order.total_amount or 0) != tx_amount:
                    await db.rollback()
                    await _mark_tx_needs_reconciliation_safely(
                        authority=req.authority,
                        lease_token=verify_lease_token,
                        gateway_status="ORDER_AMOUNT_MISMATCH",
                        last_error="مبلغ سفارش پیش از تسویه تغییر کرده است.",
                        reference_id=ref_id,
                        card_mask=card_mask,
                    )
                    raise AppException(
                        message="مبلغ تراکنش با مبلغ سفارش همخوانی ندارد.",
                        code="PAYMENT_AMOUNT_MISMATCH",
                        status_code=400,
                    )

        upd_values: Dict[str, Any] = {
            "status": "paid",
            "paid_at": paid_dt,
            "reference_id": ref_id,
            "card_mask": card_mask,
            "gateway_status": "VERIFIED",
            "last_error": None,
            "lease_token": None,
            "lease_expires_at": None,
            "updated_at": paid_dt,
        }
        if req.tracking_code:
            upd_values["tracking_code"] = req.tracking_code

        upd_res = await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == req.authority,
                PaymentTransaction.status == "verifying",
                PaymentTransaction.lease_token == verify_lease_token,
            )
            .values(**upd_values)
        )
        if upd_res.rowcount != 1:
            await db.rollback()
            raise AppException(
                message="این تراکنش پیش از این تعیین وضعیت شده است.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )
        dup_courses = await _process_order_paid_and_enroll(
            db,
            tx_order_id,
            tx_user_id,
            commit=False,
            locked_order=settled_order,
            paid_amount=tx_amount,
            authority=req.authority,
        )
        needs_refund = bool(dup_courses and tx_amount > 0)
        if needs_refund:
            reason = f"DUPLICATE_COURSE_PURCHASE:{','.join(sorted(dup_courses))}"
            await db.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == req.authority)
                .values(needs_refund=True, refund_reason=reason)
            )
        await db.commit()
    except AppException:
        raise
    except IntegrityError:
        await db.rollback()
        await _mark_tx_needs_reconciliation_safely(
            authority=req.authority,
            lease_token=verify_lease_token,
            gateway_status="SETTLEMENT_CONFLICT",
            last_error="برخورد یکتایی هنگام تسویه نهایی تراکنش.",
            reference_id=ref_id,
            card_mask=card_mask,
        )
        raise AppException(
            message="این تراکنش یا کد پیگیری پیش از این ثبت شده است.",
            code="PAYMENT_CONFLICT",
            status_code=409,
        )
    except Exception as exc:
        await db.rollback()
        logger.error("Settlement DB error after gateway verify for %s: %s", req.authority, exc)
        await _mark_tx_needs_reconciliation_safely(
            authority=req.authority,
            lease_token=verify_lease_token,
            gateway_status="VERIFIED_SETTLEMENT_ERROR",
            last_error=str(exc),
            reference_id=ref_id,
            card_mask=card_mask,
        )
        return _reconciling_response(
            tx_amount,
            tx_order_id,
            "تأیید پرداخت از درگاه دریافت شد و ثبت نهایی سفارش در حال بررسی است. لطفاً مجدداً پرداخت نکنید.",
            reference_id=ref_id,
            card_mask=card_mask,
            paid_at=paid_dt,
        )

    if needs_refund:
        from backend.app.services.payment_reconciliation import create_admin_payment_alert

        await create_admin_payment_alert(
            authority=req.authority,
            order_id=tx_order_id,
            title="هشدار پرداخت تکراری نیازمند بازپرداخت",
            message=(
                f"سفارش {tx_order_id} (شناسه {req.authority}) برای دورهٔ تملک‌شده "
                f"({', '.join(sorted(dup_courses))}) پرداخت شد و باید بازپرداخت شود."
            ),
            event_key=f"payment.refund_alert:{req.authority}",
            event_type="payment.refund_alert",
        )

    if tx_order_id in order_service.orders:
        order_service.orders[tx_order_id]["status"] = "refund_required" if needs_refund else "paid"

    return {
        "success": True,
        "status": "paid",
        "reference_id": ref_id,
        "amount": tx_amount,
        "order_id": tx_order_id,
        "card_mask": card_mask,
        "paid_at": paid_dt.isoformat(),
        "needs_refund": needs_refund,
        "message": (
            "این پرداخت ثبت شد و به دلیل تکراری‌بودن خرید دوره برای بررسی و بازپرداخت در صف مدیریت قرار گرفت."
            if needs_refund
            else None
        ),
    }


async def _raise_for_failed_claim(db: AsyncSession, authority: str):
    latest_tx = (
        await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == authority))
    ).scalar_one_or_none()
    if not latest_tx:
        raise AppException(
            message="شناسه پرداخت (Authority) یافت نشد.",
            code="PAYMENT_NOT_FOUND",
            status_code=400,
        )
    if latest_tx.status == "paid":
        raise AppException(
            message="این تراکنش قبلاً تایید شده است و امکان استفاده مجدد از آن وجود ندارد.",
            code="PAYMENT_REPLAY_ATTACK",
            status_code=400,
        )
    if latest_tx.status == "failed":
        raise AppException(
            message="این تراکنش قبلاً ناموفق ثبت شده است و امکان تغییر وضعیت یا استفاده مجدد از آن وجود ندارد.",
            code="PAYMENT_ALREADY_FAILED",
            status_code=400,
        )
    if latest_tx.status == "verifying":
        raise AppException(
            message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
            code="PAYMENT_CONCURRENT_PROCESSING",
            status_code=400,
        )
    raise AppException(
        message="این تراکنش در وضعیت قابل پردازش قرار ندارد.",
        code="INVALID_PAYMENT_STATE",
        status_code=400,
    )
