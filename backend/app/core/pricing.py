# -*- coding: utf-8 -*-
"""Strict Toman price parsing and Persian formatting helpers."""
import re
from typing import Any

PERSIAN_TO_ASCII = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
ASCII_TO_PERSIAN = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

_EXPLICIT_FREE_TOKENS = {
    "رایگان",
    "رایگان (وقف عام علم)",
    "وقف",
    "وقف عام علم",
    "آزاد",
    "پژوهشگران",
    "free",
    "free access",
}

_UNIT_PATTERN = re.compile(r"(?:تومان|تومن|tomans|toman|irt)", flags=re.IGNORECASE)
_RIAL_PATTERN = re.compile(r"(?:ریال|\birr\b)", flags=re.IGNORECASE)
_SEP_PATTERN = re.compile(r"[,٬،_\s]+")


class PriceParseError(ValueError):
    """Raised when a price value cannot be unambiguously parsed as non-negative Tomans."""

    def __init__(self, message: str, raw_value: Any = None):
        super().__init__(message)
        self.raw_value = raw_value


def parse_toman_price(raw: Any) -> int:
    """
    Converts a Persian/Arabic/ASCII price representation into integer Tomans.
    Raises PriceParseError for unknown, empty, negative, Rial, or ambiguous inputs.
    """
    if isinstance(raw, bool):
        raise PriceParseError(f"مقدار قیمت نامعتبر است (bool): {raw!r}", raw_value=raw)
    if isinstance(raw, int):
        if raw < 0:
            raise PriceParseError(f"مقدار قیمت نمی‌تواند منفی باشد: {raw!r}", raw_value=raw)
        return raw
    if isinstance(raw, float):
        if raw < 0 or not raw.is_integer():
            raise PriceParseError(f"مقدار قیمت عددی نامعتبر است: {raw!r}", raw_value=raw)
        return int(raw)
    if raw is None:
        raise PriceParseError("قیمت نامشخص (None) است.", raw_value=raw)

    text = str(raw).strip()
    text = text.replace("\u200c", " ").replace("ي", "ی").replace("ك", "ک")
    text = re.sub(r"\s+", " ", text).strip()
    text_ascii = text.translate(PERSIAN_TO_ASCII)

    if not text_ascii:
        raise PriceParseError("مقدار قیمت خالی است.", raw_value=raw)

    lowered = text_ascii.lower()
    if lowered in _EXPLICIT_FREE_TOKENS or lowered.startswith("رایگان"):
        return 0

    if _RIAL_PATTERN.search(text_ascii):
        raise PriceParseError(
            f"واحد ریال مبهم است؛ لطفاً قیمت را به تومان وارد کنید: {raw!r}",
            raw_value=raw,
        )

    cleaned = _UNIT_PATTERN.sub("", text_ascii)
    cleaned = _SEP_PATTERN.sub("", cleaned)

    if not re.fullmatch(r"\d+", cleaned):
        raise PriceParseError(f"مقدار قیمت نامعتبر یا نامشخص است: {raw!r}", raw_value=raw)

    return int(cleaned)


def format_toman_price_fa(amount_tomans: int) -> str:
    """Formats integer Tomans for UI display with Persian digits and unit ('رایگان' if 0)."""
    value = int(amount_tomans or 0)
    if value <= 0:
        return "رایگان"
    return f"{value:,} تومان".translate(ASCII_TO_PERSIAN)


def format_original_price_fa(amount_tomans: int) -> str:
    """Formats original integer Tomans for UI display with Persian digits ('۰' if 0)."""
    value = int(amount_tomans or 0)
    if value <= 0:
        return "۰"
    return f"{value:,}".translate(ASCII_TO_PERSIAN)
