"""
Dual Storage Engine (Hybrid Local Disk + S3-Compatible Cloud Object Storage).
Supports Liara S3, ArvanCloud S3, ParsPack, MinIO, and AWS S3 with transparent Local Fallback.
Complies with BACKEND_SYSTEM_DESIGN.md (Reliability Engine & Performance Engine).
Official Platform: حجت الاسلام دکتر زنجیرزن حسینی
"""
import os
import shutil
import logging
import tempfile
from pathlib import Path
from typing import Optional, Union, BinaryIO, Tuple
from urllib.parse import urlparse

from backend.app.core.config import settings

logger = logging.getLogger("platform.storage")


class StorageService:
    """
    Production-ready storage service providing seamless dual-mode storage:
    - Primary: S3-compatible cloud object storage (when configured and operational)
    - Fallback: Local disk storage in static/uploads/ (when S3 is unconfigured, testing, or unreachable)
    """

    def __init__(self):
        self.endpoint_url = os.getenv("S3_ENDPOINT_URL") or getattr(settings, "S3_ENDPOINT_URL", None)
        self.access_key = (
            os.getenv("S3_ACCESS_KEY_ID")
            or os.getenv("S3_ACCESS_KEY")
            or getattr(settings, "S3_ACCESS_KEY_ID", None)
            or getattr(settings, "S3_ACCESS_KEY", None)
        )
        self.secret_key = (
            os.getenv("S3_SECRET_ACCESS_KEY")
            or os.getenv("S3_SECRET_KEY")
            or getattr(settings, "S3_SECRET_ACCESS_KEY", None)
            or getattr(settings, "S3_SECRET_KEY", None)
        )
        self.bucket_name = (
            os.getenv("S3_BUCKET_NAME")
            or getattr(settings, "S3_BUCKET_NAME", "zanjirzan-media")
        )
        self.region_name = (
            os.getenv("S3_REGION")
            or os.getenv("S3_REGION_NAME")
            or getattr(settings, "S3_REGION", None)
            or getattr(settings, "S3_REGION_NAME", "us-east-1")
        )
        self.public_url = os.getenv("S3_PUBLIC_URL") or getattr(settings, "S3_PUBLIC_URL", None)
        self.presign_endpoint_url = (
            os.getenv("S3_PRESIGN_ENDPOINT_URL")
            or getattr(settings, "S3_PRESIGN_ENDPOINT_URL", None)
        )

        self.local_upload_dir = Path(__file__).resolve().parent.parent / "static" / "uploads"
        self.local_upload_dir.mkdir(parents=True, exist_ok=True)

        self._s3_client = None
        self._s3_presign_client = None
        self._initialized = False

    def _is_production_storage_required(self) -> bool:
        """In production (non-test), S3/object storage is mandatory and must fail closed."""
        is_test = bool(
            getattr(settings, "TESTING", False)
            or os.getenv("TESTING", "0") in ("1", "true", "True")
            or os.getenv("ENVIRONMENT") == "test"
            or getattr(settings, "ENVIRONMENT", "") == "test"
        )
        if is_test:
            return False
        env = (os.getenv("ENVIRONMENT") or getattr(settings, "ENVIRONMENT", "") or "").lower()
        return env == "production"

    def is_s3_enabled(self) -> bool:
        """
        Determines whether S3 credentials and endpoint are configured.
        In test environment, defaults to local fallback unless explicitly forced.
        """
        if (getattr(settings, "TESTING", False) or os.getenv("ENVIRONMENT") == "test") and not os.getenv("FORCE_S3_TEST"):
            return False
        return bool(self.endpoint_url and self.access_key and self.secret_key)

    def _get_client(self):
        """
        Lazy-initializes the boto3 S3 client with resilient connection timeouts.
        In production, fails closed with RuntimeError if S3 is unconfigured or unreachable.
        """
        if self._initialized:
            if self._s3_client is None and self._is_production_storage_required():
                raise RuntimeError("S3 object storage is required in production but unavailable.")
            return self._s3_client

        if not self.is_s3_enabled():
            if self._is_production_storage_required():
                raise RuntimeError("S3 object storage credentials/endpoint are not configured in production.")
            self._initialized = True
            return None

        try:
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region_name,
                config=Config(
                    signature_version="s3v4",
                    s3={"addressing_style": "path"},
                    connect_timeout=5,
                    read_timeout=15,
                ),
            )
            # Verify bucket accessibility or auto-create if permitted
            try:
                client.head_bucket(Bucket=self.bucket_name)
            except Exception:
                try:
                    client.create_bucket(Bucket=self.bucket_name)
                    logger.info("Successfully created S3 bucket: %s", self.bucket_name)
                except Exception as create_err:
                    logger.warning("Could not auto-create S3 bucket %s: %s", self.bucket_name, create_err)

            # Ensure read-only public policy is scoped strictly to public/* prefix (private/* stays locked)
            if os.getenv("S3_AUTO_PUBLIC_POLICY", "true").lower() == "true":
                self._ensure_public_prefix_policy(client)

            self._s3_client = client
            self._initialized = True
            logger.info("S3 Object Storage initialized for endpoint: %s", self.endpoint_url)
            return self._s3_client
        except Exception as exc:
            if self._is_production_storage_required():
                raise RuntimeError(f"Failed to initialize S3 client in production: {exc}") from exc
            logger.warning("boto3 unavailable or failed to initialize S3 client; falling back to local disk: %s", exc)
            self._initialized = True
            return None

    def upload_file(
        self,
        file_bytes: Union[bytes, bytearray],
        filename: str,
        content_type: str = "application/octet-stream",
        private: bool = False,
    ) -> str:
        """
        Uploads raw file bytes to S3 if configured, or saves to local disk fallback.
        When private=True, returns the bare object key so callers must issue
        authorization-checked presigned URLs instead of exposing direct public URLs.
        """
        client = self._get_client()
        if client:
            try:
                import io
                bio = io.BytesIO(file_bytes)
                client.upload_fileobj(
                    bio,
                    self.bucket_name,
                    filename,
                    ExtraArgs={"ContentType": content_type},
                )
                if private:
                    return filename
                if self.public_url:
                    return f"{self.public_url.rstrip('/')}/{filename}"
                return f"{self.endpoint_url.rstrip('/')}/{self.bucket_name}/{filename}"
            except Exception as exc:
                if self._is_production_storage_required():
                    raise RuntimeError(f"S3 upload failed in production for '{filename}': {exc}") from exc
                logger.error("S3 upload failed for '%s', falling back to local storage: %s", filename, exc)

        if self._is_production_storage_required():
            raise RuntimeError(f"S3 client unavailable in production; refusing public static fallback for '{filename}'.")

        # Local disk fallback (dev/test only)
        local_path = self._safe_local_path(filename)
        if not local_path:
            raise ValueError(f"Invalid local upload filename: {filename}")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        with open(local_path, "wb") as f:
            f.write(file_bytes)

        return filename if private else f"/static/uploads/{filename}"

    def upload_file_path(
        self,
        local_source_path: str,
        filename: str,
        content_type: str = "application/octet-stream",
        private: bool = False,
    ) -> str:
        """
        Streams a file from disk directly to S3 or local upload directory without loading it into RAM.
        """
        client = self._get_client()
        if client:
            try:
                client.upload_file(
                    local_source_path,
                    self.bucket_name,
                    filename,
                    ExtraArgs={"ContentType": content_type},
                )
                if private:
                    return filename
                if self.public_url:
                    return f"{self.public_url.rstrip('/')}/{filename}"
                return f"{self.endpoint_url.rstrip('/')}/{self.bucket_name}/{filename}"
            except Exception as exc:
                if self._is_production_storage_required():
                    raise RuntimeError(f"S3 upload failed in production for '{filename}': {exc}") from exc
                logger.error("S3 streaming upload failed for '%s', falling back to local storage: %s", filename, exc)

        if self._is_production_storage_required():
            raise RuntimeError(f"S3 client unavailable in production; refusing public static fallback for '{filename}'.")

        local_path = self._safe_local_path(filename)
        if not local_path:
            raise ValueError(f"Invalid local upload filename: {filename}")
        local_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(local_source_path, local_path)
        return filename if private else f"/static/uploads/{filename}"

    def migrate_local_uploads_to_s3(self, delete_local: bool = False) -> dict:
        """
        Migrates legacy files from static/uploads/ to S3/RustFS object storage.
        """
        client = self._get_client()
        if not client:
            raise RuntimeError("S3 client is not available for legacy upload migration.")

        migrated = []
        failed = []
        if not self.local_upload_dir.exists():
            return {"migrated": 0, "failed": 0, "keys": []}

        for path in self.local_upload_dir.rglob("*"):
            if not path.is_file():
                continue
            rel_key = path.relative_to(self.local_upload_dir).as_posix()
            try:
                client.upload_file(str(path), self.bucket_name, rel_key)
                migrated.append(rel_key)
                if delete_local:
                    path.unlink(missing_ok=True)
            except Exception as exc:
                logger.warning("Failed migrating legacy file '%s' to S3: %s", rel_key, exc)
                failed.append({"key": rel_key, "error": str(exc)})

        return {"migrated": len(migrated), "failed": len(failed), "keys": migrated, "errors": failed}

    def upload_file_obj(
        self,
        file_obj: BinaryIO,
        filename: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """
        Uploads a file-like object to S3 or local disk fallback.
        """
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)
        data = file_obj.read()
        return self.upload_file(data, filename, content_type)

    def delete_file(self, file_url_or_key: str) -> bool:
        """
        Deletes the file from S3 object storage or local disk storage.
        Extracts key/filename from URL or path.
        """
        if not file_url_or_key:
            return False

        object_key = self.extract_object_key(file_url_or_key)
        filename = object_key or file_url_or_key.split("?")[0].split("/")[-1]
        if not filename or ".." in Path(filename.replace("\\", "/")).parts:
            return False
        deleted_any = False

        # Attempt S3 deletion if client available
        client = self._get_client()
        if client:
            try:
                client.delete_object(Bucket=self.bucket_name, Key=filename)
                deleted_any = True
            except Exception as exc:
                logger.warning("Failed to delete S3 object '%s': %s", filename, exc)

        # Also remove from local disk if present (strictly confined to local_upload_dir)
        local_path = self._safe_local_path(filename)
        if local_path and local_path.exists():
            try:
                local_path.unlink()
                deleted_any = True
            except Exception as exc:
                logger.warning("Failed to remove local file '%s': %s", local_path, exc)

        return deleted_any

    def _ensure_public_prefix_policy(self, client) -> None:
        """Applies a read-only S3 bucket policy strictly to public/* so Caddy/CDN can serve public assets."""
        import json

        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Sid": "AllowPublicReadPrefix",
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{self.bucket_name}/public/*"],
                }
            ],
        }
        try:
            client.put_bucket_policy(Bucket=self.bucket_name, Policy=json.dumps(policy))
        except Exception as exc:
            logger.debug("Skipping S3 public/* bucket policy setup for '%s': %s", self.bucket_name, exc)

    def head_s3_object(self, file_url_or_key: str) -> Optional[dict]:
        """Returns S3 head_object metadata (ContentLength, ContentType) for an object key or URL."""
        object_key = self.extract_object_key(file_url_or_key)
        if not object_key:
            return None
        client = self._get_client()
        if not client:
            return None
        try:
            meta = client.head_object(Bucket=self.bucket_name, Key=object_key)
            return {
                "key": object_key,
                "size": int(meta.get("ContentLength") or 0),
                "content_type": meta.get("ContentType") or "application/octet-stream",
            }
        except Exception as exc:
            logger.warning("S3 head_object failed for '%s': %s", object_key, exc)
            return None

    def open_s3_object_stream(
        self,
        object_key: str,
        start: Optional[int] = None,
        end: Optional[int] = None,
    ):
        """Fetches a full or HTTP Range slice from S3/RustFS without buffering the entire file in memory."""
        client = self._get_client()
        if not client:
            return None
        params = {"Bucket": self.bucket_name, "Key": object_key}
        if start is not None and end is not None:
            params["Range"] = f"bytes={start}-{end}"
        resp = client.get_object(**params)
        return resp["Body"]

    @staticmethod
    def _is_internal_s3_endpoint(url: Optional[str]) -> bool:
        if not url:
            return False
        host = (urlparse(url).hostname or "").lower()
        return host in ("minio", "rustfs", "localhost", "127.0.0.1", "hayat-minio")

    def _get_presign_client(self):
        """Returns a boto3 client configured with S3_PRESIGN_ENDPOINT_URL when set."""
        if not self.presign_endpoint_url:
            return self._get_client()
        if self._s3_presign_client is not None:
            return self._s3_presign_client
        import boto3
        from botocore.client import Config

        self._s3_presign_client = boto3.client(
            "s3",
            endpoint_url=self.presign_endpoint_url,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            region_name=self.region_name,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        return self._s3_presign_client

    def generate_presigned_url(self, file_key: str, expiration_seconds: int = 900) -> str:
        """
        Generates a browser-reachable temporary signed URL (or public HTTPS URL for public/*).
        Never leaks internal Docker hostnames such as http://minio:9000 to browsers (6.4).
        """
        clean_key = self.extract_object_key(file_key)
        if not clean_key:
            clean_key = file_key.split("?")[0].lstrip("/")

        # Public prefix assets resolve directly via S3_PUBLIC_URL when configured
        if clean_key.startswith("public/") and self.public_url and not self._is_internal_s3_endpoint(self.public_url):
            return f"{self.public_url.rstrip('/')}/{clean_key}"

        presign_client = self._get_presign_client()
        if presign_client:
            # Refuse to emit browser URLs signed against an internal Docker hostname
            if not self.presign_endpoint_url and self._is_internal_s3_endpoint(self.endpoint_url):
                if self._is_production_storage_required():
                    raise RuntimeError(
                        "S3_PRESIGN_ENDPOINT_URL must be set to a browser-reachable HTTPS URL when "
                        "S3_ENDPOINT_URL is an internal Docker address; use /api/v1/stream/* for private media."
                    )
            try:
                return presign_client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self.bucket_name, "Key": clean_key},
                    ExpiresIn=expiration_seconds,
                )
            except Exception as exc:
                if self._is_production_storage_required():
                    raise RuntimeError(f"Failed to generate presigned S3 URL in production for '{clean_key}': {exc}") from exc
                logger.warning("Failed to generate presigned S3 URL for '%s': %s", clean_key, exc)

        if self._is_production_storage_required():
            raise RuntimeError(f"S3 client unavailable in production; refusing public static URL fallback for '{clean_key}'.")

        return f"/static/uploads/{clean_key}"

    def extract_object_key(self, file_url_or_key: str) -> str:
        """Extracts S3/MinIO object key from a full URL, /media/ path, /static/uploads/ path, or bare key."""
        clean = (file_url_or_key or "").split("?")[0].strip()
        if not clean:
            return ""
        if self.public_url and clean.startswith(self.public_url.rstrip("/") + "/"):
            return clean[len(self.public_url.rstrip("/") + "/"):]
        if "/media/public/" in clean:
            return "public/" + clean.split("/media/public/")[-1].lstrip("/")
        if "/media/private/" in clean:
            return "private/" + clean.split("/media/private/")[-1].lstrip("/")
        if "/static/uploads/" in clean:
            return clean.split("/static/uploads/")[-1].lstrip("/")
        if clean.startswith("http://") or clean.startswith("https://"):
            path_part = urlparse(clean).path.lstrip("/")
            bucket_prefix = f"{self.bucket_name}/"
            if path_part.startswith(bucket_prefix):
                return path_part[len(bucket_prefix):]
            return path_part
        return clean.lstrip("/")

    def _safe_local_path(self, rel_key: str) -> Optional[Path]:
        """Resolves rel_key strictly inside self.local_upload_dir, rejecting path traversal or absolute escapes."""
        clean_key = (rel_key or "").replace("\\", "/").lstrip("/")
        if not clean_key:
            return None
        if len(clean_key) >= 2 and clean_key[1] == ":" and clean_key[0].isalpha():
            return None
        if ".." in Path(clean_key).parts:
            return None
        base = self.local_upload_dir.resolve()
        candidate = (base / clean_key).resolve()
        try:
            candidate.relative_to(base)
        except ValueError:
            return None
        if candidate == base:
            return None
        return candidate

    def resolve_to_local_path(self, file_url_or_key: str) -> Tuple[Optional[Path], bool]:
        """
        Resolves a local static upload path OR an S3/MinIO URL/object_key to a local file path.
        Returns (local_path, is_temp_file). Caller MUST unlink temp_file when is_temp_file is True.
        """
        if not file_url_or_key:
            return None, False

        clean = file_url_or_key.split("?")[0].strip()
        if clean.startswith("\\\\"):
            return None, False
        if "://" in clean and not (clean.startswith("http://") or clean.startswith("https://")):
            return None, False
        if "/static/uploads/" in clean:
            fname = clean.split("/static/uploads/")[-1].lstrip("/")
            candidate = self._safe_local_path(fname)
            if candidate and candidate.exists():
                return candidate, False
            if candidate is None:
                return None, False
        elif clean.startswith("/"):
            return None, False

        object_key = self.extract_object_key(clean)
        if not object_key:
            return None, False

        # Check local disk by object_key as well (strictly confined to local_upload_dir)
        local_candidate = self._safe_local_path(object_key)
        if local_candidate and local_candidate.exists():
            return local_candidate, False
        if not (clean.startswith("http://") or clean.startswith("https://")) and local_candidate is None:
            return None, False

        client = self._get_client()
        if client:
            suffix = Path(object_key).suffix or ".bin"
            fd, tmp_name = tempfile.mkstemp(prefix="hayat_worker_", suffix=suffix)
            os.close(fd)
            tmp_path = Path(tmp_name)
            try:
                client.download_file(self.bucket_name, object_key, str(tmp_path))
                return tmp_path, True
            except Exception as exc:
                logger.warning("Failed to download S3 object '%s' from bucket '%s': %s", object_key, self.bucket_name, exc)
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
                return None, False

        return None, False


storage_service = StorageService()
