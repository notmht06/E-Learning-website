# -*- coding: utf-8 -*-
"""Unit tests for load-aware local (Shenava) + Deepgram Nova-3 STT pipeline."""
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.core.config import settings
from backend.app.services.ai_provider_router import resolve_stt_chain
from backend.app.services.auto_media_pipeline import (
    _parse_deepgram_response,
    transcribe_media_file_via_whisper,
)


def test_resolve_stt_chain_prefers_local_under_normal_load():
    with (
        patch.object(settings, "STT_FALLBACK_CHAIN", "local,deepgram"),
        patch.object(settings, "STT_LOCAL_MAX_LOAD_RATIO", 0.75),
        patch("backend.app.services.ai_provider_router.get_server_load_ratio", return_value=0.30),
    ):
        assert resolve_stt_chain() == ["local", "deepgram"]


def test_resolve_stt_chain_promotes_deepgram_under_high_load():
    with (
        patch.object(settings, "STT_FALLBACK_CHAIN", "local,deepgram"),
        patch.object(settings, "STT_LOCAL_MAX_LOAD_RATIO", 0.75),
        patch("backend.app.services.ai_provider_router.get_server_load_ratio", return_value=0.92),
    ):
        assert resolve_stt_chain() == ["deepgram", "local"]


def test_parse_deepgram_response_with_utterances():
    payload = {
        "results": {
            "channels": [
                {
                    "alternatives": [
                        {"transcript": "سلام برهان صدیقین درباره اصالت وجود است."}
                    ]
                }
            ],
            "utterances": [
                {"start": 0.5, "end": 4.2, "transcript": "سلام برهان صدیقین"},
                {"start": 4.5, "end": 8.9, "transcript": "درباره اصالت وجود است."},
            ],
        }
    }
    parsed = _parse_deepgram_response(payload)
    assert parsed is not None
    assert parsed["provider"] == "deepgram"
    assert len(parsed["segments"]) == 2
    assert parsed["segments"][0] == {"start": 0.5, "end": 4.2, "text": "سلام برهان صدیقین"}


def test_media_pipeline_prefers_local_shenava_when_load_normal(tmp_path: Path):
    audio_file = tmp_path / "session1.mp3"
    audio_file.write_bytes(b"fake-mp3-data")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "text": "تبیین اصالت وجود در حکمت متعالیه.",
        "segments": [{"start": 0.0, "end": 5.0, "text": "تبیین اصالت وجود در حکمت متعالیه."}],
    }
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.return_value = mock_resp

    with (
        patch.object(settings, "STT_FALLBACK_CHAIN", "local,deepgram"),
        patch.object(settings, "STT_LOCAL_URL", "http://stt-local:8080/transcribe"),
        patch.object(settings, "DEEPGRAM_API_KEY", "dg-test-key"),
        patch("backend.app.services.ai_provider_router.get_server_load_ratio", return_value=0.2),
        patch("backend.app.services.auto_media_pipeline.httpx.AsyncClient", return_value=mock_client),
    ):
        result = asyncio.run(transcribe_media_file_via_whisper(audio_file))

    assert result is not None
    assert result["provider"] == "local"
    assert result["segments"][0]["text"] == "تبیین اصالت وجود در حکمت متعالیه."
    called_url = mock_client.__aenter__.return_value.post.call_args[0][0]
    assert called_url == "http://stt-local:8080/transcribe"


def test_media_pipeline_offloads_to_deepgram_under_high_load(tmp_path: Path):
    audio_file = tmp_path / "session2.mp3"
    audio_file.write_bytes(b"fake-mp3-data")

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "results": {
            "channels": [{"alternatives": [{"transcript": "تحلیل تشکیک وجود"}]}],
            "utterances": [{"start": 1.0, "end": 4.0, "transcript": "تحلیل تشکیک وجود"}],
        }
    }
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.return_value = mock_resp

    with (
        patch.object(settings, "STT_FALLBACK_CHAIN", "local,deepgram"),
        patch.object(settings, "STT_LOCAL_URL", "http://stt-local:8080/transcribe"),
        patch.object(settings, "DEEPGRAM_API_KEY", "dg-test-key"),
        patch("backend.app.services.ai_provider_router.get_server_load_ratio", return_value=0.95),
        patch("backend.app.services.auto_media_pipeline.httpx.AsyncClient", return_value=mock_client),
    ):
        result = asyncio.run(transcribe_media_file_via_whisper(audio_file))

    assert result is not None
    assert result["provider"] == "deepgram"
    assert len(result["segments"]) == 1
    called_url = mock_client.__aenter__.return_value.post.call_args[0][0]
    assert "api.deepgram.com/v1/listen" in called_url
    assert "utterances=true" in called_url
