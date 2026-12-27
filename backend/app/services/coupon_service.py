"""
Promotional Coupons & Atomic Reservation Service (S-06 hardened).
Strictly database-backed: zero seeded fake coupons and zero in-memory fallback.

Lifecycle:
  - /orders/create: validates coupon & computes discount preview (does NOT consume capacity).
  - /payment/init: atomically reserves 1 unit (used_count + reserved_count < max_uses) BEFORE gateway HTTP.
  - Payment confirmed paid: conditionally converts reserved -> committed (reserved_count - 1, used_count + 1).
  - Definite failure / confirmed expiry ONLY: conditionally converts reserved -> released (reserved_count - 1).
    Indeterminate (verifying / needs_reconciliation) reservations are NEVER released prematurely.
"""
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.exceptions import InvalidCouponException
from backend.app.models.models import Coupon, CouponReservation

logger = logging.getLogger("platform.coupon")


def _check_expiry(code: str, expires_at_str: Optional[str]) -> None:
    if not expires_at_str:
        return
    try:
        exp_date = datetime.fromisoformat(str(expires_at_str).replace("Z", "+00:00"))
        if exp_date.tzinfo is not None:
            exp_date = exp_date.replace(tzinfo=None)
    except ValueError as exc:
        logger.warning("Invalid coupon expires_at format for %s: %s", code, exc)
        raise InvalidCouponException(message=f"تاریخ انقضای کد تخفیف «{code}» نامعتبر است.")
    if exp_date < datetime.utcnow():
        raise InvalidCouponException(
            message=f"مهلت استفاده از کد تخفیف «{code}» به پایان رسیده و منقضی شده است."
        )


