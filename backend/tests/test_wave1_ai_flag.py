# -*- coding: utf-8 -*-
"""Wave 1 Item 1 regression tests: AI & STT disabled behind AI_FEATURES_ENABLED (default OFF)."""
import asyncio
from unittest.mock import patch

from backend.app.core.config import settings
from backend.app.core import worker


def test_ai_flag_defaults_false_and_blocks_all_endpoints(client, student_token, admin_token, monkeypatch):
    assert settings.AI_FEATURES_ENABLED is False
    monkeypatch.setattr(settings, "AI_FEATURES_ENABLED", False)

    # Clear all AI/STT keys to verify server works cleanly with zero keys
    for k in (
        "AI_API_KEY",
        "AI_API_KEYS",
        "GEMINI_API_KEYS",
        "GROQ_API_KEYS",
        "OPENROUTER_API_KEYS",
        "DEEPGRAM_API_KEY",
        "ELEVENLABS_API_KEY",
    ):
        monkeypatch.setattr(settings, k, "")

    pub = client.get("/api/v1/admin/public-config")
    assert pub.status_code == 200
    assert pub.json()["ai_enabled"] is False

    # Unauthenticated, student, and admin MUST all receive 503 on AI & STT endpoints
    endpoints = [
        ("GET", "/api/v1/ai/index-stats", None, None),
        ("GET", "/api/v1/ai/threads", None, student_token),
        ("POST", "/api/v1/ai/threads", {"course_id": "c1", "title": "t"}, student_token),
        ("POST", "/api/v1/ai/chat", {"message": "سلام"}, student_token),
        ("POST", "/api/v1/ai/chat/stream", {"message": "سلام"}, student_token),
        ("POST", "/api/v1/ai/transcribe", {"audio_base64": "AAAA", "filename": "a.wav"}, student_token),
        ("POST", "/api/v1/ai/analyze-document", {"text": "متن"}, student_token),
        ("POST", "/api/v1/ai/reindex", {}, admin_token),
        ("POST", "/api/v1/ai/ingest-media-transcript", {"course_title": "c", "session_name": "s", "transcript_text": "t"}, admin_token),
        ("GET", "/api/v1/ai/admin/observability", None, admin_token),
        ("POST", "/api/v1/admin/courses/course-mantiq-mabadi/handouts", {"title": "j"}, admin_token),
    ]
    for method, url, body, tok in endpoints:
        headers = {"Authorization": f"Bearer {tok}"} if tok else {}
        if method == "GET":
            res = client.get(url, headers=headers)
        else:
            res = client.post(url, json=body, headers=headers)
        assert res.status_code == 503, f"Expected 503 for {method} {url}, got {res.status_code}: {res.text}"

    # Summary & subtitles return clean disabled/empty responses (no AI invocation)
    sum_res = client.get("/api/v1/courses/course-mantiq-mabadi/chapters/1/summary")
    assert sum_res.status_code == 200
    assert sum_res.json()["status"] == "coming_soon"
    assert sum_res.json()["summary_fa"] is None

    sub_res = client.get("/api/v1/courses/course-mantiq-mabadi/chapters/1/subtitles")
    assert sub_res.status_code == 200
    assert sub_res.json()["cues"] == []

    # Worker AI/STT handlers skip cleanly when disabled
    with patch("backend.app.services.auto_media_pipeline.process_uploaded_chapter_in_background") as mock_proc:
        out = asyncio.run(
            worker.transcribe_and_summarize_chapter(
                course_id="c1",
                course_title="t",
                chapter_id=1,
                chapter_title="ch",
                media_url="",
            )
        )
        assert out["status"] == "skipped"
        mock_proc.assert_not_called()

    out_h = asyncio.run(worker.ingest_course_handout(course_id="c1", course_title="t", handout_title="h", file_url=""))
    assert out_h["status"] == "skipped"

    out_l = asyncio.run(worker.run_ai_long_task("reindex_corpus"))
    assert out_l["status"] == "skipped"
