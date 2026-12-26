"""
Banking Gateway and Shaparak Settlement API Endpoints with Zarinpal Integration.
Complies with BACKEND_SYSTEM_DESIGN.md (Reliability Engine & Financial Security).
"""
import uuid
import random
import logging
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.schemas.payment import (
    PaymentInitRequest,
    PaymentInitResponse,
    PaymentVerifyRequest,
    PaymentVerifyResponse,
)
from backend.app.services.payment_gateway_service import payment_gateway
from backend.app.services.order_service import order_service
from backend.app.services.course_service import course_service
from backend.app.services.auth_service import auth_service
from backend.app.models.models import Order, Enrollment, Course, PaymentTransaction
from backend.app.models.database import get_db
from backend.app.core.exceptions import AppException
from backend.app.core.queue import OutboxPublisher
import backend.app.core.worker  # noqa: F401 - ensure task handlers are registered
from urllib.parse import urlparse
from backend.app.core.config import settings
from backend.app.api.deps import get_current_user

logger = logging.getLogger("platform.payment")
router = APIRouter()


def _validate_return_url(return_url: str) -> str:
    raw = (return_url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme.lower() in ("javascript", "data", "vbscript"):
        raise AppException(message="نشانی بازگشت پرداخت نامعتبر است.", code="INVALID_RETURN_URL", status_code=400)
    if settings.ENVIRONMENT == "production":
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise AppException(message="نشانی بازگشت پرداخت نامعتبر است.", code="INVALID_RETURN_URL", status_code=400)
        allowed_hosts = {urlparse(o).netloc.lower() for o in settings.ALLOWED_ORIGINS if o}
        if parsed.netloc.lower() not in allowed_hosts:
            raise AppException(message="دامنه نشانی بازگشت مجاز نیست.", code="FORBIDDEN_RETURN_URL", status_code=400)
    return raw


def _is_postgres(db: AsyncSession) -> bool:
    try:
        bind = db.get_bind()
        return bind is not None and bind.dialect.name == "postgresql"
    except Exception:
        return "postgresql" in str(settings.DATABASE_URL).lower()


async def _load_order_for_update(db: AsyncSession, order_id: str):
    """Loads Order (with items) using SELECT ... FOR UPDATE on PostgreSQL to serialize payment ops."""
    if not order_id:
        return None
    stmt = select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    if _is_postgres(db):
        stmt = stmt.with_for_update()
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


def _order_init_response_for_existing(existing_tx: PaymentTransaction, req: PaymentInitRequest) -> dict:
    amount = int(existing_tx.amount or 0)
    sep = "&" if "?" in req.return_url else "?"
    if amount <= 0:
        redirect_url = f"{req.return_url}{sep}Authority={existing_tx.authority}&Status=OK"
    else:
        redirect_url = payment_gateway.build_start_pay_url(existing_tx.authority, req.return_url)
    return {
        "payment_token": existing_tx.authority,
        "gateway_redirect_url": redirect_url,
        "order_id": req.order_id,
        "amount": amount,
    }


async def _process_order_paid_and_enroll(
    db: AsyncSession,
    order_id: str,
    tx_user_id: str,
    *,
    commit: bool = True,
    locked_order: Order = None,
):
    """Marks order paid in database and enrolls student in all purchased course items."""
    if not order_id:
        return
    try:
        order_obj = locked_order
        if order_obj is None:
            stmt = select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
            res = await db.execute(stmt)
            order_obj = res.scalar_one_or_none()
        if order_obj:
            order_obj.status = "paid"
            if not order_obj.user_id and tx_user_id:
                order_obj.user_id = tx_user_id
            effective_user_id = order_obj.user_id or tx_user_id
            items_to_process = order_obj.items
        else:
            effective_user_id = tx_user_id
            mem_order = order_service.orders.get(order_id)
            items_to_process = mem_order.get("items", []) if mem_order else []

        if effective_user_id and items_to_process:
            now = datetime.utcnow()
            for it in items_to_process:
                itype = str(getattr(it, "item_type", None) or (it.get("item_type") if isinstance(it, dict) else "")).lower()
                iid = str(getattr(it, "item_id", None) or (it.get("item_id") if isinstance(it, dict) else ""))
                if itype == "course" or iid.startswith("course-"):
                    enr_chk = await db.execute(
                        select(Enrollment).where(
                            Enrollment.user_id == effective_user_id,
                            Enrollment.course_id == iid,
                            Enrollment.status == "active",
                        )
                    )
                    if not enr_chk.scalar_one_or_none():
                        c_chk = await db.execute(select(Course).where(Course.id == iid))
                        if not c_chk.scalar_one_or_none():
                            try:
                                cat_c = course_service.get_course_by_id(iid)
                                ctitle = cat_c.get("title", iid)
                                cslug = cat_c.get("slug", iid)
                            except Exception:
                                ctitle = getattr(it, "title", None) or (it.get("title") if isinstance(it, dict) else iid) or iid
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

        await OutboxPublisher.record_event(
            db=db,
            event_type="order.paid",
            aggregate_type="order",
            aggregate_id=order_id,
            payload={
                "order_id": order_id,
                "user_id": effective_user_id,
                "amount": int(getattr(order_obj, "total_amount", 0) or 0) if order_obj else 0,
            },
            idempotency_key=f"order.paid:{order_id}",
        )
        if commit:
            await db.commit()
    except Exception as exc:
        if commit:
            await db.rollback()
        logger.error("Error processing order payment and enrollment for %s: %s", order_id, exc)
        raise exc

    if commit and order_id in order_service.orders:
        order_service.orders[order_id]["status"] = "paid"


@router.post("/init", response_model=PaymentInitResponse, summary="Initiate real bank payment")
async def initiate_payment(
    req: PaymentInitRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Requests a payment authority token from Zarinpal / Sandbox gateway.
    Maintains thread-safe atomic transaction state tracking.
    Requires existing order owned by current user (or admin).
    """
    req.return_url = _validate_return_url(req.return_url)
    # Lock order row on PostgreSQL before checking status or creating a payment authority
    locked_order_obj = await _load_order_for_update(db, req.order_id)
    order = locked_order_obj if locked_order_obj is not None else await order_service.get_order_by_id_tx(db, req.order_id)
    if not order:
        try:
            order = order_service.get_order_by_id(req.order_id)
        except Exception:
            order = None

    if not order:
        raise AppException(
            message="سفارش مورد نظر جهت پرداخت یافت نشد.",
            code="ORDER_NOT_FOUND",
            status_code=404
        )

    order_uid = order.get("user_id") if isinstance(order, dict) else getattr(order, "user_id", None)
    order_phone = (
        order.get("recipient_phone") if isinstance(order, dict) else getattr(order, "recipient_phone", None)
    )
    # Only allow claiming an orphan guest order if admin or recipient phone matches authenticated user's phone
    if not order_uid and current_user and current_user.get("id"):
        norm_user_phone = auth_service.normalize_phone(current_user.get("phone") or "")
        norm_order_phone = auth_service.normalize_phone(order_phone or "")
        if current_user.get("role") != "admin" and not (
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
            .values(user_id=current_user["id"])
        )
        # Flush (do NOT commit) so the PostgreSQL SELECT ... FOR UPDATE row lock remains held until tx commit
        await db.flush()
        if isinstance(order, dict):
            order["user_id"] = current_user["id"]
        elif locked_order_obj is not None:
            locked_order_obj.user_id = current_user["id"]
        order_uid = current_user["id"]

    if order_uid and current_user.get("role") != "admin" and order_uid != current_user.get("id"):
        raise AppException(
            message="دسترسی غیرمجاز: شما مالک این سفارش نیستید.",
            code="ORDER_FORBIDDEN",
            status_code=403
        )

    order_status = order.get("status") if isinstance(order, dict) else getattr(order, "status", None)
    if order_status in ("paid", "completed"):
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

    # Check existing active transaction (paid / verifying / pending) under order lock
    active_res = await db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.order_id == req.order_id,
            PaymentTransaction.status.in_(["paid", "verified", "verifying", "pending"]),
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
        if active_tx.status == "verifying":
            raise AppException(
                message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )
        if int(active_tx.amount or 0) != amount:
            raise AppException(
                message="تراکنش فعالی با مبلغ متفاوت برای این سفارش ثبت شده است.",
                code="PAYMENT_AMOUNT_MISMATCH",
                status_code=409,
            )
        return _order_init_response_for_existing(active_tx, req)

    if amount == 0:
        token = f"FREE-AUTH-{uuid.uuid4().hex[:12]}"
        now_dt = datetime.utcnow()

        db_tx = PaymentTransaction(
            authority=token,
            order_id=req.order_id,
            user_id=current_user["id"],
            gateway=req.gateway,
            amount=0,
            return_url=req.return_url,
            status="pending",
            reference_id=None,
            card_mask="رایگان (بدون تراکنش بانکی)",
            created_at=now_dt,
            paid_at=None,
        )
        db.add(db_tx)
        try:
            await db.flush()
            await _process_order_paid_and_enroll(
                db, req.order_id, current_user["id"], commit=False, locked_order=locked_order_obj
            )
            await db.commit()
        except IntegrityError:
            await db.rollback()
            winner_res = await db.execute(
                select(PaymentTransaction)
                .where(
                    PaymentTransaction.order_id == req.order_id,
                    PaymentTransaction.status.in_(["paid", "verified", "verifying", "pending"]),
                )
                .limit(1)
            )
            winner = winner_res.scalar_one_or_none()
            if winner and winner.status == "pending" and int(winner.amount or 0) == 0:
                return _order_init_response_for_existing(winner, req)
            raise AppException(
                message="این سفارش پیش از این پرداخت یا در حال پردازش است.",
                code="ORDER_ALREADY_PAID",
                status_code=400,
            )
        if req.order_id in order_service.orders:
            order_service.orders[req.order_id]["status"] = "paid"

        sep = "&" if "?" in req.return_url else "?"
        return {
            "payment_token": token,
            "gateway_redirect_url": f"{req.return_url}{sep}Authority={token}&Status=OK",
            "order_id": req.order_id,
            "amount": 0,
        }

    res = await payment_gateway.request_payment(
        amount_tomans=amount,
        callback_url=req.return_url,
        description=f"پرداخت سفارش پستی و آموزشی حیات (فاکتور: {req.order_id})",
        mobile=current_user.get("phone"),
    )
    token = res["payment_token"]

    # Register in database PaymentTransaction table as single source of truth;
    # partial unique index uq_payment_active_order guarantees one active tx per order.
    now_dt = datetime.utcnow()
    db_tx = PaymentTransaction(
        authority=token,
        order_id=req.order_id,
        user_id=current_user["id"],
        gateway=req.gateway,
        amount=amount,
        return_url=req.return_url,
        status="pending",
        created_at=now_dt,
    )
    db.add(db_tx)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        winner_res = await db.execute(
            select(PaymentTransaction)
            .where(
                PaymentTransaction.order_id == req.order_id,
                PaymentTransaction.status.in_(["paid", "verified", "verifying", "pending"]),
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
            if winner.status == "verifying":
                raise AppException(
                    message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
                    code="PAYMENT_CONCURRENT_PROCESSING",
                    status_code=400,
                )
            if int(winner.amount or 0) == amount:
                return _order_init_response_for_existing(winner, req)
        raise AppException(
            message="تراکنش فعالی برای این سفارش ثبت شده است.",
            code="PAYMENT_ALREADY_ACTIVE",
            status_code=409,
        )

    return {
        "payment_token": token,
        "gateway_redirect_url": res["gateway_redirect_url"],
        "order_id": req.order_id,
        "amount": amount,
    }


@router.post("/verify", response_model=PaymentVerifyResponse, summary="Verify bank transaction")
async def verify_payment(
    req: PaymentVerifyRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Verifies bank callback authority with Zarinpal and updates order status.
    Strictly defends against replay attacks, duplicate tracking codes, and failed state resurrection.
    Requires authentication and transaction ownership (or admin role).
    Durable across multi-worker deployments via PaymentTransaction DB table.
    """
    # 1. Fetch transaction from DB (Single Source of Truth)
    tx_stmt = select(PaymentTransaction).where(PaymentTransaction.authority == req.authority)
    tx_res = await db.execute(tx_stmt)
    db_tx = tx_res.scalar_one_or_none()

    if not db_tx:
        raise AppException(
            message="شناسه پرداخت (Authority) یافت نشد.",
            code="PAYMENT_NOT_FOUND",
            status_code=400
        )

    # 2. Authorization check (also blocks non-admin access to orphan user_id=None transactions)
    if current_user.get("role") != "admin" and (not db_tx.user_id or db_tx.user_id != current_user.get("id")):
        raise AppException(
            message="دسترسی غیرمجاز: شما مالک این تراکنش پرداخت نیستید.",
            code="PAYMENT_FORBIDDEN",
            status_code=403
        )

    # 3. Check tracking code uniqueness in DB
    if req.tracking_code:
        trk_stmt = select(PaymentTransaction).where(
            PaymentTransaction.tracking_code == req.tracking_code,
            PaymentTransaction.authority != req.authority
        )
        trk_res = await db.execute(trk_stmt)
        if trk_res.scalar_one_or_none():
            raise AppException(
                message="کد پیگیری ارائه شده قبلاً ثبت شده است.",
                code="DUPLICATE_TRACKING_CODE",
                status_code=400
            )

    # 4. Check already paid / replay attack
    if db_tx.status == "paid":
        raise AppException(
            message="این تراکنش قبلاً تایید شده است و امکان استفاده مجدد از آن وجود ندارد.",
            code="PAYMENT_REPLAY_ATTACK",
            status_code=400
        )
    if db_tx.status == "failed":
        raise AppException(
            message="این تراکنش قبلاً ناموفق ثبت شده است و امکان تغییر وضعیت یا استفاده مجدد از آن وجود ندارد.",
            code="PAYMENT_ALREADY_FAILED",
            status_code=400
        )
    if db_tx.status == "verifying":
        raise AppException(
            message="این تراکنش در حال پردازش همزمان است. لطفاً شکیبا باشید.",
            code="PAYMENT_CONCURRENT_PROCESSING",
            status_code=400
        )

    is_success = (str(req.status).strip().upper() == "OK")
    tx_amount = int(db_tx.amount or 0)
    tx_order_id = db_tx.order_id or ""
    tx_user_id = db_tx.user_id if db_tx else current_user["id"]
    is_free_auth = tx_amount == 0 or str(req.authority).startswith("FREE-AUTH-")

    # Lock associated order row on PostgreSQL and verify cross-authority & amount integrity
    locked_order_obj = await _load_order_for_update(db, tx_order_id) if tx_order_id else None

    if not is_success:
        paid_dt_fail = datetime.utcnow()
        stmt_atomic_fail = (
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == req.authority,
                PaymentTransaction.status == "pending"
            )
            .values(status="failed", paid_at=paid_dt_fail, card_mask="")
        )
        fail_res = await db.execute(stmt_atomic_fail)
        if fail_res.rowcount != 1:
            await db.rollback()
            raise AppException(
                message="این تراکنش در وضعیت قابل لغو قرار ندارد.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )
        await db.commit()
        return {
            "success": False,
            "reference_id": "",
            "amount": tx_amount,
            "order_id": tx_order_id,
            "card_mask": "",
            "paid_at": paid_dt_fail.isoformat()
        }

    # Cross-authority protection: reject verifying a second authority if the order is already paid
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
            if locked_order_obj.status in ("paid", "completed"):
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

    # Atomic DB state transition from pending -> verifying to prevent multi-worker races
    stmt_atomic = (
        update(PaymentTransaction)
        .where(
            PaymentTransaction.authority == req.authority,
            PaymentTransaction.status == "pending"
        )
        .values(
            status="verifying",
            tracking_code=req.tracking_code if req.tracking_code else PaymentTransaction.tracking_code
        )
    )
    atomic_res = await db.execute(stmt_atomic)
    await db.commit()

    if atomic_res.rowcount == 0:
        # Re-fetch row to determine exact cause of transition failure
        refetch_stmt = select(PaymentTransaction).where(PaymentTransaction.authority == req.authority)
        refetch_res = await db.execute(refetch_stmt)
        latest_tx = refetch_res.scalar_one_or_none()
        if not latest_tx:
            raise AppException(
                message="شناسه پرداخت (Authority) یافت نشد.",
                code="PAYMENT_NOT_FOUND",
                status_code=400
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

    # 5. Verify with banking gateway / Zarinpal (or bypass for free transactions)
    if tx_amount == 0 or str(req.authority).startswith("FREE-AUTH-"):
        is_verified = True
        verify_res = {
            "success": True,
            "reference_id": f"FREE-{uuid.uuid4().hex[:8]}",
            "card_mask": "رایگان (بدون تراکنش بانکی)",
        }
    else:
        try:
            verify_res = await payment_gateway.verify_payment(
                authority=req.authority,
                amount_tomans=tx_amount
            )
        except Exception as exc:
            logger.warning("Payment gateway network error: %s", exc)
            await db.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.authority == req.authority,
                    PaymentTransaction.status == "verifying",
                )
                .values(status="pending")
            )
            await db.commit()
            raise AppException(
                message="خطا در برقراری ارتباط با درگاه پرداخت بانکی. لطفاً دقایقی دیگر مجدداً تلاش فرمایید.",
                code="PAYMENT_GATEWAY_NETWORK_ERROR",
                status_code=502,
            )

        is_verified = verify_res.get("success", False)

    if not is_verified:
        paid_dt_fail = datetime.utcnow()
        await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == req.authority,
                PaymentTransaction.status == "verifying",
            )
            .values(status="failed", paid_at=paid_dt_fail, card_mask="")
        )
        await db.commit()
        return {
            "success": False,
            "reference_id": "",
            "amount": tx_amount,
            "order_id": tx_order_id,
            "card_mask": "",
            "paid_at": paid_dt_fail.isoformat()
        }

    verified_amount = verify_res.get("amount")
    if verified_amount is not None and int(verified_amount) != tx_amount:
        await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == req.authority,
                PaymentTransaction.status == "verifying",
            )
            .values(status="failed", paid_at=datetime.utcnow(), card_mask="")
        )
        await db.commit()
        raise AppException(
            message="مبلغ تأییدشده توسط درگاه بانکی با مبلغ سفارش مطابقت ندارد.",
            code="PAYMENT_AMOUNT_MISMATCH",
            status_code=400,
        )

    ref_id = str(verify_res.get("reference_id") or "").strip()
    if not ref_id:
        raise AppException(
            message="پاسخ درگاه بانکی فاقد کد مرجع معتبر است.",
            code="PAYMENT_INVALID_GATEWAY_RESPONSE",
            status_code=502,
        )
    card_mask = str(verify_res.get("card_mask") or "").strip()[:50]
    paid_dt = datetime.utcnow()

    # Re-lock order row inside the settlement transaction and re-verify invariants before single atomic commit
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
                raise AppException(
                    message="برای این سفارش پیش از این تراکنش موفق دیگری ثبت شده است.",
                    code="ORDER_ALREADY_PAID",
                    status_code=400,
                )
            if not is_free_auth and settled_order is not None:
                if settled_order.status in ("paid", "completed"):
                    await db.rollback()
                    raise AppException(
                        message="این سفارش پیش از این پرداخت و تکمیل شده است.",
                        code="ORDER_ALREADY_PAID",
                        status_code=400,
                    )
                if int(settled_order.total_amount or 0) != tx_amount:
                    await db.rollback()
                    raise AppException(
                        message="مبلغ تراکنش با مبلغ سفارش همخوانی ندارد.",
                        code="PAYMENT_AMOUNT_MISMATCH",
                        status_code=400,
                    )

        upd_res = await db.execute(
            update(PaymentTransaction)
            .where(
                PaymentTransaction.authority == req.authority,
                PaymentTransaction.status == "verifying",
            )
            .values(
                status="paid",
                tracking_code=req.tracking_code,
                paid_at=paid_dt,
                reference_id=ref_id,
                card_mask=card_mask,
            )
        )
        if upd_res.rowcount != 1:
            await db.rollback()
            raise AppException(
                message="این تراکنش پیش از این تعیین وضعیت شده است.",
                code="PAYMENT_CONCURRENT_PROCESSING",
                status_code=400,
            )
        await _process_order_paid_and_enroll(
            db, tx_order_id, tx_user_id, commit=False, locked_order=settled_order
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppException(
            message="این تراکنش یا کد پیگیری پیش از این ثبت شده است.",
            code="PAYMENT_CONFLICT",
            status_code=409,
        )
    except Exception:
        await db.rollback()
        raise

    if tx_order_id in order_service.orders:
        order_service.orders[tx_order_id]["status"] = "paid"

    return {
        "success": True,
        "reference_id": ref_id,
        "amount": tx_amount,
        "order_id": tx_order_id,
        "card_mask": card_mask,
        "paid_at": paid_dt.isoformat(),
    }
