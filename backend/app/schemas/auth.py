"""
Authentication and user identity Pydantic models.
"""
from typing import Optional, List, Any
from pydantic import BaseModel, Field, field_validator


def normalize_phone_digits(val: Any) -> str:
    if not val:
        return ""
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    cleaned = str(val).strip().translate(trans)
    if cleaned.startswith("+98"):
        cleaned = "0" + cleaned[3:]
    elif cleaned.startswith("0098"):
        cleaned = "0" + cleaned[4:]
    return cleaned


def normalize_code_digits(val: Any) -> str:
    if not val:
        return ""
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    return str(val).strip().translate(trans)


class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., example="Ali Mousavi")
    phone: str = Field(..., pattern=r"^09[0-9]{9}$", example="09123456789")
    password: str = Field(..., min_length=6, example="Secret1234")

    @field_validator("phone", mode="before")
    @classmethod
    def clean_phone(cls, v: Any) -> str:
        return normalize_phone_digits(v)


class UserLoginRequest(BaseModel):
    phone: str = Field(..., example="09123456789")
    email: Optional[str] = Field(None, example="ali@example.com")
    password: str = Field(..., example="Secret1234")

    @field_validator("phone", mode="before")
    @classmethod
    def clean_phone(cls, v: Any) -> str:
        return normalize_phone_digits(v)


class OTPRequest(BaseModel):
    phone: str = Field(..., pattern=r"^09[0-9]{9}$", example="09123456789")

    @field_validator("phone", mode="before")
    @classmethod
    def clean_phone(cls, v: Any) -> str:
        return normalize_phone_digits(v)


class OTPVerifyRequest(BaseModel):
    phone: str = Field(..., example="09123456789")
    email: Optional[str] = Field(None, example="ali@example.com")
    code: str = Field(..., min_length=4, max_length=6, example="123456")
    full_name: Optional[str] = Field(None, example="Ali Mousavi")
    password: Optional[str] = Field(None, min_length=6, example="Secret1234")
    registration_token: Optional[str] = Field(None, description="توکن موقت ثبت‌نام برای اتصال امن رمز عبور به کد تأیید")

    @field_validator("phone", mode="before")
    @classmethod
    def clean_phone(cls, v: Any) -> str:
        return normalize_phone_digits(v)

    @field_validator("code", mode="before")
    @classmethod
    def clean_code(cls, v: Any) -> str:
        return normalize_code_digits(v)


class UserProfileUpdate(BaseModel):
    password: Optional[str] = Field(None, min_length=6, description="کلمه عبور جدید")
    current_password: Optional[str] = Field(None, description="کلمه عبور فعلی")
    full_name: Optional[str] = Field(None, example="Ali Mousavi")
    email: Optional[str] = Field(None, example="ali@example.com")
    avatar_url: Optional[str] = Field(None, example="https://zanjirzanhosseini.ir/media/public/avatars/user.jpg")


class UserResponse(BaseModel):
    id: str = Field(..., example="usr-140301")
    full_name: str = Field(..., example="Ali Mousavi")
    phone: str = Field(..., example="09123456789")
    email: Optional[str] = Field(None, example="ali@example.com")
    role: str = Field(..., example="student")
    wallet_balance: str = Field(..., example="0 تومان")
    enrolled_courses_count: int = Field(0, example=2)
    enrolled_course_ids: List[str] = Field(default_factory=list, example=["course-mabadi-mantiq"])
    access_token: Optional[str] = None
    is_comment_banned: bool = Field(default=False)
    avatar_url: Optional[str] = Field(None, example="https://zanjirzanhosseini.ir/media/public/avatars/user.jpg")


class RegisterInitResponse(BaseModel):
    success: bool = True
    otp_required: bool = True
    registration_token: str
    phone: str
    expires_in_seconds: int
    message: str
    mock_code: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int = 604800


class StudentActivityPoint(BaseModel):
    id: str
    label: str
    value: float


class StudentCourseProgressItem(BaseModel):
    course_id: str
    total_chapters: int
    completed_chapters: int
    progress_percent: int
    last_chapter_id: Optional[int] = None
    last_chapter_title: Optional[str] = None
    last_pos_sec: int = 0
    updated_at: Optional[str] = None


class StudentOverviewResponse(BaseModel):
    enrolled_courses_count: int = 0
    overall_progress_percent: int = 0
    notes_count: int = 0
    paid_orders_count: int = 0
    certificates_count: int = 0
    courses_progress: List[StudentCourseProgressItem] = Field(default_factory=list)
    activity_today: List[StudentActivityPoint] = Field(default_factory=list)
    activity_7days: List[StudentActivityPoint] = Field(default_factory=list)
    activity_30days: List[StudentActivityPoint] = Field(default_factory=list)