class CouponService:
    def __init__(self):
        # Strictly DB-backed — no hardcoded promotional coupons in memory
        self.coupons: Dict[str, Dict[str, Any]] = {}

    async def list_coupons_async(self, db: AsyncSession) -> List[Dict[str, Any]]:
        """Returns all coupons strictly from database."""
        res = await db.execute(select(Coupon).order_by(Coupon.created_at.desc()))
        return [m.to_dict() for m in res.scalars().all()]

    async def validate_coupon_async(
        self,
        code: str,
        cart_total: int,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        """Validates coupon strictly against database including used + reserved capacity."""
        code_upper = (code or "").strip().upper()
        if not code_upper:
            raise InvalidCouponException(message="کد تخفیف وارد نشده است.")

        res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
        db_coupon = res.scalar_one_or_none()
        if not db_coupon:
            raise InvalidCouponException(message=f"کد تخفیف «{code}» نامعتبر است.")
        if not db_coupon.is_active:
            raise InvalidCouponException(message=f"کد تخفیف «{code}» غیرفعال شده است.")
        _check_expiry(code_upper, db_coupon.expires_at)

        consumed = int(db_coupon.used_count or 0) + int(db_coupon.reserved_count or 0)
        if db_coupon.max_uses is not None and consumed >= int(db_coupon.max_uses):
            raise InvalidCouponException(
                message=f"سقف مجاز استفاده از کد تخفیف «{code}» به پایان رسیده است."
            )

        discount_amount = int((cart_total * int(db_coupon.discount_percent)) / 100)
        final_total = max(0, cart_total - discount_amount)
        return {
            "code": code_upper,
            "valid": True,
            "discount_percent": int(db_coupon.discount_percent),
            "discount_amount": discount_amount,
            "final_total": final_total,
            "message": f"کد تخفیف اعمال شد: {db_coupon.discount_percent} درصد تخفیف ویژه منظور شد.",
        }

    async def reserve_coupon_for_init_tx(
        self,
        db: AsyncSession,
        *,
        order_id: str,
        coupon_code: Optional[str],
        user_id: Optional[str],
        expires_at: Optional[datetime],
        authority: Optional[str] = None,
    ) -> Optional[str]:
        """
        Atomically reserves 1 unit of coupon capacity at /payment/init BEFORE gateway HTTP.
        Idempotent for an already-reserved order_id. Fails closed if capacity is exhausted.
        """
        code_upper = (coupon_code or "").strip().upper()
        if not code_upper:
            return None

        now_dt = datetime.utcnow()
        existing_res = (
            await db.execute(
                select(CouponReservation).where(CouponReservation.order_id == order_id)
            )
        ).scalar_one_or_none()
        if existing_res:
            if existing_res.status == "reserved":
                existing_res.expires_at = expires_at
                if authority:
                    existing_res.authority = authority
                existing_res.updated_at = now_dt
                await db.flush()
                return existing_res.coupon_code
            if existing_res.status == "committed":
                return existing_res.coupon_code
            # Previously released on a definite failure — continue to reserve fresh capacity below

        db_coupon = (
            await db.execute(select(Coupon).where(Coupon.code == code_upper))
        ).scalar_one_or_none()
        if not db_coupon:
            raise InvalidCouponException(message=f"کد تخفیف «{code_upper}» نامعتبر است.")
        if not db_coupon.is_active:
            raise InvalidCouponException(message=f"کد تخفیف «{code_upper}» غیرفعال شده است.")
        _check_expiry(code_upper, db_coupon.expires_at)

        upd = await db.execute(
            update(Coupon)
            .where(
                Coupon.code == code_upper,
                Coupon.is_active == True,
                (Coupon.max_uses == None)
                | ((Coupon.used_count + Coupon.reserved_count) < Coupon.max_uses),
            )
            .values(reserved_count=Coupon.reserved_count + 1)
        )
        if upd.rowcount != 1:
            raise InvalidCouponException(
                message=f"سقف مجاز استفاده از کد تخفیف «{code_upper}» به پایان رسیده است."
            )

        if existing_res and existing_res.status == "released":
            existing_res.coupon_code = code_upper
            existing_res.user_id = user_id
            existing_res.authority = authority
            existing_res.status = "reserved"
            existing_res.expires_at = expires_at
            existing_res.updated_at = now_dt
        else:
            db.add(
                CouponReservation(
                    id=f"cres-{uuid.uuid4().hex[:12]}",
                    coupon_code=code_upper,
                    order_id=order_id,
                    user_id=user_id,
                    authority=authority,
                    status="reserved",
                    expires_at=expires_at,
                    created_at=now_dt,
                    updated_at=now_dt,
                )
            )
        await db.flush()
        return code_upper

    async def attach_authority_tx(
        self,
        db: AsyncSession,
        *,
        order_id: str,
        authority: str,
    ) -> None:
        await db.execute(
            update(CouponReservation)
            .where(
                CouponReservation.order_id == order_id,
                CouponReservation.status == "reserved",
            )
            .values(authority=authority, updated_at=datetime.utcnow())
        )

    async def confirm_coupon_reservation_tx(
        self,
        db: AsyncSession,
        *,
        order_id: str,
        coupon_code: Optional[str] = None,
    ) -> bool:
        """Converts reserved -> committed atomically when payment is confirmed paid."""
        now_dt = datetime.utcnow()
        res_row = (
            await db.execute(
                select(CouponReservation).where(CouponReservation.order_id == order_id)
            )
        ).scalar_one_or_none()
        if res_row:
            if res_row.status == "committed":
                return True
            if res_row.status == "reserved":
                cond = await db.execute(
                    update(CouponReservation)
                    .where(
                        CouponReservation.id == res_row.id,
                        CouponReservation.status == "reserved",
                    )
                    .values(status="committed", updated_at=now_dt)
                )
                if cond.rowcount == 1:
                    await db.execute(
                        update(Coupon)
                        .where(Coupon.code == res_row.coupon_code)
                        .values(
                            used_count=Coupon.used_count + 1,
                            reserved_count=case(
                                (Coupon.reserved_count > 0, Coupon.reserved_count - 1),
                                else_=0,
                            ),
                        )
                    )
                    await db.flush()
                    return True
            return False

        # Fallback for an order created with coupon_code before reservation existed (no double-count if missing)
        code_upper = (coupon_code or "").strip().upper()
        if not code_upper:
            return False
        upd = await db.execute(
            update(Coupon)
            .where(
                Coupon.code == code_upper,
                (Coupon.max_uses == None)
                | ((Coupon.used_count + Coupon.reserved_count) < Coupon.max_uses),
            )
            .values(used_count=Coupon.used_count + 1)
        )
        if upd.rowcount == 1:
            db.add(
                CouponReservation(
                    id=f"cres-{uuid.uuid4().hex[:12]}",
                    coupon_code=code_upper,
                    order_id=order_id,
                    status="committed",
                    created_at=now_dt,
                    updated_at=now_dt,
                )
            )
            await db.flush()
            return True
        return False

    async def release_coupon_reservation_tx(
        self,
        db: AsyncSession,
        *,
        order_id: str,
    ) -> bool:
        """
        Conditionally releases a coupon reservation ONLY on definite payment failure
        or confirmed expiry. Never called while payment status is indeterminate.
        """
        if not order_id:
            return False
        res_row = (
            await db.execute(
                select(CouponReservation).where(
                    CouponReservation.order_id == order_id,
                    CouponReservation.status == "reserved",
                )
            )
        ).scalar_one_or_none()
        if not res_row:
            return False

        cond = await db.execute(
            update(CouponReservation)
            .where(
                CouponReservation.id == res_row.id,
                CouponReservation.status == "reserved",
            )
            .values(status="released", updated_at=datetime.utcnow())
        )
        if cond.rowcount != 1:
            return False

        await db.execute(
            update(Coupon)
            .where(Coupon.code == res_row.coupon_code)
            .values(
                reserved_count=case(
                    (Coupon.reserved_count > 0, Coupon.reserved_count - 1),
                    else_=0,
                )
            )
        )
        await db.flush()
        return True

    async def add_coupon_async(
        self,
        code: str,
        discount_percent: int,
        max_uses: Optional[int] = 100,
        expires_at: Optional[str] = None,
        is_active: bool = True,
        db: AsyncSession = None,
    ) -> Dict[str, Any]:
        code_upper = code.strip().upper()
        res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
        db_c = res.scalar_one_or_none()
        if db_c:
            db_c.discount_percent = discount_percent
            db_c.max_uses = max_uses
            db_c.expires_at = expires_at
            db_c.is_active = is_active
        else:
            db_c = Coupon(
                code=code_upper,
                discount_percent=discount_percent,
                max_uses=max_uses,
                used_count=0,
                reserved_count=0,
                expires_at=expires_at,
                is_active=is_active,
            )
            db.add(db_c)
        await db.flush()
        return db_c.to_dict()

    async def toggle_coupon_async(self, code: str, db: AsyncSession) -> Dict[str, Any]:
        code_upper = code.strip().upper()
        res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
        db_c = res.scalar_one_or_none()
        if not db_c:
            raise InvalidCouponException(message=f"کد تخفیف «{code}» یافت نشد.")
        db_c.is_active = not bool(db_c.is_active)
        await db.flush()
        return {
            "code": db_c.code,
            "active": bool(db_c.is_active),
            "is_active": bool(db_c.is_active),
            "message": f"وضعیت کد تخفیف به {'فعال' if db_c.is_active else 'غیرفعال'} تغییر یافت.",
        }

    async def delete_coupon_async(self, code: str, db: AsyncSession) -> bool:
        code_upper = code.strip().upper()
        res = await db.execute(select(Coupon).where(Coupon.code == code_upper))
        db_c = res.scalar_one_or_none()
        if not db_c:
            raise InvalidCouponException(message=f"کد تخفیف «{code}» یافت نشد.")
        await db.delete(db_c)
        await db.flush()
        return True


coupon_service = CouponService()
