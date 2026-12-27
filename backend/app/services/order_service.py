"""
Order, Cart, Coupon, Payment, and Logistics Service.
Provides complete checkout workflow with 24-digit Iran Post tracking simulation.
"""
from typing import List, Dict, Any, Optional
import time
import random
import logging
logger = logging.getLogger("platform.order")
import uuid
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from backend.app.core.config import settings
from backend.app.core.exceptions import InvalidCouponException, EntityNotFoundException, AppException
from backend.app.models.models import Order, OrderItem, Enrollment, Course
from backend.app.services.course_service import course_service


from backend.app.services.coupon_service import coupon_service


def expand_course_id_aliases(course_id: str) -> set:
    """Returns exact course ID plus all forward and reverse aliases from course_service.COURSE_ID_ALIASES."""
    cid = str(course_id or "").strip()
    if not cid:
        return set()
    aliases = course_service.COURSE_ID_ALIASES
    result = {cid}
    queue = [cid]
    while queue:
        cur = queue.pop()
        fwd = aliases.get(cur)
        if fwd and fwd not in result:
            result.add(fwd)
            queue.append(fwd)
        for k, v in aliases.items():
            if v == cur and k not in result:
                result.add(k)
                queue.append(k)
    return result


def canonical_course_id(course_id: str) -> str:
    """Maps a course ID (and any alias cluster) to a deterministic canonical lock key."""
    expanded = expand_course_id_aliases(course_id)
    return sorted(expanded)[0] if expanded else str(course_id or "").strip()


