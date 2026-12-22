# -*- coding: utf-8 -*-
"""
Multi-Provider & Multi-Key AI + Persian STT Fallback Router.
Supports rotating across multiple free-tier API keys and failing over cleanly
between Gemini, Groq, NVIDIA NIM, OneAIAPIKey, OpenRouter, AvalAI, and local gateways,
plus modern Persian Speech-to-Text (Shenava/BuzzASR local, Deepgram Nova-3, Gemini Audio, Groq, ElevenLabs Scribe).
"""
import base64
import itertools
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

from backend.app.core.config import settings

logger = logging.getLogger(__name__)

_rr_counter = itertools.count()

PROVIDER_DEFAULTS: Dict[str, Dict[str, str]] = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
    },
    "nvidia": {
        "base_url": "https://integrate.api.nvidia.com/v1",
        "model": "deepseek-ai/deepseek-v3.1",
    },
    "oneai": {
        "base_url": "https://api.oneaiapikey.com/v1",
        "model": "deepseek-v4-flash-0731-1:free",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "baidu/ernie-5.5-flash-preview:free",
    },
    "avalai": {
        "base_url": "https://api.avalai.ir/v1",
        "model": "gpt-4o-mini",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
}


def parse_api_keys(*raw_values: str) -> List[str]:
    """Splits comma/newline-separated API keys, trims whitespace, and deduplicates in order."""
    seen = set()
    keys: List[str] = []
    for raw in raw_values:
        if not raw:
            continue
        for part in str(raw).replace("\n", ",").split(","):
            k = part.strip()
            if k and k not in seen:
                seen.add(k)
                keys.append(k)
    return keys


def _keys_for_provider(provider: str) -> List[str]:
    p = provider.lower().strip()
    if p == "gemini":
        return parse_api_keys(settings.GEMINI_API_KEYS)
    if p == "groq":
        return parse_api_keys(settings.GROQ_API_KEYS)
    if p == "openrouter":
        return parse_api_keys(settings.OPENROUTER_API_KEYS)
    if p == "nvidia":
        return parse_api_keys(settings.NVIDIA_API_KEYS)
    if p == "oneai":
        return parse_api_keys(settings.ONEAI_API_KEYS)
    if p == "avalai":
        return parse_api_keys(settings.AVALAI_API_KEYS)
    return []


def _rotate_keys(keys: List[str]) -> List[str]:
    if len(keys) <= 1:
        return keys
    offset = next(_rr_counter) % len(keys)
    return keys[offset:] + keys[:offset]


def _make_candidate(
    provider: str,
    api_key: str,
    base_url_override: str = "",
    model_override: str = "",
) -> Dict[str, Any]:
    defaults = PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS["deepseek"])
    base_url = (base_url_override or defaults["base_url"]).strip().rstrip("/")
    model = (model_override or defaults["model"]).strip()
    if provider == "openrouter" and not model_override and settings.AI_FALLBACK_FREE_MODEL:
        model = settings.AI_FALLBACK_FREE_MODEL.strip()
    endpoint = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"

    headers: Dict[str, str] = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://zanjirzan.ir"
        headers["X-Title"] = "Dr. Zanjirzan Philosophy Academy"

    return {
        "provider": provider,
        "api_key": api_key,
        "endpoint": endpoint,
        "model": model,
        "headers": headers,
        "temperature": settings.AI_TEMPERATURE,
    }


