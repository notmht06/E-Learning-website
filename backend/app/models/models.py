"""
SQLAlchemy ORM Database Models for the Platform.
Complies with BACKEND_SYSTEM_DESIGN.md.
"""
import json
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    JSON,
    text,
)
from sqlalchemy.orm import relationship, validates, synonym
from backend.app.models.database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    slug = Column(String(100), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    icon_name = Column(String(50), default="BookOpen")
    display_order = Column(Integer, default=0)

    courses = relationship("Course", back_populates="category", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "name_fa": self.name,
            "name_ar": self.name,
            "name_en": self.slug,
            "slug": self.slug,
            "description": self.description or "",
            "description_fa": self.description or "",
            "description_ar": self.description or "",
            "description_en": self.description or "",
            "iconName": self.icon_name or "BookOpen",
            "icon_name": self.icon_name or "BookOpen",
            "display_order": self.display_order,
            "count": len(self.courses) if "courses" in self.__dict__ and self.courses else 0,
        }


class Course(Base):
    __tablename__ = "courses"

    id = Column(String(50), primary_key=True, index=True)
    category_id = Column(String(50), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)
    title_fa = Column(String(255), nullable=False, index=True)
    slug = Column(String(255), unique=True, index=True, nullable=False)
    course_type = Column(String(20), default="offline", index=True)  # 'offline' or 'online'
    desc_fa = Column(Text, nullable=True)
    author_name = Column(String(255), default="حجت الاسلام دکتر زنجیرزن حسینی")
    level = Column(String(50), default="سطوح عالی و خارج")
    
    # Online Skyroom specific fields
    capacity = Column(Integer, default=30)
    enrolled_count = Column(Integer, default=0)
    skyroom_url = Column(String(500), nullable=True)
    schedule = Column(String(255), nullable=True)
    
    # Pricing & catalog metadata (Single Source of Truth)
    price_tomans = Column(Integer, nullable=False, default=0, server_default="0")
    original_price_tomans = Column(Integer, nullable=False, default=0, server_default="0")
    discount_percent = Column(Integer, nullable=False, default=0, server_default="0")
    badge = Column(String(120), nullable=True)
    media_type = Column(String(20), nullable=False, default="hybrid", server_default="hybrid")
    content_kind = Column(String(30), nullable=False, default="lecture_session", server_default="lecture_session")
    tags_json = Column(JSON, nullable=True)

    # Metadata
    cover_image = Column(String(500), nullable=True)
    total_duration_hours = Column(Integer, default=0)
    is_published = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    category = relationship("Category", back_populates="courses")
    lessons = relationship("Lesson", back_populates="course", cascade="all, delete-orphan", order_by="Lesson.session_number")
    enrollments = relationship("Enrollment", back_populates="course", cascade="all, delete-orphan")
    favorited_by = relationship("UserFavorite", back_populates="course", cascade="all, delete-orphan")
    reviews = relationship("CourseReview", back_populates="course", cascade="all, delete-orphan")


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(String(50), primary_key=True, index=True)
    course_id = Column(String(50), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    session_number = Column(Integer, nullable=False)
    title_fa = Column(String(255), nullable=False)
    audio_url = Column(String(500), nullable=False)
    duration_seconds = Column(Integer, default=0)
    audio_size_mb = Column(String(20), default="0")
    is_free_sample = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    course = relationship("Course", back_populates="lessons")

    __table_args__ = (
        Index("ix_lessons_course_session", "course_id", "session_number"),
    )


class User(Base):
    __tablename__ = "users"

    id = Column(String(50), primary_key=True, index=True)
    mobile = Column(String(20), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=True)
    full_name = Column(String(100), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), default="student", index=True)  # 'student' | 'admin'
    wallet_balance = Column(String(50), default="0 تومان")
    avatar_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True)
    is_comment_banned = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    enrollments = relationship("Enrollment", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    favorites = relationship("UserFavorite", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    reviews = relationship("CourseReview", back_populates="user", cascade="all, delete-orphan")

    @property
    def phone(self) -> str:
        return self.mobile

    @phone.setter
    def phone(self, val: str):
        self.mobile = val

    phone = synonym("mobile", descriptor=property(phone.fget, phone.fset))

    def to_dict(
        self,
        access_token: Optional[str] = None,
        enrolled_courses_count: Optional[int] = None,
        enrolled_course_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Serializes user object for API responses and AuthContext session hydration.
        """
        if enrolled_course_ids is not None:
            course_ids = list(enrolled_course_ids)
        elif "enrollments" in self.__dict__ and self.enrollments is not None:
            course_ids = [
                e.course_id for e in self.enrollments
                if getattr(e, "status", "active") == "active"
            ]
        else:
            course_ids = []

        if enrolled_courses_count is not None:
            count = enrolled_courses_count
        elif course_ids:
            count = len(course_ids)
        elif "enrollments" in self.__dict__ and self.enrollments is not None:
            count = len(self.enrollments)
        else:
            count = 0

        data = {
            "id": self.id,
            "full_name": self.full_name or "",
            "phone": self.mobile,
            "email": self.email or "",
            "role": self.role or "student",
            "wallet_balance": self.wallet_balance or "0 تومان",
            "enrolled_courses_count": count,
            "enrolled_course_ids": course_ids,
            "avatar_url": self.avatar_url,
            "is_active": bool(self.is_active),
            "is_comment_banned": bool(getattr(self, "is_comment_banned", False)),
        }
        if access_token is not None:
            data["access_token"] = access_token
        return data


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_name = Column(String(100), default="مرورگر وب")
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(255), nullable=True)
    token_jti = Column(String(50), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_active_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    user = relationship("User", back_populates="sessions")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "device_name": self.device_name,
            "ip_address": self.ip_address,
            "token_jti": self.token_jti,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_active_at": self.last_active_at.isoformat() if self.last_active_at else None,
            "is_active": self.is_active,
        }


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course_enrollment"),
        Index("ix_enrollments_user_course", "user_id", "course_id"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    enrolled_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(20), default="active")

    user = relationship("User", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "enrolled_at": self.enrolled_at.isoformat() if self.enrolled_at else None,
            "status": self.status or "active",
        }


class UserFavorite(Base):
    __tablename__ = "user_favorites"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course_favorite"),
        Index("ix_user_favorites_user_course", "user_id", "course_id"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="favorites")
    course = relationship("Course", back_populates="favorited_by")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AnalyticsLog(Base):
    __tablename__ = "analytics_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String(50), index=True, nullable=False)  # 'play_audio', 'view_course', 'enroll'
    resource_id = Column(String(100), nullable=True, index=True)
    user_id = Column(String(50), nullable=True, index=True)
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(255), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)


class Order(Base):
    __tablename__ = "orders"

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    tracking_number = Column(String(50), unique=True, index=True, nullable=False)
    status = Column(String(30), default="processing", index=True)
    total_amount = Column(Integer, default=0)
    items_count = Column(Integer, default=1)
    shipping_address = Column(Text, nullable=True)
    postal_code = Column(String(20), nullable=True)
    recipient_name = Column(String(100), nullable=True)
    recipient_phone = Column(String(20), nullable=True)
    postal_barcode_24digit = Column(String(50), nullable=True, index=True)
    coupon_code = Column(String(50), nullable=True)
    discount_amount = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        items_data = []
        if "items" in self.__dict__ and self.items is not None:
            items_data = [item.to_dict() for item in self.items]
        return {
            "order_id": self.id,
            "user_id": self.user_id,
            "tracking_number": self.tracking_number,
            "status": self.status or "processing",
            "total_amount": self.total_amount,
            "items_count": self.items_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "postal_barcode_24digit": self.postal_barcode_24digit,
            "shipping_address": self.shipping_address,
            "postal_code": self.postal_code,
            "recipient_name": self.recipient_name,
            "recipient_phone": self.recipient_phone,
            "coupon_code": self.coupon_code,
            "discount_amount": self.discount_amount,
            "items": items_data,
        }


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(String(50), primary_key=True, index=True)
    order_id = Column(String(50), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    item_id = Column(String(50), nullable=False, index=True)
    item_type = Column(String(30), default="course", index=True)  # 'course' | 'book_digital' | 'book_print'
    title = Column(String(255), nullable=False)
    price = Column(Integer, default=0)
    quantity = Column(Integer, default=1)
    cover_image = Column(String(500), nullable=True)

    order = relationship("Order", back_populates="items")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "order_id": self.order_id,
            "item_id": self.item_id,
            "item_type": self.item_type,
            "title": self.title,
            "price": self.price,
            "quantity": self.quantity,
            "cover_image": self.cover_image,
        }


class BookModel(Base):
    __tablename__ = "books"

    id = Column(String(50), primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    subtitle = Column(String(255), nullable=True)
    author = Column(String(255), default="حجت الاسلام دکتر زنجیرزن حسینی")
    publisher = Column(String(255), default="انتشارات حیات")
    print_edition = Column(String(100), default="چاپ اول (گالینگور نفیس)")
    pages_count = Column(Integer, default=385)
    isbn = Column(String(50), default="978-622-02-1948-1")
    price = Column(String(50), default="۳۸۵,۰۰۰")
    physical_price = Column(String(50), default="۳۸۵,۰۰۰")
    price_tomans = Column(Integer, nullable=False, default=0, server_default="0")
    physical_price_tomans = Column(Integer, nullable=False, default=0, server_default="0")
    stock = Column(Integer, default=50)
    cover_image = Column(String(500), default="/images/book_cover_real.jpg")
    synopsis = Column(Text, nullable=True)
    is_coming_soon = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "subtitle": self.subtitle or "",
            "author": self.author,
            "publisher": self.publisher,
            "print_edition": self.print_edition,
            "pages_count": self.pages_count,
            "isbn": self.isbn,
            "price": self.price,
            "physical_price": self.physical_price,
            "price_tomans": int(self.price_tomans or 0),
            "physical_price_tomans": int(self.physical_price_tomans or 0),
            "stock": self.stock,
            "format": "نسخه چاپی و دیجیتال",
            "cover_image": self.cover_image,
            "sample_pdf_url": f"/sample-books/{self.id}.pdf",
            "fidibo_reader_url": f"/books/{self.id}",
            "synopsis": self.synopsis or "",
            "table_of_contents": [],
            "sample_reading": [],
        }


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", "chapter_id", name="uq_user_course_chapter_progress"),
        Index("ix_lesson_progress_user_course", "user_id", "course_id"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), nullable=False, index=True)
    chapter_id = Column(Integer, nullable=False)
    progress_percent = Column(Integer, default=0)
    last_pos_sec = Column(Integer, default=0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": True,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "chapter_id": self.chapter_id,
            "progress_percent": self.progress_percent,
            "last_pos_sec": self.last_pos_sec,
            "updated_at": self.updated_at.isoformat() if self.updated_at else datetime.utcnow().isoformat(),
        }


class StudyNote(Base):
    __tablename__ = "study_notes"

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), nullable=False, index=True)
    chapter_id = Column(Integer, default=1)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    timestamp_sec = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "chapter_id": self.chapter_id,
            "title": self.title,
            "content": self.content,
            "timestamp_sec": self.timestamp_sec,
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class QADiscussion(Base):
    __tablename__ = "qa_discussions"

    id = Column(String(50), primary_key=True, index=True)
    course_id = Column(String(50), nullable=False, index=True)
    chapter_id = Column(Integer, default=1)
    user_id = Column(String(50), nullable=True, index=True)
    user_name = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    question_text = Column(Text, nullable=False)
    answer_text = Column(Text, nullable=True)
    is_resolved = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "course_id": self.course_id,
            "chapter_id": self.chapter_id,
            "user_name": self.user_name,
            "title": self.title,
            "question_text": self.question_text,
            "answer_text": self.answer_text,
            "is_resolved": self.is_resolved,
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class Coupon(Base):
    __tablename__ = "coupons"

    code = Column(String(50), primary_key=True, index=True)
    discount_percent = Column(Integer, nullable=False)
    max_uses = Column(Integer, default=100)
    used_count = Column(Integer, default=0, nullable=False, server_default="0")
    reserved_count = Column(Integer, default=0, nullable=False, server_default="0")
    expires_at = Column(String(50), nullable=True)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "discount_percent": self.discount_percent,
            "max_uses": self.max_uses,
            "used_count": int(self.used_count or 0),
            "reserved_count": int(self.reserved_count or 0),
            "expires_at": self.expires_at,
            "active": bool(self.is_active),
            "is_active": bool(self.is_active),
        }


class CouponReservation(Base):
    __tablename__ = "coupon_reservations"
    __table_args__ = (
        UniqueConstraint("order_id", name="uq_coupon_res_order"),
    )

    id = Column(String(64), primary_key=True)
    coupon_code = Column(String(50), ForeignKey("coupons.code", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(50), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(50), nullable=True)
    authority = Column(String(120), nullable=True, index=True)
    status = Column(String(24), nullable=False, default="reserved", index=True)  # reserved | committed | released
    expires_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Certificate(Base):
    __tablename__ = "certificates"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_cert_user_course"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), nullable=False, index=True)
    certificate_code = Column(String(60), unique=True, index=True, nullable=False)
    score = Column(String(50), default="عالی (۱۰۰ از ۱۰۰)")
    issued_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "certificate_code": self.certificate_code,
            "score": self.score,
            "issued_at": self.issued_at.isoformat() if self.issued_at else datetime.utcnow().isoformat(),
        }


class Subscriber(Base):
    __tablename__ = "subscribers"

    id = Column(String(50), primary_key=True, index=True)
    contact = Column(String(120), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "contact": self.contact,
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"
    __table_args__ = (
        Index(
            "uq_payment_active_order",
            "order_id",
            unique=True,
            postgresql_where=text("status IN ('initiating', 'pending', 'verifying', 'needs_reconciliation', 'paid')"),
            sqlite_where=text("status IN ('initiating', 'pending', 'verifying', 'needs_reconciliation', 'paid')"),
        ),
        Index(
            "ix_payment_tx_reconcile",
            "status",
            "next_reconcile_at",
            "lease_expires_at",
        ),
    )

    authority = Column(String(100), primary_key=True, index=True)
    order_id = Column(String(50), nullable=False, index=True)
    user_id = Column(String(50), nullable=True, index=True)
    gateway = Column(String(50), default="zarinpal")
    amount = Column(Integer, nullable=False, default=0)
    return_url = Column(String(500), nullable=False)
    status = Column(
        String(30), nullable=False, default="pending", index=True
    )  # initiating | pending | verifying | needs_reconciliation | paid | failed
    reference_id = Column(String(100), nullable=True, index=True)
    tracking_code = Column(String(100), nullable=True, unique=True, index=True)
    card_mask = Column(String(50), nullable=True)
    lease_token = Column(String(64), nullable=True)
    lease_expires_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    gateway_status = Column(String(40), nullable=True)
    last_error = Column(Text, nullable=True)
    reconcile_attempts = Column(Integer, nullable=False, default=0, server_default="0")
    next_reconcile_at = Column(DateTime, nullable=True)
    needs_refund = Column(Boolean, nullable=False, default=False, server_default="0")
    refund_reason = Column(Text, nullable=True)
    resolved_by_admin_id = Column(String(50), nullable=True)
    admin_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime, nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "authority": self.authority,
            "payment_token": self.authority,
            "order_id": self.order_id,
            "user_id": self.user_id,
            "gateway": self.gateway,
            "amount": self.amount,
            "return_url": self.return_url,
            "status": self.status,
            "reference_id": self.reference_id,
            "tracking_code": self.tracking_code,
            "card_mask": self.card_mask,
            "lease_expires_at": self.lease_expires_at.isoformat() if self.lease_expires_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "gateway_status": self.gateway_status,
            "last_error": self.last_error,
            "reconcile_attempts": int(self.reconcile_attempts or 0),
            "next_reconcile_at": self.next_reconcile_at.isoformat() if self.next_reconcile_at else None,
            "needs_refund": bool(self.needs_refund),
            "refund_reason": self.refund_reason,
            "resolved_by_admin_id": self.resolved_by_admin_id,
            "admin_note": self.admin_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
        }


class SiteConfig(Base):
    __tablename__ = "site_configs"

    key = Column(String(100), primary_key=True, index=True)
    value_json = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        try:
            val = json.loads(self.value_json)
        except Exception:
            val = self.value_json
        return {
            "key": self.key,
            "value": val,
            "updated_at": self.updated_at.isoformat() if self.updated_at else datetime.utcnow().isoformat(),
        }


class ArticleModel(Base):
    __tablename__ = "articles"

    id = Column(String(50), primary_key=True, index=True)
    slug = Column(String(100), unique=True, index=True, nullable=False)
    title_fa = Column(String(255), nullable=False)
    title_ar = Column(String(255), nullable=True)
    title_en = Column(String(255), nullable=True)
    category_fa = Column(String(100), default="فلسفه")
    category_ar = Column(String(100), nullable=True)
    category_en = Column(String(100), nullable=True)
    read_time_fa = Column(String(50), default="۱۰ دقیقه مطالعه")
    read_time_ar = Column(String(50), nullable=True)
    read_time_en = Column(String(50), nullable=True)
    publish_date_fa = Column(String(50), default="۱۴۰۳")
    publish_date_ar = Column(String(50), nullable=True)
    publish_date_en = Column(String(50), nullable=True)
    abstract_fa = Column(Text, nullable=True)
    abstract_ar = Column(Text, nullable=True)
    abstract_en = Column(Text, nullable=True)
    content_fa = Column(Text, nullable=True)
    content_ar = Column(Text, nullable=True)
    content_en = Column(Text, nullable=True)
    pdf_url = Column(String(500), nullable=True)
    author = Column(String(255), default="حجت الاسلام دکتر زنجیرزن حسینی")
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "slug": self.slug,
            "title": self.title_fa,
            "title_fa": self.title_fa,
            "title_ar": self.title_ar or self.title_fa,
            "title_en": self.title_en or self.title_fa,
            "category": self.category_fa,
            "category_fa": self.category_fa,
            "category_ar": self.category_ar or self.category_fa,
            "category_en": self.category_en or self.category_fa,
            "readTime": self.read_time_fa,
            "readTime_fa": self.read_time_fa,
            "readTime_ar": self.read_time_ar or self.read_time_fa,
            "readTime_en": self.read_time_en or self.read_time_fa,
            "publishDate": self.publish_date_fa,
            "publishDate_fa": self.publish_date_fa,
            "publishDate_ar": self.publish_date_ar or self.publish_date_fa,
            "publishDate_en": self.publish_date_en or self.publish_date_fa,
            "abstract": self.abstract_fa or "",
            "abstract_fa": self.abstract_fa or "",
            "abstract_ar": self.abstract_ar or self.abstract_fa or "",
            "abstract_en": self.abstract_en or self.abstract_fa or "",
            "content_fa": self.content_fa or "",
            "content_ar": self.content_ar or "",
            "content_en": self.content_en or "",
            "pdf_url": self.pdf_url or "",
            "author": self.author,
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class CourseReview(Base):
    __tablename__ = "course_reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course_review"),
        Index("ix_reviews_course_created", "course_id", "created_at"),
    )

    id = Column(String(50), primary_key=True, index=True)
    course_id = Column(String(50), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = Column(Integer, nullable=False)  # 1 to 5
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="reviews")
    course = relationship("Course", back_populates="reviews")

    def to_dict(self, include_pii: bool = False) -> Dict[str, Any]:
        user_name = "دانشجوی حیات"
        user_phone = ""
        user_avatar = None
        is_user_banned = False
        if "user" in self.__dict__ and self.user is not None:
            user_name = self.user.full_name or user_name
            user_phone = self.user.mobile or ""
            user_avatar = self.user.avatar_url
            is_user_banned = bool(getattr(self.user, "is_comment_banned", False))

        course_title = self.course_id
        if "course" in self.__dict__ and self.course is not None:
            course_title = self.course.title_fa or course_title

        payload: Dict[str, Any] = {
            "id": self.id,
            "course_id": self.course_id,
            "course_title": course_title,
            "user_name": user_name,
            "user_avatar": user_avatar,
            "rating": self.rating,
            "comment": self.comment,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_pii:
            payload["user_id"] = self.user_id
            payload["user_phone"] = user_phone
            payload["is_user_banned"] = is_user_banned
        return payload


class StudentNotification(Base):
    __tablename__ = "student_notifications"
    __table_args__ = (
        Index("ix_notif_user_created", "user_id", "created_at"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    course_id = Column(String(50), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    channel = Column(String(30), default="in_app")  # in_app, sms, both
    scheduled_for = Column(String(120), nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "title": self.title,
            "message": self.message,
            "channel": self.channel,
            "scheduled_for": self.scheduled_for,
            "is_read": bool(self.is_read),
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class Quiz(Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        UniqueConstraint("course_id", "chapter_id", name="uq_quiz_course_chapter"),
    )

    id = Column(String(80), primary_key=True, index=True)
    course_id = Column(String(120), nullable=False, index=True)
    chapter_id = Column(Integer, nullable=False)
    title = Column(String(255), nullable=False)
    pass_threshold = Column(Integer, default=70, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    questions = relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.order_index",
    )


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(String(80), primary_key=True, index=True)
    quiz_id = Column(String(80), ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    question_key = Column(String(64), nullable=False)
    order_index = Column(Integer, default=0, nullable=False)
    question_text = Column(Text, nullable=False)
    options_json = Column(JSON, nullable=False)
    correct_index = Column(Integer, nullable=False)
    explanation = Column(Text, default="", nullable=False)

    quiz = relationship("Quiz", back_populates="questions")


class QuizSubmission(Base):
    __tablename__ = "quiz_submissions"
    __table_args__ = (
        Index("ix_quiz_user_course_chap", "user_id", "course_id", "chapter_id"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), nullable=False, index=True)
    chapter_id = Column(Integer, nullable=False)
    score_percent = Column(Integer, nullable=False)
    passed = Column(Boolean, default=False, nullable=False)
    answers_json = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "chapter_id": self.chapter_id,
            "score_percent": self.score_percent,
            "passed": bool(self.passed),
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class AIChatThread(Base):
    __tablename__ = "ai_chat_threads"
    __table_args__ = (
        Index("ix_ai_threads_user_updated", "user_id", "updated_at"),
    )

    id = Column(String(50), primary_key=True, index=True)
    user_id = Column(String(50), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    course_id = Column(String(50), nullable=True, index=True)
    title = Column(String(255), nullable=False, default="گفتگوی جدید")
    mode = Column(String(30), default="standard", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = relationship(
        "AIChatMessage",
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="AIChatMessage.created_at",
    )

    def to_dict(self, include_messages: bool = False) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "id": self.id,
            "user_id": self.user_id,
            "course_id": self.course_id,
            "title": self.title,
            "mode": self.mode or "standard",
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
            "updated_at": self.updated_at.isoformat() if self.updated_at else datetime.utcnow().isoformat(),
        }
        if "messages" in self.__dict__ and self.messages is not None:
            data["message_count"] = len(self.messages)
            if include_messages:
                data["messages"] = [m.to_dict() for m in self.messages]
        elif include_messages:
            data["message_count"] = 0
            data["messages"] = []
        return data


class AIChatMessage(Base):
    __tablename__ = "ai_chat_messages"
    __table_args__ = (
        Index("ix_ai_messages_thread_created", "thread_id", "created_at"),
    )

    id = Column(String(50), primary_key=True, index=True)
    thread_id = Column(String(50), ForeignKey("ai_chat_threads.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # 'user' | 'assistant'
    content = Column(Text, nullable=False)
    citations_json = Column(JSON, nullable=True)
    followups_json = Column(JSON, nullable=True)
    mode = Column(String(30), default="standard", nullable=False)
    agent_trace_json = Column(JSON, nullable=True)
    feedback = Column(String(10), nullable=True)  # 'up' | 'down' | None
    created_at = Column(DateTime, default=datetime.utcnow)

    thread = relationship("AIChatThread", back_populates="messages")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "thread_id": self.thread_id,
            "role": self.role,
            "content": self.content,
            "citations": self.citations_json or [],
            "suggested_followups": self.followups_json or [],
            "mode": self.mode or "standard",
            "agent_trace": self.agent_trace_json or [],
            "feedback": self.feedback,
            "created_at": self.created_at.isoformat() if self.created_at else datetime.utcnow().isoformat(),
        }


class VectorDocument(Base):
    __tablename__ = "vector_documents"
    __table_args__ = (
        Index("ix_vector_docs_course_subject", "course_id", "subject"),
    )

    id = Column(String(100), primary_key=True, index=True)
    course_id = Column(String(50), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    source = Column(String(255), nullable=False)
    page_or_session = Column(String(255), nullable=True)
    media_type = Column(String(20), default="text", nullable=False)
    start_sec = Column(Integer, nullable=True)
    end_sec = Column(Integer, nullable=True)
    timestamp_label = Column(String(50), nullable=True)
    subject = Column(String(100), nullable=True, index=True)
    keywords_json = Column(JSON, nullable=True)
    snippet = Column(Text, nullable=False)
    followups_json = Column(JSON, nullable=True)
    embedding_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_chunk_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "course_id": self.course_id,
            "title": self.title,
            "source": self.source,
            "page_or_session": self.page_or_session or "",
            "media_type": self.media_type or "text",
            "start_sec": self.start_sec,
            "end_sec": self.end_sec,
            "timestamp_label": self.timestamp_label,
            "subject": self.subject or "",
            "keywords": self.keywords_json or [],
            "snippet": self.snippet,
            "followups": self.followups_json or [],
            "embedding": self.embedding_json,
        }


class BackgroundJob(Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        Index("ix_bg_jobs_queue_status", "queue_name", "status"),
        Index("ix_bg_jobs_status_lease", "status", "lease_expires_at"),
    )

    id = Column(String(100), primary_key=True, index=True)
    queue_name = Column(String(80), nullable=False, index=True)
    task_name = Column(String(120), nullable=False, index=True)
    idempotency_key = Column(String(200), unique=True, nullable=True, index=True)
    payload_json = Column(JSON, nullable=False, default=dict)
    status = Column(String(30), nullable=False, default="pending", index=True)  # pending | running | completed | failed | dlq
    attempts = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=5)
    last_error = Column(Text, nullable=True)
    result_json = Column(JSON, nullable=True)
    correlation_id = Column(String(100), nullable=True, index=True)
    locked_at = Column(DateTime, nullable=True, index=True)
    lease_expires_at = Column(DateTime, nullable=True, index=True)
    locked_by = Column(String(120), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    next_retry_at = Column(DateTime, nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "job_id": self.id,
            "queue_name": self.queue_name,
            "task_name": self.task_name,
            "idempotency_key": self.idempotency_key,
            "payload": self.payload_json or {},
            "status": self.status,
            "attempts": self.attempts,
            "max_retries": self.max_retries,
            "last_error": self.last_error,
            "result": self.result_json,
            "correlation_id": self.correlation_id,
            "locked_at": self.locked_at.isoformat() if self.locked_at else None,
            "lease_expires_at": self.lease_expires_at.isoformat() if self.lease_expires_at else None,
            "locked_by": self.locked_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "next_retry_at": self.next_retry_at.isoformat() if self.next_retry_at else None,
        }


class SessionSummary(Base):
    __tablename__ = "session_summaries"

    id = Column(String(120), primary_key=True, index=True)  # "{course_id}:{chapter_id}"
    course_id = Column(String(50), nullable=False, index=True)
    chapter_id = Column(Integer, nullable=False, index=True)
    chapter_title = Column(String(255), nullable=False)
    summary_fa = Column(Text, nullable=False)
    subtitles_json = Column(JSON, nullable=False, default=list)
    transcript_length = Column(Integer, nullable=False, default=0)
    auto_indexed = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "course_id": self.course_id,
            "chapter_id": self.chapter_id,
            "chapter_title": self.chapter_title,
            "summary_fa": self.summary_fa,
            "subtitles": self.subtitles_json or [],
            "transcript_length": self.transcript_length,
            "auto_indexed": self.auto_indexed,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        Index("ix_outbox_status_created", "status", "created_at"),
        Index("ix_outbox_status_lease", "status", "lease_expires_at"),
    )

    id = Column(String(100), primary_key=True, index=True)
    event_type = Column(String(100), nullable=False, index=True)
    aggregate_type = Column(String(80), nullable=False, index=True)
    aggregate_id = Column(String(100), nullable=False, index=True)
    idempotency_key = Column(String(200), unique=True, nullable=False, index=True)
    payload_json = Column(JSON, nullable=False, default=dict)
    status = Column(String(30), nullable=False, default="pending", index=True)  # pending | publishing | published | failed | dlq
    attempts = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    locked_at = Column(DateTime, nullable=True, index=True)
    lease_expires_at = Column(DateTime, nullable=True, index=True)
    last_attempt_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    published_at = Column(DateTime, nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "aggregate_type": self.aggregate_type,
            "aggregate_id": self.aggregate_id,
            "idempotency_key": self.idempotency_key,
            "payload": self.payload_json or {},
            "status": self.status,
            "attempts": self.attempts,
            "last_error": self.last_error,
            "locked_at": self.locked_at.isoformat() if self.locked_at else None,
            "lease_expires_at": self.lease_expires_at.isoformat() if self.lease_expires_at else None,
            "last_attempt_at": self.last_attempt_at.isoformat() if self.last_attempt_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "published_at": self.published_at.isoformat() if self.published_at else None,
        }




