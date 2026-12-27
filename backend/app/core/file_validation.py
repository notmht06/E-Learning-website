# -*- coding: utf-8 -*-
"""
Magic-byte content inspection and server-side MIME allowlisting for file uploads.
Never trusts client-supplied Content-Type headers or file extensions alone.
Explicitly rejects SVG, HTML, XML, and script payloads even when disguised as media/images.
"""
import os
import re
from typing import FrozenSet, Tuple

from backend.app.core.exceptions import AppException

ALLOWED_IMAGE_EXTENSIONS: FrozenSet[str] = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ALLOWED_AUDIO_EXTENSIONS: FrozenSet[str] = frozenset({".mp3", ".wav", ".m4a", ".ogg"})
ALLOWED_VIDEO_EXTENSIONS: FrozenSet[str] = frozenset({".mp4", ".webm", ".mkv", ".mov"})
ALLOWED_DOC_EXTENSIONS: FrozenSet[str] = frozenset({".pdf"})
ALLOWED_MEDIA_EXTENSIONS: FrozenSet[str] = (
    ALLOWED_IMAGE_EXTENSIONS
    | ALLOWED_AUDIO_EXTENSIONS
    | ALLOWED_VIDEO_EXTENSIONS
    | ALLOWED_DOC_EXTENSIONS
)

BLOCKED_PUBLIC_SERVE_EXTENSIONS: FrozenSet[str] = frozenset({
    ".svg",
    ".svgz",
    ".html",
    ".htm",
    ".xhtml",
    ".xml",
    ".js",
    ".mjs",
    ".cjs",
    ".php",
    ".sh",
})

_ACTIVE_CONTENT_RE = re.compile(
    rb"<\s*(?:!doctype\s+html|html|head|body|script|svg|iframe|object|embed|style|link|meta|\?xml)\b"
    rb"|on[a-z]+\s*="
    rb"|javascript\s*:",
    re.IGNORECASE,
)

_MP4_COMPAT_BRANDS = frozenset({
    b"isom", b"iso2", b"iso3", b"iso4", b"iso5", b"iso6",
    b"mp41", b"mp42", b"avc1", b"mp71", b"dash", b"M4V ",
    b"m4v ", b"M4A ", b"m4a ", b"M4B ", b"m4b ", b"qt  ",
    b"f4v ", b"MSNV", b"mp21",
})


def _looks_like_active_markup(head: bytes) -> bool:
    """Rejects SVG/HTML/XML/JS snippets in the leading bytes of an uploaded file."""
    sample = head[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if not sample:
        return False
    # Check textual/XML/HTML/SVG starts and script handlers inside text-like headers
    if sample[:1] == b"<" or _ACTIVE_CONTENT_RE.search(sample[:1024]):
        return True
    return False


def detect_content_mime(head: bytes, ext: str) -> str:
    """
    Sniffs real file type from leading magic bytes and returns a canonical server-assigned MIME type.
    Raises AppException(400) if content is empty, contains SVG/HTML/script markup, or does not match ext.
    """
    clean_ext = (ext or "").lower().strip()
    if clean_ext not in ALLOWED_MEDIA_EXTENSIONS:
        raise AppException(
            "فرمت فایل ارسالی مجاز نیست. تنها فایل‌های صوتی، تصویری، تصاویر مجاز و اسناد PDF پشتیبانی می‌شوند.",
            code="INVALID_FILE_EXTENSION",
            status_code=400,
        )

    if not head:
        raise AppException(
            "فایل ارسالی خالی است.",
            code="EMPTY_FILE",
            status_code=400,
        )

    if _looks_like_active_markup(head):
        raise AppException(
            "محتوای فایل نامعتبر یا ناامن است (فایل‌های HTML، SVG و اسکریپت پذیرفته نمی‌شوند).",
            code="UNSAFE_FILE_CONTENT",
            status_code=400,
        )

    # Images
    if clean_ext in (".jpg", ".jpeg"):
        if head.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
    elif clean_ext == ".png":
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
    elif clean_ext == ".webp":
        if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            return "image/webp"
    # PDF (scan leading bytes for embedded active HTML/JS marker)
    elif clean_ext == ".pdf":
        if head.startswith(b"%PDF-"):
            return "application/pdf"
    # Audio
    elif clean_ext == ".mp3":
        if head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
            return "audio/mpeg"
    elif clean_ext == ".wav":
        if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WAVE":
            return "audio/wav"
    elif clean_ext == ".ogg":
        if head.startswith(b"OggS"):
            return "audio/ogg"
    elif clean_ext == ".m4a":
        if len(head) >= 12 and head[4:8] == b"ftyp":
            return "audio/mp4"
    # Video
    elif clean_ext == ".mp4":
        if len(head) >= 12 and head[4:8] == b"ftyp" and (head[8:12] in _MP4_COMPAT_BRANDS or head[8:12].isascii()):
            return "video/mp4"
    elif clean_ext == ".mov":
        if len(head) >= 8 and head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"):
            return "video/quicktime"
    elif clean_ext in (".webm", ".mkv"):
        if head.startswith(b"\x1a\x45\xdf\xa3"):
            return "video/webm" if clean_ext == ".webm" else "video/x-matroska"

    raise AppException(
        "محتوای واقعی فایل با پسوند آن هم‌خوانی ندارد و پذیرفته نشد.",
        code="INVALID_FILE_CONTENT",
        status_code=400,
    )


def validate_image_upload(filename: str, head: bytes) -> Tuple[str, str]:
    """Validates avatar/image uploads strictly against ALLOWED_IMAGE_EXTENSIONS + magic bytes."""
    ext = os.path.splitext(filename)[1].lower() if filename else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise AppException(
            "فرمت تصویر نامعتبر است. تنها فایل‌های JPG، PNG و WEBP پشتیبانی می‌شوند.",
            code="INVALID_IMAGE_EXTENSION",
            status_code=400,
        )
    mime = detect_content_mime(head, ext)
    return ext, mime


def validate_media_upload(filename: str, head: bytes) -> Tuple[str, str]:
    """Validates admin media/document uploads against ALLOWED_MEDIA_EXTENSIONS + magic bytes."""
    ext = os.path.splitext(filename)[1].lower() if filename else ""
    mime = detect_content_mime(head, ext)
    return ext, mime