def build_llm_candidates() -> List[Dict[str, Any]]:
    """
    Returns an ordered list of LLM endpoint candidates (primary key pool first,
    then fallback providers across their rotated key pools).
    """
    primary_provider = (settings.AI_PROVIDER or "deepseek").lower().strip()
    if primary_provider == "local":
        return []

    raw_base = (settings.AI_BASE_URL or "").strip().rstrip("/")
    raw_model = (settings.AI_MODEL or "").strip()
    is_default_base = (not raw_base) or (raw_base in ("https://api.deepseek.com/v1", "https://api.oneaiapikey.com/v1"))
    is_default_model = (not raw_model) or (raw_model in ("deepseek-chat", "deepseek-v4-flash-0731-1:free"))

    candidates: List[Dict[str, Any]] = []
    seen_pairs = set()

    primary_keys = parse_api_keys(settings.AI_API_KEYS, settings.AI_API_KEY, *_keys_for_provider(primary_provider))
    for key in _rotate_keys(primary_keys):
        cand = _make_candidate(
            primary_provider,
            key,
            base_url_override="" if is_default_base else raw_base,
            model_override="" if is_default_model else raw_model,
        )
        pair = (cand["endpoint"], key)
        if pair not in seen_pairs:
            seen_pairs.add(pair)
            candidates.append(cand)

    chain = [p.strip().lower() for p in (settings.AI_FALLBACK_CHAIN or "").split(",") if p.strip()]
    for fb_provider in chain:
        if fb_provider not in PROVIDER_DEFAULTS:
            continue
        fb_keys = _rotate_keys(_keys_for_provider(fb_provider))
        for key in fb_keys:
            cand = _make_candidate(fb_provider, key)
            pair = (cand["endpoint"], key)
            if pair not in seen_pairs:
                seen_pairs.add(pair)
                candidates.append(cand)

    return candidates


def get_server_load_ratio() -> float:
    """
    Returns 1-minute load average divided by CPU count on POSIX hosts.
    Returns 0.0 when unavailable (e.g., Windows dev machines).
    """
    try:
        load_1m = os.getloadavg()[0]
        cpu_count = os.cpu_count() or 1
        return max(0.0, float(load_1m) / float(cpu_count))
    except (AttributeError, OSError):
        return 0.0


def should_prefer_api_stt() -> bool:
    """Returns True when server CPU load warrants offloading STT from local Shenava to Deepgram."""
    threshold = float(getattr(settings, "STT_LOCAL_MAX_LOAD_RATIO", 0.75) or 0.75)
    return get_server_load_ratio() >= threshold


def resolve_stt_chain() -> List[str]:
    """
    Returns the ordered STT provider list based on config and live server load.
    Default: local (Shenava) -> deepgram. Under high load, promotes deepgram first
    while keeping local as fallback.
    """
    raw = [p.strip().lower() for p in (settings.STT_FALLBACK_CHAIN or "local,deepgram").split(",") if p.strip()]
    if not raw:
        raw = ["local", "deepgram"]
    if "local" in raw and "deepgram" in raw and should_prefer_api_stt():
        logger.info(
            "Server load ratio >= %.2f; promoting Deepgram ahead of local Shenava STT.",
            settings.STT_LOCAL_MAX_LOAD_RATIO,
        )
        ordered = ["deepgram"] + [p for p in raw if p != "deepgram"]
        return ordered
    return raw