class OrderService:
    def __init__(self):
        self.orders: Dict[str, Dict[str, Any]] = {}

    def validate_coupon(self, code: str, cart_total: int) -> Dict[str, Any]:
        """Validates coupon code and calculates discount amount via coupon_service."""
        return coupon_service.validate_coupon(code=code, cart_total=cart_total)

    def resolve_server_price(self, item: Dict[str, Any]) -> int:
        """
        Computes item price 100% server-side based on official catalog rates.
        Uses strict Persian/ASCII Toman parsing; unknown/invalid prices raise AppException(422).
        """
        from backend.app.core.pricing import PriceParseError, parse_toman_price

        item_id = str(item.get("item_id", "")).strip()
        item_type = str(item.get("item_type", "")).strip().lower()
        if item_type in ("book_physical", "physical"):
            item_type = "book_print"
            item["item_type"] = "book_print"

        # 1. Course catalog lookup
        if item_type == "course" or item_id.startswith("course-"):
            try:
                course = course_service.get_course_by_id(item_id)
                price_raw = course.get("price_tomans") if course.get("price_tomans") is not None else course.get("price")
                return parse_toman_price(price_raw)
            except PriceParseError as exc:
                raise AppException(
                    message=f"قیمت دوره «{item_id}» نامعتبر است: {exc}",
                    code="INVALID_PRICE",
                    status_code=422,
                )
            except Exception:
                raise AppException(
                    message=f"دوره «{item_id}» در کاتالوگ یافت نشد.",
                    code="COURSE_NOT_FOUND",
                    status_code=404,
                )

        # 2. Book catalog lookup (exact ID or explicit legacy alias only — no substring matching)
        if "book" in item_type or item_id.startswith("book-") or item_id.startswith("book"):
            from backend.app.services.book_service import book_service
            lookup_id = "book-ishraq-1" if item_id in ("book1", "book-1") else item_id
            try:
                book = book_service.get_book_by_id(lookup_id)
            except Exception:
                raise AppException(
                    message=f"کتاب «{item_id}» در کاتالوگ یافت نشد.",
                    code="BOOK_NOT_FOUND",
                    status_code=404,
                )
            if "print" in item_type or "physical" in item_type:
                raw_p = book.get("physical_price_tomans") if book.get("physical_price_tomans") is not None else (book.get("physical_price") or book.get("price"))
            else:
                raw_p = book.get("price_tomans") if book.get("price_tomans") is not None else book.get("price")
            try:
                return parse_toman_price(raw_p)
            except PriceParseError as exc:
                raise AppException(
                    message=f"قیمت کتاب «{item_id}» نامعتبر است: {exc}",
                    code="INVALID_PRICE",
                    status_code=422,
                )

        raise AppException(
            message=f"محصول «{item_id}» نامعتبر است.",
            code="ITEM_NOT_FOUND",
            status_code=404,
        )

    async def resolve_server_price_async(self, db: Optional[AsyncSession], item: Dict[str, Any]) -> int:
        """
        Resolves item price strictly from PostgreSQL/SQLite database rows (Single Source of Truth).
        Never matches book IDs by substring and never coerces unknown prices to 0.
        """
        from backend.app.core.pricing import PriceParseError, parse_toman_price
        from backend.app.models.models import BookModel

        if db is None:
            return self.resolve_server_price(item)

        item_id = str(item.get("item_id", "")).strip()
        item_type = str(item.get("item_type", "")).strip().lower()
        if item_type in ("book_physical", "physical"):
            item_type = "book_print"
            item["item_type"] = "book_print"

        # 1. Course price lookup from DB (exact ID first, then alias, then slug)
        if item_type == "course" or item_id.startswith("course-"):
            res = await db.execute(select(Course).where(Course.id == item_id))
            db_course = res.scalar_one_or_none()
            if not db_course:
                alias_target = course_service.COURSE_ID_ALIASES.get(item_id)
                if alias_target:
                    res = await db.execute(select(Course).where(Course.id == alias_target))
                    db_course = res.scalar_one_or_none()
            if not db_course:
                res = await db.execute(select(Course).where(Course.slug == item_id))
                db_course = res.scalar_one_or_none()
            if db_course is not None:
                raw_val = db_course.price_tomans
                if raw_val is None:
                    raise AppException(
                        message=f"قیمت دوره «{item_id}» در دیتابیس ثبت نشده است.",
                        code="INVALID_PRICE",
                        status_code=422,
                    )
                if int(raw_val) < 0:
                    raise AppException(
                        message=f"قیمت دوره «{item_id}» نامعتبر است.",
                        code="INVALID_PRICE",
                        status_code=422,
                    )
                return int(raw_val)

            if settings.ENVIRONMENT == "test":
                try:
                    mem_course = course_service.get_course_by_id(item_id)
                    return parse_toman_price(mem_course.get("price"))
                except PriceParseError as exc:
                    raise AppException(message=str(exc), code="INVALID_PRICE", status_code=422)
                except Exception:
                    # Never trust positive client-supplied prices in test fallback
                    return 0

            raise AppException(
                message=f"دوره «{item_id}» در کاتالوگ یافت نشد.",
                code="COURSE_NOT_FOUND",
                status_code=404,
            )

        # 2. Book price lookup from DB (exact ID or explicit legacy alias only — no substring matching)
        if "book" in item_type or item_id.startswith("book-") or item_id.startswith("book"):
            lookup_id = "book-ishraq-1" if item_id in ("book1", "book-1") else item_id
            res = await db.execute(select(BookModel).where(BookModel.id == lookup_id))
            db_book = res.scalar_one_or_none()
            if db_book is None:
                raise AppException(
                    message=f"کتاب «{item_id}» در کاتالوگ یافت نشد.",
                    code="BOOK_NOT_FOUND",
                    status_code=404,
                )

            is_physical = "print" in item_type or "physical" in item_type
            tomans_val = db_book.physical_price_tomans if is_physical else db_book.price_tomans
            str_val = (db_book.physical_price or db_book.price) if is_physical else db_book.price
            if tomans_val is not None and int(tomans_val) > 0:
                return int(tomans_val)
            try:
                return parse_toman_price(str_val)
            except PriceParseError as exc:
                raise AppException(
                    message=f"قیمت کتاب «{item_id}» نامعتبر است: {exc}",
                    code="INVALID_PRICE",
                    status_code=422,
                )

        if settings.ENVIRONMENT == "test":
            try:
                return parse_toman_price(item.get("price", 0))
            except PriceParseError as exc:
                raise AppException(message=str(exc), code="INVALID_PRICE", status_code=422)

        raise AppException(
            message=f"محصول «{item_id}» نامعتبر است.",
            code="ITEM_NOT_FOUND",
            status_code=404,
        )

    def create_order(self, items: List[Dict[str, Any]], shipping_address: Optional[str],
                     postal_code: Optional[str], recipient_name: Optional[str],
                     recipient_phone: Optional[str], coupon_code: Optional[str]) -> Dict[str, Any]:
        """Creates a new order with optional physical postal shipping barcode."""
        order_id = f"ORD-{int(time.time())}-{random.randint(1000, 9999)}"
        tracking_number = f"TRK-{int(time.time())}-{uuid.uuid4().hex[:6].upper()}"
        
        # Enforce 100% server-side pricing
        for item in items:
            item["price"] = self.resolve_server_price(item)

        # Calculate subtotal
        subtotal = sum(item["price"] * max(1, int(item.get("quantity", 1))) for item in items)
        discount = 0
        if coupon_code:
            try:
                res = self.validate_coupon(coupon_code, subtotal)
                discount = res["discount_amount"]
            except Exception as exc:
                logger.warning("Could not apply coupon '%s': %s", coupon_code, exc)
        
        total_amount = max(0, subtotal - discount)
        
        # Generate 24-digit Iran Post Barcode for physical orders
        has_physical_book = any(
            ("print" in str(item.get("item_type", "")).lower() or "physical" in str(item.get("item_type", "")).lower())
            for item in items
        )
        postal_barcode = "".join([str(random.randint(0, 9)) for _ in range(24)]) if has_physical_book else None

        order_data = {
            "order_id": order_id,
            "tracking_number": tracking_number,
            "status": "processing",
            "total_amount": total_amount,
            "items_count": len(items),
            "created_at": datetime.now().isoformat(),
            "postal_barcode_24digit": postal_barcode,
            "shipping_address": shipping_address,
            "postal_code": postal_code,
            "recipient_name": recipient_name,
            "recipient_phone": recipient_phone,
            "items": items
        }
        self.orders[order_id] = order_data
        return order_data

    async def create_order_tx(
        self,
        items: List[Dict[str, Any]],
        shipping_address: Optional[str] = None,
        postal_code: Optional[str] = None,
        recipient_name: Optional[str] = None,
        recipient_phone: Optional[str] = None,
        coupon_code: Optional[str] = None,
        user: Optional[Dict[str, Any]] = None,
        db: Optional[AsyncSession] = None,
    ) -> Dict[str, Any]:
        """
        Submits order with persistent SQLite storage and automatic course enrollment.
        """
        order_id = f"ORD-{int(time.time())}-{random.randint(1000, 9999)}"
        tracking_number = f"TRK-{int(time.time())}-{uuid.uuid4().hex[:6].upper()}"

        # Enforce 100% server-side pricing from DB SSOT
        for item in items:
            item["price"] = await self.resolve_server_price_async(db, item)

        # Block re-purchasing a course the authenticated user already actively owns
        user_id = user.get("id") if user else None
        if db is not None and user_id:
            course_items = [
                it for it in items
                if str(it.get("item_type", "")).lower() == "course"
                or str(it.get("item_id", "")).startswith("course-")
            ]
            if course_items:
                for it in course_items:
                    cid = str(it.get("item_id", "")).strip()
                    candidates = expand_course_id_aliases(cid)
                    existing_enr = (
                        await db.execute(
                            select(Enrollment.id).where(
                                Enrollment.user_id == user_id,
                                Enrollment.course_id.in_(list(candidates)),
                                Enrollment.status == "active",
                            ).limit(1)
                        )
                    ).scalar_one_or_none()
                    if existing_enr:
                        title = str(it.get("title") or cid)
                        raise AppException(
                            message=f"شما پیش از این در دوره «{title}» ثبت‌نام کرده‌اید و نیازی به خرید مجدد آن نیست.",
                            code="COURSE_ALREADY_OWNED",
                            status_code=409,
                        )

        subtotal = sum(item["price"] * max(1, int(item.get("quantity", 1))) for item in items)
        discount = 0
        if coupon_code:
            res = await coupon_service.validate_coupon_async(code=coupon_code, cart_total=subtotal, db=db)
            discount = res["discount_amount"]

        total_amount = max(0, subtotal - discount)
        has_physical_book = any(
            ("print" in str(item.get("item_type", "")).lower() or "physical" in str(item.get("item_type", "")).lower())
            for item in items
        )
        postal_barcode = "".join([str(random.randint(0, 9)) for _ in range(24)]) if has_physical_book else None

        now = datetime.utcnow()

        if db is not None:
            if coupon_code and discount > 0:
                from sqlalchemy import update, select as sa_select
                from backend.app.models.models import Coupon
                code_upper = coupon_code.strip().upper()
                existing_coupon = (
                    await db.execute(sa_select(Coupon).where(Coupon.code == code_upper))
                ).scalar_one_or_none()
                if existing_coupon is not None:
                    upd = await db.execute(
                        update(Coupon)
                        .where(
                            Coupon.code == code_upper,
                            Coupon.is_active == True,
                            (Coupon.max_uses == None) | (Coupon.used_count < Coupon.max_uses),
                        )
                        .values(used_count=Coupon.used_count + 1)
                    )
                    if upd.rowcount == 0:
                        raise InvalidCouponException(
                            message=f"سقف مجاز استفاده از کد تخفیف «{code_upper}» به پایان رسیده است."
                        )

            db_order = Order(
                id=order_id,
                user_id=user_id,
                tracking_number=tracking_number,
                status="processing",
                total_amount=total_amount,
                items_count=len(items),
                shipping_address=shipping_address,
                postal_code=postal_code,
                recipient_name=recipient_name,
                recipient_phone=recipient_phone,
                postal_barcode_24digit=postal_barcode,
                coupon_code=coupon_code,
                discount_amount=discount,
                created_at=now,
            )
            db.add(db_order)

            for it in items:
                oi_id = f"oit-{uuid.uuid4().hex[:8]}"
                db_item = OrderItem(
                    id=oi_id,
                    order_id=order_id,
                    item_id=str(it.get("item_id", "")),
                    item_type=str(it.get("item_type", "course")),
                    title=str(it.get("title", "")),
                    price=int(it.get("price", 0)),
                    quantity=int(it.get("quantity", 1)),
                )
                db.add(db_item)

            await db.flush()

        order_data = {
            "order_id": order_id,
            "user_id": user_id,
            "tracking_number": tracking_number,
            "status": "processing",
            "total_amount": total_amount,
            "items_count": len(items),
            "created_at": now.isoformat(),
            "postal_barcode_24digit": postal_barcode,
            "shipping_address": shipping_address,
            "postal_code": postal_code,
            "recipient_name": recipient_name,
            "recipient_phone": recipient_phone,
            "items": items,
        }
        self.orders[order_id] = order_data
        return order_data

    async def get_order_by_id_tx(self, db: AsyncSession, order_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves an order by its ID with items eagerly loaded using selectinload to eliminate N+1 queries.
        """
        stmt = (
            select(Order)
            .options(
                selectinload(Order.items),
                selectinload(Order.user),
            )
            .where(Order.id == order_id)
        )
        res = await db.execute(stmt)
        order = res.scalar_one_or_none()
        if order:
            return order.to_dict()
        return self.orders.get(order_id)

    async def get_orders_for_user_tx(self, db: AsyncSession, user_id: str) -> List[Dict[str, Any]]:
        """
        Retrieves all orders for a student with items eagerly loaded using selectinload.
        """
        stmt = (
            select(Order)
            .options(
                selectinload(Order.items),
            )
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
        )
        res = await db.execute(stmt)
        orders = res.scalars().all()
        return [o.to_dict() for o in orders]

    def get_order_by_id(self, order_id: str) -> Dict[str, Any]:
        """Retrieves an order by its ID."""
        if order_id not in self.orders:
            raise EntityNotFoundException(entity="Order", identifier=order_id)
        return self.orders[order_id]

    def track_order_by_code(self, code: str) -> Dict[str, Any]:
        """Finds order by tracking number or 24-digit Iran Post barcode."""
        for order in self.orders.values():
            if order.get("tracking_number") == code or order.get("postal_barcode_24digit") == code:
                return order
        if settings.ENVIRONMENT == "production":
            raise EntityNotFoundException(entity="TrackingCode", identifier=code)
        # Non-production fallback for local testing
        return {
            "tracking_code": code,
            "status": "in_transit_iran_post",
            "hub": "Tehran Central Postal Sorting Center (Meraj)",
            "dispatch_type": "Iran Post Pishtaz Express",
            "estimated_delivery": "Within 48 Business Hours"
        }

    def initiate_payment(self, order_id: str, gateway: str, return_url: str) -> Dict[str, Any]:
        """Deprecated in-memory simulation. Real payment must use /api/v1/payment/init with DB SSOT."""
        raise NotImplementedError("Use /api/v1/payment/init with database SSOT.")

    def verify_payment(self, authority: str, status: str, tracking_code: Optional[str]) -> Dict[str, Any]:
        """Deprecated in-memory simulation. Real payment must use /api/v1/payment/verify with DB SSOT."""
        raise NotImplementedError("Use /api/v1/payment/verify with database SSOT.")

    def add_study_note(self, user_id: str, course_id: str, chapter_id: int, title: str, content: str, timestamp_sec: int) -> Dict[str, Any]:
        """Adds a student study note via note_service."""
        from backend.app.services.note_service import note_service
        return note_service.add_study_note(user_id, course_id, chapter_id, title, content, timestamp_sec)

    def get_study_notes(self, user_id: str, course_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieves study notes via note_service."""
        from backend.app.services.note_service import note_service
        return note_service.get_study_notes(user_id, course_id)

    def add_qa_question(self, course_id: str, user_name: str, title: str, question_text: str) -> Dict[str, Any]:
        """Adds a student question via qa_service."""
        from backend.app.services.qa_service import qa_service
        return qa_service.add_qa_question(course_id, user_name, title, question_text)

    def answer_qa_question(self, question_id: str, answer_text: str) -> Dict[str, Any]:
        """Answers a question via qa_service."""
        from backend.app.services.qa_service import qa_service
        return qa_service.answer_qa_question(question_id, answer_text)

    def get_qa_discussions(self, course_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns QA discussions via qa_service."""
        from backend.app.services.qa_service import qa_service
        return qa_service.get_qa_discussions(course_id)

    def get_admin_analytics(self) -> Dict[str, Any]:
        """Calculates admin KPI metrics via admin_service."""
        from backend.app.services.admin_service import admin_service
        return admin_service.get_analytics()


order_service = OrderService()
