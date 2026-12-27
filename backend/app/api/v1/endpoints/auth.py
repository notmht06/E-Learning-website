"""
Authentication & User Identity API Endpoints with Live DB Transactions.
Complies with BACKEND_SYSTEM_DESIGN.md (Performance Engine & Security Guardian).
"""
from fastapi import APIRouter, HTTPException, Depends, Request, UploadFile, File
import os
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
import logging
logger = logging.getLogger("platform.auth")

from backend.app.models.database import get_db
from backend.app.schemas.auth import (
    UserRegisterRequest,
    RegisterInitResponse,
    UserLoginRequest,
    OTPRequest,
    OTPVerifyRequest,
    UserResponse,
    UserProfileUpdate,
)
from backend.app.services.auth_service import auth_service
from backend.app.api.deps import get_current_user
from backend.app.core.exceptions import AppException

router = APIRouter()


@router.post("/register", response_model=RegisterInitResponse, summary="Initiate OTP-verified student registration")
async def register(req: UserRegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Validates registration fields, stores a temporary expiring registration bound to a unique
    registration_token in Redis (NO database User row or access_token before OTP verification),
    and dispatches a 6-digit OTP via SMS.
    """
    try:
        return await auth_service.initiate_registration(
            full_name=req.full_name,
            phone=req.phone,
            password=req.password,
            db=db,
        )
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post("/login", response_model=UserResponse, summary="Log in with phone and password")
async def login(req: UserLoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Authenticates user credentials and issues a secure JWT bearer session.
    """
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    try:
        return await auth_service.authenticate_user(
            phone=req.phone,
            password=req.password,
            db=db,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post("/otp/send", summary="Request OTP verification code")
async def send_otp(req: OTPRequest, db: AsyncSession = Depends(get_db)):
    """
    Dispatches a 6-digit one-time password code to the specified Iranian mobile number.
    Blocks passwordless OTP login for administrator accounts and deactivated accounts.
    """
    from sqlalchemy import select
    from backend.app.models.models import User

    clean_phone = auth_service.normalize_phone(req.phone)
    try:
        await auth_service.enforce_otp_send_limit(clean_phone)
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    from backend.app.core.redis_client import redis_service
    from backend.app.core.config import settings
    from backend.app.core.sms_provider import sms_provider
    import time

    user_res = await db.execute(select(User.role, User.is_active).where(User.mobile == clean_phone))
    user_row = user_res.first()
    if user_row:
        role_val, is_active_val = user_row[0], user_row[1]
        if role_val == "admin" or not is_active_val:
            # Uniform response prevents enumerating admin or deactivated accounts.
            # No OTP is stored and no SMS is dispatched; _verify_otp_tx still enforces 403.
            return {
                "success": True,
                "phone": clean_phone,
                "expires_in_seconds": settings.OTP_EXPIRE_SECONDS,
                "message": auth_service.GENERIC_OTP_MESSAGE,
            }

    res, code = auth_service.create_otp_response(clean_phone)
    try:
        await redis_service.set(f"otp:{clean_phone}", code, ex=settings.OTP_EXPIRE_SECONDS)
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    if settings.ENVIRONMENT != "production":
        auth_service.pending_otps[clean_phone] = (code, time.time() + settings.OTP_EXPIRE_SECONDS)
    sms_res = await sms_provider.send_otp_sms(clean_phone, code)
    if not sms_res.get("dispatched"):
        try:
            await redis_service.delete(f"otp:{clean_phone}")
        except AppException as cleanup_exc:
            logger.warning("Could not delete OTP key after SMS failure for %s: %s", clean_phone, cleanup_exc)
        if settings.ENVIRONMENT != "production":
            auth_service.pending_otps.pop(clean_phone, None)
        raise HTTPException(
            status_code=503,
            detail="ارسال پیامک کد تأیید با خطا مواجه شد. لطفاً لحظاتی دیگر تلاش فرمایید.",
        )
    return res


@router.post("/otp/verify", response_model=UserResponse, summary="Verify OTP and establish session")
async def verify_otp(req: OTPVerifyRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Validates the submitted OTP and returns user profile with JWT access token.
    """
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    try:
        return await auth_service.verify_otp(
            phone=req.phone,
            code=req.code,
            full_name=req.full_name,
            password=req.password,
            registration_token=req.registration_token,
            db=db,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except IntegrityError:
        raise HTTPException(status_code=400, detail="خطا در یکپارچگی داده‌های کاربر.")


@router.get("/me", response_model=UserResponse, summary="Get current authenticated user profile")
async def get_me(user: dict = Depends(get_current_user)):
    """
    Retrieves the currently authenticated user session.
    """
    return user


@router.post("/logout", summary="Revoke current JWT device session")
async def logout(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Revokes the active JWT session JTI in database and Redis.
    """
    jti = user.get("jti")
    if jti:
        from backend.app.services.session_service import session_service
        await session_service.revoke_session_by_jti(db=db, user_id=user["id"], jti=jti)
    return {"success": True}


@router.put("/profile", response_model=UserResponse, summary="Update user profile")
async def update_profile(
    req: UserProfileUpdate,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Updates profile details including full name, email, and avatar URI.
    """
    try:
        return await auth_service.update_profile(
            user_id=user["id"],
            full_name=req.full_name,
            email=req.email,
            avatar_url=req.avatar_url,
            password=req.password,
            current_password=req.current_password,
            db=db,
        )
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except IntegrityError:
        raise HTTPException(status_code=400, detail="ایمیل یا مشخصات وارد شده تکراری است.")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@router.post("/avatar", summary="Upload student profile avatar image")
async def upload_avatar(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Allows authenticated students to upload and set their personal profile avatar.
    Validates real magic bytes, rejects SVG/HTML/script payloads, and ignores client Content-Type.
    """
    from backend.app.core.file_validation import validate_image_upload

    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise AppException(
            "فرمت تصویر نامعتبر است. تنها فایل‌های JPG، PNG و WEBP پشتیبانی می‌شوند.",
            status_code=400,
        )

    max_bytes = 5 * 1024 * 1024
    chunk_size = 1024 * 1024
    chunks = []
    total_bytes = 0
    canonical_mime = ""

    try:
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            if total_bytes == 0:
                ext, canonical_mime = validate_image_upload(file.filename or "", chunk)
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                raise AppException(
                    "حجم تصویر نمایه بیش از سقف مجاز (۵ مگابایت) است.",
                    code="PAYLOAD_TOO_LARGE",
                    status_code=413,
                )
            chunks.append(chunk)

        if total_bytes == 0:
            raise AppException("فایل تصویر خالی است.", code="EMPTY_FILE", status_code=400)

        safe_name = f"avatar_{user['id']}_{uuid.uuid4().hex[:8]}{ext}"
        file_bytes = b"".join(chunks)

        from backend.app.services.storage_service import storage_service
        file_url = storage_service.upload_file(
            file_bytes=file_bytes,
            filename=f"public/{safe_name}",
            content_type=canonical_mime,
            private=False,
        )

        updated_user = await auth_service.update_profile(
            user_id=user["id"],
            avatar_url=file_url,
            db=db,
        )

        return {
            "success": True,
            "avatar_url": file_url,
            "user": updated_user,
        }
    except AppException:
        raise
    except Exception as exc:
        raise AppException(
            f"خطا در بارگذاری تصویر نمایه: {str(exc)}",
            code="AVATAR_UPLOAD_ERROR",
            status_code=500,
        )



import uuid
from pydantic import BaseModel, Field
from sqlalchemy import select
from backend.app.models.models import Subscriber


class SubscribeRequest(BaseModel):
    contact: str = Field(..., min_length=3, max_length=120, example="09123456789")


@router.post("/subscribe", summary="Subscribe phone or email to lecture notifications")
async def subscribe_dispatch(req: SubscribeRequest, db: AsyncSession = Depends(get_db)):
    clean_contact = req.contact.strip()
    stmt = select(Subscriber).where(Subscriber.contact == clean_contact)
    res = await db.execute(stmt)
    existing = res.scalar_one_or_none()
    if not existing:
        try:
            sub = Subscriber(
                id=f"sub-{uuid.uuid4().hex[:8]}",
                contact=clean_contact,
            )
            db.add(sub)
            await db.flush()
        except IntegrityError as exc:
            logger.info("Subscriber already registered during concurrent request: %s", exc)
    return {
        "success": True,
        "contact": clean_contact,
        "message": "اطلاعات شما با موفقیت در خبرنامه علمی حیات ثبت شد.",
    }


from backend.app.services.session_service import session_service


@router.get("/sessions", summary="List active concurrent devices for current user")
async def get_active_sessions(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from backend.app.core.config import settings
    sessions = await session_service.get_user_active_sessions(db=db, user_id=user["id"])
    current_jti = user.get("jti")
    for s in sessions:
        s["is_current"] = (s.get("token_jti") == current_jti) if current_jti else False
        s.pop("token_jti", None)
    return {
        "max_concurrent_devices": settings.MAX_CONCURRENT_DEVICES,
        "active_count": len(sessions),
        "sessions": sessions,
    }


@router.delete("/sessions/{session_id}", summary="Revoke a specific device session")
async def revoke_session(
    session_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    revoked = await session_service.revoke_user_session(
        db=db, user_id=user["id"], session_id=session_id
    )
    if not revoked:
        raise HTTPException(status_code=404, detail="نشست مورد نظر یافت نشد.")
    return {"success": True, "session_id": session_id}