def transcribe_with_stt_cascade(audio_bytes: bytes, mime_type: str = "audio/webm") -> Optional[str]:
    """
    Transcribes Persian speech using configured STT providers in load-aware priority order
    (default: local Shenava -> Deepgram Nova-3).
    """
    if not audio_bytes:
        return None

    chain = resolve_stt_chain()
    ext = "wav" if "wav" in mime_type else ("mp3" if "mpeg" in mime_type or "mp3" in mime_type else "webm")

    for provider in chain:
        try:
            if provider == "local" and settings.STT_LOCAL_URL.strip():
                with httpx.Client(timeout=30.0) as client:
                    resp = client.post(
                        settings.STT_LOCAL_URL.strip(),
                        files={"file": (f"audio.{ext}", audio_bytes, mime_type)},
                        data={"language": "fa"},
                    )
                if resp.status_code == 200:
                    text = (resp.json().get("text") or "").strip()
                    if text:
                        return text

            elif provider == "deepgram" and settings.DEEPGRAM_API_KEY.strip():
                url = (
                    f"https://api.deepgram.com/v1/listen"
                    f"?model={settings.DEEPGRAM_MODEL or 'nova-3'}&language=fa&smart_format=true"
                )
                with httpx.Client(timeout=30.0) as client:
                    resp = client.post(
                        url,
                        headers={
                            "Authorization": f"Token {settings.DEEPGRAM_API_KEY.strip()}",
                            "Content-Type": mime_type,
                        },
                        content=audio_bytes,
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    alts = (
                        data.get("results", {})
                        .get("channels", [{}])[0]
                        .get("alternatives", [{}])
                    )
                    text = (alts[0].get("transcript") or "").strip() if alts else ""
                    if text:
                        return text

            elif provider == "gemini":
                gemini_keys = parse_api_keys(settings.GEMINI_API_KEYS)
                if not gemini_keys and (settings.AI_PROVIDER or "").lower() == "gemini":
                    gemini_keys = parse_api_keys(settings.AI_API_KEYS, settings.AI_API_KEY)
                for g_key in _rotate_keys(gemini_keys):
                    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
                    payload = {
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": (
                                            "فقط متن دقیق گفتار فارسی این فایل صوتی را بدون هیچ توضیح اضافه، "
                                            "با رعایت نیم‌فاصله و نگارش صحیح فارسی بنویس."
                                        )
                                    },
                                    {
                                        "inline_data": {
                                            "mime_type": mime_type,
                                            "data": base64.b64encode(audio_bytes).decode("ascii"),
                                        }
                                    },
                                ]
                            }
                        ],
                        "generationConfig": {"temperature": 0.0},
                    }
                    with httpx.Client(timeout=30.0) as client:
                        resp = client.post(url, json=payload, headers={"x-goog-api-key": g_key})
                    if resp.status_code == 200:
                        cands = resp.json().get("candidates", [])
                        parts = cands[0].get("content", {}).get("parts", []) if cands else []
                        text = "".join(p.get("text", "") for p in parts).strip()
                        if text:
                            return text

            elif provider == "groq":
                groq_keys = parse_api_keys(settings.AI_WHISPER_API_KEY, settings.GROQ_API_KEYS)
                if not groq_keys and (settings.AI_PROVIDER or "").lower() == "groq":
                    groq_keys = parse_api_keys(settings.AI_API_KEYS, settings.AI_API_KEY)
                for gr_key in _rotate_keys(groq_keys):
                    if not (gr_key.startswith("gsk_") or "groq" in (settings.AI_WHISPER_BASE_URL or "").lower()):
                        continue
                    base = (settings.AI_WHISPER_BASE_URL or "https://api.groq.com/openai/v1").strip().rstrip("/")
                    url = base if base.endswith("/audio/transcriptions") else f"{base}/audio/transcriptions"
                    with httpx.Client(timeout=30.0) as client:
                        resp = client.post(
                            url,
                            headers={"Authorization": f"Bearer {gr_key}"},
                            data={"model": settings.AI_WHISPER_MODEL or "whisper-large-v3-turbo", "language": "fa"},
                            files={"file": (f"voice_query.{ext}", audio_bytes, mime_type)},
                        )
                    if resp.status_code == 200:
                        text = (resp.json().get("text") or "").strip()
                        if text:
                            return text

            elif provider == "elevenlabs" and settings.ELEVENLABS_API_KEY.strip():
                with httpx.Client(timeout=30.0) as client:
                    resp = client.post(
                        "https://api.elevenlabs.io/v1/speech-to-text",
                        headers={"xi-api-key": settings.ELEVENLABS_API_KEY.strip()},
                        data={"model_id": "scribe_v1", "language_code": "fa"},
                        files={"file": (f"voice_query.{ext}", audio_bytes, mime_type)},
                    )
                if resp.status_code == 200:
                    text = (resp.json().get("text") or "").strip()
                    if text:
                        return text

        except Exception as exc:
            logger.warning("STT provider '%s' failed: %s", provider, exc)

    return None
