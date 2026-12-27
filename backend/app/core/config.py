"""
Application configuration module.
Loads environment variables and global settings using Pydantic.
Complies with BACKEND_SYSTEM_DESIGN.md (backend-skill quality standards).
"""
import os
import secrets
from typing import List, Any, Optional
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    PROJECT_NAME: str = "پایگاه علمی و معرفتی حجت الاسلام دکتر زنجیرزن حسینی"
    SCHOLAR_NAME_FA: str = "حجت الاسلام دکتر زنجیرزن حسینی"
    VERSION: str = "3.0.0"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")  # development | production
    DOMAIN: str = os.getenv("DOMAIN", "zanjirzanhosseini.ir").strip()
    SITE_URL: str = os.getenv("SITE_URL", f"https://{os.getenv('DOMAIN', 'zanjirzanhosseini.ir').strip()}").rstrip("/")
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = os.getenv("SECRET_KEY") or os.getenv("JWT_SECRET") or ""
    ALGORITHM: str = "HS256"
    ADMIN_INITIAL_MOBILE: str = os.getenv("ADMIN_INITIAL_MOBILE", "")
    TESTING: bool = os.getenv("TESTING", "0") in ("1", "true", "True")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    DRM_TOKEN_EXPIRE_MINUTES: int = 15  # 15 minutes short-lived tokens for DRM audio streaming
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./zanjirzan_platform.db")
    SYNC_DATABASE_URL: str = os.getenv("SYNC_DATABASE_URL", "sqlite:///./zanjirzan_platform.db")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    RABBITMQ_URL: str = os.getenv("RABBITMQ_URL") or "amqp://guest:guest@localhost:5672/%2F"
    QUEUE_BACKEND: str = os.getenv("QUEUE_BACKEND", "auto")  # auto | rabbitmq | in_process
    MAX_CONCURRENT_DEVICES: int = int(os.getenv("MAX_CONCURRENT_DEVICES", "3"))

    # OTP & SMS Gateway Settings
    OTP_MODE: str = "production" if os.getenv("ENVIRONMENT", "development") == "production" else os.getenv("OTP_MODE", "development")  # development | production
    OTP_EXPIRE_SECONDS: int = int(os.getenv("OTP_EXPIRE_SECONDS", "120"))
    OTP_MAX_ATTEMPTS: int = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
    OTP_RESEND_COOLDOWN_SECONDS: int = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
    OTP_DAILY_LIMIT_PER_PHONE: int = int(os.getenv("OTP_DAILY_LIMIT_PER_PHONE", "10"))
    SMS_PROVIDER: str = os.getenv("SMS_PROVIDER", "console")  # console | kavenegar | smsir
    KAVENEGAR_API_KEY: str = os.getenv("KAVENEGAR_API_KEY", "")
    KAVENEGAR_TEMPLATE: str = os.getenv("KAVENEGAR_TEMPLATE", "daralhikmah-verify")
    KAVENEGAR_SENDER: str = os.getenv("KAVENEGAR_SENDER", "")
    KAVENEGAR_REMINDER_TEMPLATE: str = os.getenv("KAVENEGAR_REMINDER_TEMPLATE", "")
    SMSIR_API_KEY: str = os.getenv("SMSIR_API_KEY", "")
    SMSIR_LINE_NUMBER: str = os.getenv("SMSIR_LINE_NUMBER", "")
    SMSIR_OTP_TEMPLATE_ID: str = os.getenv("SMSIR_OTP_TEMPLATE_ID", "")
    SMSIR_OTP_PARAM_NAME: str = os.getenv("SMSIR_OTP_PARAM_NAME", "CODE")
    SMSIR_REMINDER_TEMPLATE_ID: str = os.getenv("SMSIR_REMINDER_TEMPLATE_ID", "")
    SMSIR_REMINDER_PARAM_COURSE: str = os.getenv("SMSIR_REMINDER_PARAM_COURSE", "COURSE")
    SMSIR_REMINDER_PARAM_TIME: str = os.getenv("SMSIR_REMINDER_PARAM_TIME", "TIME")
    # Payment Gateway & Shaparak Settings
    PAYMENT_MODE: str = os.getenv("PAYMENT_MODE", "sandbox")  # sandbox | production
    ZARINPAL_MERCHANT_ID: str = os.getenv("ZARINPAL_MERCHANT_ID", "zarinpal-sandbox-merchant-1403")
    ZARINPAL_SANDBOX_ONLINE: bool = os.getenv("ZARINPAL_SANDBOX_ONLINE", "false").lower() in ("1", "true", "yes")
    PAYMENT_AUTHORITY_TTL_SECONDS: int = int(os.getenv("PAYMENT_AUTHORITY_TTL_SECONDS", "900"))
    PAYMENT_INIT_LEASE_SECONDS: int = int(os.getenv("PAYMENT_INIT_LEASE_SECONDS", "30"))
    PAYMENT_VERIFY_LEASE_SECONDS: int = int(os.getenv("PAYMENT_VERIFY_LEASE_SECONDS", "60"))
    PAYMENT_RECONCILE_INTERVAL_SECONDS: int = int(os.getenv("PAYMENT_RECONCILE_INTERVAL_SECONDS", "60"))
    ENABLE_PAYMENT_RECONCILER: bool = os.getenv("ENABLE_PAYMENT_RECONCILER", "false").lower() in ("1", "true", "yes")

    # Skyroom Online Classroom Settings
    SKYROOM_API_KEY: str = os.getenv("SKYROOM_API_KEY", "")
    SKYROOM_DEFAULT_ROOM_ID: Optional[str] = os.getenv("SKYROOM_DEFAULT_ROOM_ID")

    # AI & Speech-to-Text master feature flag (default OFF until launch readiness)
    AI_FEATURES_ENABLED: bool = os.getenv("AI_FEATURES_ENABLED", "false").lower() in ("1", "true", "yes")

    # AI Multi-Provider Router & Key Pool (Chinese/Open-Weight Priority: OneAI DeepSeek-V4-Flash, OpenRouter Free, AvalAI)
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "oneai")  # oneai | openrouter | deepseek | avalai | nvidia | groq | gemini | openai | local
    AI_API_KEY: str = os.getenv("AI_API_KEY") or os.getenv("ONEAI_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENROUTER_API_KEY") or ""
    AI_API_KEYS: str = os.getenv("AI_API_KEYS", "")  # Comma-separated pool of keys for primary provider
    AI_BASE_URL: str = os.getenv("AI_BASE_URL", "https://api.oneaiapikey.com/v1")
    AI_MODEL: str = os.getenv("AI_MODEL", "deepseek-v4-flash-0731-1:free")
    AI_FALLBACK_FREE_MODEL: str = os.getenv("AI_FALLBACK_FREE_MODEL", "baidu/ernie-5.5-flash-preview:free")
    AI_FALLBACK_CHAIN: str = os.getenv("AI_FALLBACK_CHAIN", "oneai,openrouter,avalai,nvidia")
    GEMINI_API_KEYS: str = os.getenv("GEMINI_API_KEYS") or os.getenv("GEMINI_API_KEY", "")
    GROQ_API_KEYS: str = os.getenv("GROQ_API_KEYS") or os.getenv("GROQ_API_KEY", "")
    OPENROUTER_API_KEYS: str = os.getenv("OPENROUTER_API_KEYS") or os.getenv("OPENROUTER_API_KEY", "")
    NVIDIA_API_KEYS: str = os.getenv("NVIDIA_API_KEYS") or os.getenv("NVIDIA_API_KEY", "")
    ONEAI_API_KEYS: str = os.getenv("ONEAI_API_KEYS") or os.getenv("ONEAI_API_KEY", "")
    AVALAI_API_KEYS: str = os.getenv("AVALAI_API_KEYS") or os.getenv("AVALAI_API_KEY", "")

    # Speech-to-Text (STT) Cascade: Local Shenava first, Deepgram Nova-3 fallback / high-load offload
    AI_WHISPER_BASE_URL: str = os.getenv("AI_WHISPER_BASE_URL", "https://api.groq.com/openai/v1")
    AI_WHISPER_API_KEY: str = os.getenv("AI_WHISPER_API_KEY") or os.getenv("GROQ_API_KEY") or os.getenv("AI_API_KEY") or ""
    AI_WHISPER_MODEL: str = os.getenv("AI_WHISPER_MODEL", "whisper-large-v3-turbo")
    DEEPGRAM_API_KEY: str = os.getenv("DEEPGRAM_API_KEY", "")
    DEEPGRAM_MODEL: str = os.getenv("DEEPGRAM_MODEL", "nova-3")
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
    STT_LOCAL_URL: str = os.getenv("STT_LOCAL_URL", "")
    STT_LOCAL_MAX_LOAD_RATIO: float = float(os.getenv("STT_LOCAL_MAX_LOAD_RATIO", "0.75"))
    STT_FALLBACK_CHAIN: str = os.getenv("STT_FALLBACK_CHAIN", "local,deepgram")

    # Per-User Daily AI Message Quotas (0 = unlimited)
    AI_FREE_USER_DAILY_LIMIT: int = int(os.getenv("AI_FREE_USER_DAILY_LIMIT", "10"))
    QUIZ_DAILY_ATTEMPT_LIMIT: int = int(os.getenv("QUIZ_DAILY_ATTEMPT_LIMIT", "5"))
    AI_PAID_USER_DAILY_LIMIT: int = int(os.getenv("AI_PAID_USER_DAILY_LIMIT", "100"))
    AI_MAX_CONCURRENCY: int = int(os.getenv("AI_MAX_CONCURRENCY", "4"))
    STT_MAX_CONCURRENCY: int = int(os.getenv("STT_MAX_CONCURRENCY", "2"))
    STT_MAX_AUDIO_BYTES: int = int(os.getenv("STT_MAX_AUDIO_BYTES", str(10 * 1024 * 1024)))

    AI_TEMPERATURE: float = float(os.getenv("AI_TEMPERATURE", "0.1"))  # Low temperature for zero hallucination
    AI_STRICT_CORPUS_ONLY: bool = os.getenv("AI_STRICT_CORPUS_ONLY", "true").lower() == "true"
    AI_MIN_SIMILARITY_THRESHOLD: float = float(os.getenv("AI_MIN_SIMILARITY_THRESHOLD", "0.10"))

    # LLM Observability (Langfuse & LangSmith)
    LANGFUSE_PUBLIC_KEY: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    LANGFUSE_SECRET_KEY: str = os.getenv("LANGFUSE_SECRET_KEY", "")
    LANGFUSE_HOST: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    LANGSMITH_API_KEY: str = os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY") or ""
    LANGSMITH_PROJECT: str = os.getenv("LANGSMITH_PROJECT", "zanjirzan-scholar-ai")

    # Media Upload & Streaming Settings
    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "500"))
    ENABLE_ON_THE_FLY_TRANSCODE: bool = os.getenv("ENABLE_ON_THE_FLY_TRANSCODE", "false").lower() == "true"

    # Cloud Object Storage (S3 / MinIO / ArvanCloud S3 / Liara S3)
    S3_ENDPOINT_URL: Optional[str] = os.getenv("S3_ENDPOINT_URL")
    S3_ACCESS_KEY_ID: Optional[str] = os.getenv("S3_ACCESS_KEY_ID") or os.getenv("S3_ACCESS_KEY")
    S3_SECRET_ACCESS_KEY: Optional[str] = os.getenv("S3_SECRET_ACCESS_KEY") or os.getenv("S3_SECRET_KEY")
    S3_ACCESS_KEY: Optional[str] = os.getenv("S3_ACCESS_KEY") or os.getenv("S3_ACCESS_KEY_ID")
    S3_SECRET_KEY: Optional[str] = os.getenv("S3_SECRET_KEY") or os.getenv("S3_SECRET_ACCESS_KEY")
    S3_BUCKET_NAME: str = os.getenv("S3_BUCKET_NAME", "zanjirzan-media")
    S3_REGION: str = os.getenv("S3_REGION") or os.getenv("S3_REGION_NAME", "us-east-1")
    S3_REGION_NAME: str = os.getenv("S3_REGION_NAME") or os.getenv("S3_REGION", "us-east-1")
    S3_PUBLIC_URL: Optional[str] = os.getenv("S3_PUBLIC_URL")
    S3_PRESIGN_ENDPOINT_URL: Optional[str] = os.getenv("S3_PRESIGN_ENDPOINT_URL")
    ENABLE_OUTBOX_RELAY: bool = os.getenv("ENABLE_OUTBOX_RELAY", "false").lower() == "true"
    OUTBOX_RELAY_INTERVAL_SECONDS: float = float(os.getenv("OUTBOX_RELAY_INTERVAL_SECONDS", "5"))

    # CORS Origins
    ALLOWED_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv(
            "ALLOWED_ORIGINS",
            f"http://localhost:3000,http://127.0.0.1:3000,https://{os.getenv('DOMAIN', 'zanjirzanhosseini.ir').strip()},https://www.{os.getenv('DOMAIN', 'zanjirzanhosseini.ir').strip()}",
        ).split(",")
        if origin.strip()
    ]

    def model_post_init(self, __context: Any) -> None:
        if self.ENVIRONMENT == "production":
            sec = self.SECRET_KEY or ""
            sec_lower = sec.lower()
            weak_exact = {"secret", "mysecret", "jwt_secret", "supersecret", "password", "admin", "12345678", "dev", "test"}
            weak_substrings = (
                "illumination",
                "changeme",
                "default",
                "replace_with",
                "production_secure_secret_key",
                "zanjirzan_2024",
                "placeholder",
            )
            if (
                not sec
                or len(sec) < 32
                or sec_lower in weak_exact
                or any(t in sec_lower for t in weak_substrings)
            ):
                raise RuntimeError("Production SECRET_KEY must be at least 32 characters and not contain default/weak values.")
            if self.OTP_MODE != "production":
                raise RuntimeError("Production OTP_MODE must be set to 'production'.")
        else:
            if not self.SECRET_KEY:
                self.SECRET_KEY = secrets.token_urlsafe(32)


settings = Settings()

