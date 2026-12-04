# -*- coding: utf-8 -*-
"""Unit tests for Multi-Provider & Multi-Key AI + Persian STT Fallback Router."""
from unittest.mock import MagicMock, patch

from backend.app.core.config import settings
from backend.app.services.ai_provider_router import (
    parse_api_keys,
    build_llm_candidates,
    transcribe_with_stt_cascade,
)


def test_parse_api_keys_deduplicates_and_trims():
    keys = parse_api_keys(" key1 , key2\nkey1 , , key3 ")
    assert keys == ["key1", "key2", "key3"]


def test_build_llm_candidates_includes_multi_keys_and_fallback_chain():
    with (
        patch.object(settings, "AI_PROVIDER", "oneai"),
        patch.object(settings, "AI_API_KEY", ""),
        patch.object(settings, "AI_API_KEYS", "oneai_k1,oneai_k2"),
        patch.object(settings, "AI_BASE_URL", "https://api.deepseek.com/v1"),
        patch.object(settings, "AI_MODEL", "deepseek-chat"),
        patch.object(settings, "AI_FALLBACK_CHAIN", "gemini,nvidia,openrouter"),
        patch.object(settings, "GEMINI_API_KEYS", "gem_k1"),
        patch.object(settings, "NVIDIA_API_KEYS", "nv_k1"),
        patch.object(settings, "OPENROUTER_API_KEYS", "or_k1"),
    ):
        cands = build_llm_candidates()
        providers = [c["provider"] for c in cands]
        assert providers.count("oneai") == 2
        assert "gemini" in providers
        assert "nvidia" in providers
        assert "openrouter" in providers
        assert cands[0]["endpoint"] == "https://api.oneaiapikey.com/v1/chat/completions"


def test_stt_cascade_falls_back_from_deepgram_429_to_gemini():
    dg_resp = MagicMock(status_code=429)
    gem_resp = MagicMock(status_code=200)
    gem_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "تبیین اصالت وجود در حکمت متعالیه"}]}}]
    }

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = [dg_resp, gem_resp]

    with (
        patch.object(settings, "STT_FALLBACK_CHAIN", "deepgram,gemini"),
        patch.object(settings, "DEEPGRAM_API_KEY", "dg_test_key"),
        patch.object(settings, "GEMINI_API_KEYS", "gem_test_key"),
        patch("backend.app.services.ai_provider_router.httpx.Client", return_value=mock_client),
    ):
        text = transcribe_with_stt_cascade(b"fake-audio-bytes", mime_type="audio/webm")
        assert text == "تبیین اصالت وجود در حکمت متعالیه"
        assert mock_client.post.call_count == 2
