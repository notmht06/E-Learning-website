# -*- coding: utf-8 -*-
"""Wave 1 S-07 regression tests: block path traversal in audio/video local path resolution."""
from pathlib import Path
from backend.app.api.v1.endpoints.stream import _resolve_confined_path


def test_resolve_confined_path_blocks_traversal_and_allows_valid_file(tmp_path: Path):
    base = tmp_path / "uploads"
    base.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")

    valid = base / "public" / "lecture.mp3"
    valid.parent.mkdir(parents=True)
    valid.write_bytes(b"ID3test")

    assert _resolve_confined_path(base, "public/lecture.mp3") == valid.resolve()
    assert _resolve_confined_path(base, "/public/lecture.mp3?token=1") == valid.resolve()

    for evil in (
        "../secret.txt",
        "%2e%2e/secret.txt",
        "%252e%252e/secret.txt",
        "..\\secret.txt",
        "/../secret.txt",
        "public/../../secret.txt",
        "public/lecture.mp3\x00.txt",
        "C:/Windows/win.ini",
        str(secret),
    ):
        assert _resolve_confined_path(base, evil) is None, f"Failed to block {evil!r}"
