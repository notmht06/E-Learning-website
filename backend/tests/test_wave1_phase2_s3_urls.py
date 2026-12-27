# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 Item 9 (6.4) regression tests: browser-reachable S3/public URLs, never http://minio:9000."""
from unittest.mock import MagicMock

import pytest

from backend.app.services.storage_service import StorageService


def test_public_prefix_uses_s3_public_url_instead_of_minio_internal():
    svc = StorageService()
    svc.endpoint_url = "http://minio:9000"
    svc.public_url = "https://example.ir/media"
    svc.presign_endpoint_url = None
    svc._initialized = True
    svc._s3_client = MagicMock()

    url = svc.generate_presigned_url("public/covers/c1.jpg")
    assert url == "https://example.ir/media/public/covers/c1.jpg"
    assert "minio:9000" not in url


def test_private_presign_refuses_internal_minio_in_production_without_presign_endpoint(monkeypatch):
    svc = StorageService()
    svc.endpoint_url = "http://minio:9000"
    svc.public_url = "https://example.ir/media"
    svc.presign_endpoint_url = None
    svc._initialized = True
    svc._s3_client = MagicMock()
    monkeypatch.setattr(svc, "_is_production_storage_required", lambda: True)

    with pytest.raises(RuntimeError, match="S3_PRESIGN_ENDPOINT_URL"):
        svc.generate_presigned_url("private/lectures/l1.mp3")


def test_private_presign_uses_dedicated_presign_endpoint_client():
    svc = StorageService()
    svc.endpoint_url = "http://minio:9000"
    svc.presign_endpoint_url = "https://cdn.example.ir"
    svc.bucket_name = "my-bucket"
    presign_mock = MagicMock()
    presign_mock.generate_presigned_url.return_value = "https://cdn.example.ir/my-bucket/private/l1.mp3?X-Amz-Signature=ok"
    svc._s3_presign_client = presign_mock

    url = svc.generate_presigned_url("private/l1.mp3")
    assert url.startswith("https://cdn.example.ir/")
    assert "minio:9000" not in url
    presign_mock.generate_presigned_url.assert_called_once()
