# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 regression test: admin uploads and replaces audio on an existing lesson end-to-end."""
import uuid
from pathlib import Path

from backend.tests.wave1_test_helpers import make_test_wav_bytes


def test_admin_upload_and_replace_audio_for_existing_lesson(client, admin_token):
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    cid = f"course-rep-{uuid.uuid4().hex[:6]}"

    c_res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره جایگزینی صوت",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "رایگان",
            "price_tomans": 0,
            "type": "offline",
        "content_kind": "studio_course",
        },
        headers=adm_hdr,
    )
    assert c_res.status_code in (200, 201), c_res.text
    created_course = c_res.json().get("course", {})
    assert created_course.get("content_kind") == "studio_course"

    wav1 = make_test_wav_bytes(num_samples=1000)
    wav2 = make_test_wav_bytes(num_samples=2500)
    created_paths: list[Path] = []
    uploads_dir = Path(__file__).resolve().parents[1] / "app" / "static" / "uploads"
    try:
        up1 = client.post(
            "/api/v1/admin/upload",
            files={"file": ("lesson_v1.wav", wav1, "audio/wav")},
            headers=adm_hdr,
        )
        assert up1.status_code == 200, up1.text
        url1 = up1.json()["file_url"]
        if up1.json().get("object_key"):
            created_paths.append(uploads_dir / up1.json()["object_key"])

        ch_res = client.post(
            f"/api/v1/admin/courses/{cid}/chapters",
            json={"title": "جلسه اول", "duration": "00:10", "audioUrl": url1, "isFreePreview": True},
            headers=adm_hdr,
        )
        assert ch_res.status_code == 200, ch_res.text
        ch_id = ch_res.json()["chapter"]["id"]

        drm_tok = client.post(
            "/api/v1/stream/token",
            json={"course_id": cid, "chapter_id": ch_id},
            headers=adm_hdr,
        ).json()["token"]

        s1 = client.get(f"/api/v1/stream/audio/{cid}/{ch_id}?token={drm_tok}")
        assert s1.status_code == 200, s1.text
        assert len(s1.content) == len(wav1)

        # Upload replacement WAV and PUT to existing lesson
        up2 = client.post(
            "/api/v1/admin/upload",
            files={"file": ("lesson_v2.wav", wav2, "audio/wav")},
            headers=adm_hdr,
        )
        assert up2.status_code == 200, up2.text
        url2 = up2.json()["file_url"]
        if up2.json().get("object_key"):
            created_paths.append(uploads_dir / up2.json()["object_key"])

        rep_res = client.put(
            f"/api/v1/admin/courses/{cid}/chapters/{ch_id}",
            json={"title_fa": "جلسه اول (ویرایش‌شده)", "duration": "00:25", "audioUrl": url2},
            headers=adm_hdr,
        )
        assert rep_res.status_code == 200, rep_res.text

        s2 = client.get(f"/api/v1/stream/audio/{cid}/{ch_id}?token={drm_tok}")
        assert s2.status_code == 200, s2.text
        assert len(s2.content) == len(wav2)
        assert len(s2.content) != len(s1.content)
    finally:
        for p in created_paths:
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
