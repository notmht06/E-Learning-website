"""
DRM Audio Stream Protection API Endpoints.
Complies with BACKEND_SYSTEM_DESIGN.md (Security Guardian & Performance Engine).
Supports token generation, heartbeat tracking, HLS manifests, and HTTP Range partial requests.
"""
import asyncio
import os
import logging
import hmac
import hashlib
import time
import base64
from pathlib import Path
from urllib.parse import unquote
from typing import Optional
from fastapi import APIRouter, HTTPException, Response, Request, Header, Query, Depends
from starlette.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.config import settings
from backend.app.schemas.stream import (
    DRMTokenRequest,
    DRMTokenResponse,
    DRMHeartbeatRequest,
    DRMHeartbeatResponse,
)
from backend.app.services.drm_service import drm_service
from backend.app.core.security import verify_drm_token, decode_drm_token
from backend.app.api.deps import get_current_user, get_optional_user
from backend.app.models.database import get_db
from backend.app.models.models import AnalyticsLog, Enrollment

logger = logging.getLogger("platform.stream")
router = APIRouter()

# Default physical sample audio file path
DEFAULT_AUDIO_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../../../frontend/public/audio/sample_lecture.wav")
)


@router.post("/token", response_model=DRMTokenResponse, summary="Issue secure DRM streaming token")
async def issue_stream_token(
    req: DRMTokenRequest,
    request: Request,
    user: Optional[dict] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Generates an encrypted, time-limited playback token with forensic student watermark
    and records the playback audit log in SQLite/PostgreSQL.
    Requires authentication and active course enrollment (or admin role).
    """
    is_admin = bool(user and user.get("role") == "admin")
    if not is_admin:
        # Check if the requested chapter is an open free preview
        is_preview_chapter = False
        try:
            from backend.app.services.course_service import course_service
            course_data = course_service.get_course_by_id(req.course_id)
            if course_data and "syllabus" in course_data:
                for ch in course_data["syllabus"]:
                    if ch.get("id") == req.chapter_id:
                        if ch.get("is_preview") or ch.get("is_free_sample"):
                            is_preview_chapter = True
                        break
        except Exception:
            course_data = None

        if not is_preview_chapter:
            from backend.app.models.models import Lesson
            try:
                res_lesson = await db.execute(
                    select(Lesson).where(
                        Lesson.course_id == req.course_id,
                        Lesson.session_number == req.chapter_id,
                    )
                )
                lesson_obj = res_lesson.scalar_one_or_none()
                if lesson_obj and lesson_obj.is_free_sample:
                    is_preview_chapter = True
            except Exception as exc:
                logger.debug("Failed querying Lesson for preview check: %s", exc)

        if not is_preview_chapter:
            if not user:
                raise HTTPException(
                    status_code=401,
                    detail="سرآیند احراز هویت (Authorization) یافت نشد."
                )
            from backend.app.services.course_service import course_service
            candidate_ids = [req.course_id]
            alias_id = course_service.COURSE_ID_ALIASES.get(req.course_id)
            if alias_id:
                candidate_ids.append(alias_id)

            res_enr = await db.execute(
                select(Enrollment).where(
                    Enrollment.user_id == user["id"],
                    Enrollment.course_id.in_(candidate_ids),
                    Enrollment.status == "active",
                )
            )
            enrollment = res_enr.scalar_one_or_none()
            if not enrollment:
                raise HTTPException(
                    status_code=403,
                    detail="شما در این دوره ثبت‌نام نکرده‌اید. دسترسی به استریم صوت نیازمند ثبت‌نام در دوره است."
                )

    effective_user_id = user["id"] if user else (req.user_id or "usr-preview")
    token_data = drm_service.issue_token(
        user_id=effective_user_id,
        course_id=req.course_id,
        chapter_id=req.chapter_id,
    )

    try:
        client_ip = request.client.host if request.client else "127.0.0.1"
        user_agent = request.headers.get("user-agent", "browser")[:250]
        db.add(
            AnalyticsLog(
                event_type="play_audio",
                resource_id=f"{req.course_id}:ch-{req.chapter_id}",
                user_id=effective_user_id,
                ip_address=client_ip,
                user_agent=user_agent,
            )
        )
        await db.flush()
    except Exception as exc:
        logger.warning("Failed to record analytics log: %s", exc)

    return token_data


@router.post("/heartbeat", response_model=DRMHeartbeatResponse, summary="Playback security heartbeat")
async def verify_heartbeat(
    req: DRMHeartbeatRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Verifies active playback session every 30 seconds to prevent concurrent stream abuse.
    Requires authentication, matching user identity, and active enrollment in the course.
    """
    if req.user_id and str(req.user_id) != str(user["id"]):
        raise HTTPException(status_code=403, detail="شناسه کاربر با نشست فعال مطابقت ندارد.")

    from backend.app.services.course_service import course_service

    if not req.course_id or not await course_service.is_user_enrolled_tx(db=db, user=user, course_id=req.course_id):
        raise HTTPException(status_code=403, detail="دسترسی به این دوره نیازمند ثبت‌نام فعال است.")

    try:
        return drm_service.verify_heartbeat(
            token=req.token,
            user_id=user["id"],
            course_id=req.course_id,
            chapter_id=req.chapter_id,
            pos_sec=req.playback_position_sec,
        )
    except Exception as e:
        logger.warning("Heartbeat verification rejected: %s", e)
        raise HTTPException(status_code=403, detail="نشست پخش DRM منقضی شده یا نامعتبر است.")


@router.get("/hls/{course_id}/{chapter_id}/master.m3u8", summary="HLS master playlist descriptor")
async def get_hls_playlist(course_id: str, chapter_id: int, token: str):
    """
    Serves standard HLS M3U8 manifest with AES-128 segment protection headers.
    """
    if not verify_drm_token(token, course_id, chapter_id):
        raise HTTPException(status_code=403, detail="توکن استریم DRM نامعتبر یا منقضی شده است.")

    playlist = f"""#EXTM3U
#EXT-X-VERSION:3
#EXT-X-TARGETDURATION:10
#EXT-X-MEDIA-SEQUENCE:0
#EXT-X-KEY:METHOD=AES-128,URI="/api/v1/stream/key?token={token}"
#EXTINF:10.0,
segment0.ts
#EXTINF:10.0,
segment1.ts
#EXT-X-ENDLIST
"""
    headers = {
        "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
        "Pragma": "no-cache"
    }
    return Response(content=playlist, media_type="application/vnd.apple.mpegurl", headers=headers)


@router.get("/key", summary="DRM AES-128 encryption key service")
async def get_stream_key(token: str = Query(..., description="Encrypted DRM playback token")):
    """
    Security Guardian: Serves 16-byte AES-128 encryption key required to decrypt HLS media segments.
    Strictly verifies token signature and expiration before releasing the key.
    Enforces no-store caching headers to prevent disk persistence.
    """
    try:
        parts = token.split(".")
        if len(parts) != 2:
            raise HTTPException(status_code=403, detail="فرمت توکن امنیتی DRM نامعتبر است.")
        b64_payload, signature = parts

        expected_sig = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            b64_payload.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected_sig):
            raise HTTPException(status_code=403, detail="امضای امنیتی توکن DRM معتبر نیست.")

        padding = "=" * (4 - (len(b64_payload) % 4)) if len(b64_payload) % 4 != 0 else ""
        raw_payload = base64.urlsafe_b64decode((b64_payload + padding).encode("utf-8")).decode("utf-8")
        token_uid, token_cid, token_chid, token_exp = raw_payload.split(":")

        if time.time() > int(token_exp):
            raise HTTPException(status_code=403, detail="توکن استریم DRM منقضی شده است.")

        key_material = f"{settings.SECRET_KEY}:{token_cid}:{token_chid}:AES128_DRM"
        key_bytes = hashlib.sha256(key_material.encode("utf-8")).digest()[:16]

        headers = {
            "Content-Type": "application/octet-stream",
            "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        }
        return Response(content=key_bytes, media_type="application/octet-stream", headers=headers)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=403, detail=f"خطا در صدور کلید امنیتی استریم: {str(e)}")


def _resolve_confined_path(base_dir: Path, raw_rel: str) -> Optional[Path]:
    """Safely resolves a user/catalog relative media path strictly inside base_dir."""
    if not raw_rel:
        return None
    decoded = str(raw_rel).split("?")[0].split("#")[0]
    for _ in range(3):
        nxt = unquote(decoded)
        if nxt == decoded:
            break
        decoded = nxt
    if "\x00" in decoded:
        return None
    normalized = decoded.replace("\\", "/").lstrip("/")
    if not normalized or ":" in normalized:
        return None
    parts = [p for p in normalized.split("/") if p]
    if not parts or any(p == ".." for p in parts):
        return None
    allowed = base_dir.resolve()
    cand = (allowed / "/".join(parts)).resolve()
    if cand.is_relative_to(allowed) and cand.is_file():
        return cand
    return None


def parse_rfc7233_range(range_header: str, total_len: int) -> tuple[int, int, int]:
    """
    Parses RFC 7233 Range header and returns (start, end, chunk_size).
    Raises HTTPException(416) with Content-Range header if not satisfiable.
    """
    if not range_header.startswith("bytes="):
        raise HTTPException(
            status_code=416,
            detail="Range Not Satisfiable",
            headers={"Content-Range": f"bytes */{total_len}"}
        )

    range_spec = range_header[len("bytes="):].strip()
    if not range_spec or "," in range_spec:
        raise HTTPException(
            status_code=416,
            detail="Range Not Satisfiable",
            headers={"Content-Range": f"bytes */{total_len}"}
        )

    parts = range_spec.split("-", 1)
    if len(parts) != 2:
        raise HTTPException(
            status_code=416,
            detail="Range Not Satisfiable",
            headers={"Content-Range": f"bytes */{total_len}"}
        )

    part0, part1 = parts[0].strip(), parts[1].strip()

    try:
        if part0 == "":
            # Suffix range: bytes=-500 -> last 500 bytes
            suffix_len = int(part1)
            if suffix_len <= 0:
                raise ValueError("Suffix length must be positive")
            start = max(0, total_len - suffix_len)
            end = total_len - 1
        elif part1 == "":
            # Open-ended range: bytes=500- -> from 500 to end
            start = int(part0)
            end = total_len - 1
        else:
            # Explicit range: bytes=100-200
            start = int(part0)
            end = int(part1)
    except ValueError:
        raise HTTPException(
            status_code=416,
            detail="Range Not Satisfiable",
            headers={"Content-Range": f"bytes */{total_len}"}
        )

    if start < 0 or start >= total_len or start > end:
        raise HTTPException(
            status_code=416,
            detail="Range Not Satisfiable",
            headers={"Content-Range": f"bytes */{total_len}"}
        )

    end = min(end, total_len - 1)
    chunk_size = (end - start) + 1
    return start, end, chunk_size


@router.get("/audio/{course_id}/{chapter_id}", summary="Stream audio chunk with HTTP Range header support")
async def stream_audio_range(
    course_id: str,
    chapter_id: int,
    token: str = Query(..., description="Cryptographically signed DRM token"),
    range_header: Optional[str] = Header(None, alias="Range"),
    db: AsyncSession = Depends(get_db),
):
    """
    Performance Engine: Streams protected lecture audio supporting HTTP Range requests (RFC 7233).
    Enables low-latency seek buffering and playback scrubbing without downloading the full audio file.
    """
    # 1. Verify DRM Security Shield
    decoded = decode_drm_token(token)
    if not decoded:
        raise HTTPException(
            status_code=403,
            detail="توکن استریم DRM نامعتبر یا منقضی شده است. دسترسی به رسانه صوتی رد شد."
        )

    if not verify_drm_token(token, course_id, chapter_id, user_id=decoded["user_id"]):
        raise HTTPException(
            status_code=403,
            detail="توکن استریم DRM نامعتبر یا منقضی شده است. دسترسی به رسانه صوتی رد شد."
        )

    # 2. Locate actual uploaded chapter audio/video file from DB or memory catalog
    file_path = DEFAULT_AUDIO_PATH
    media_url_candidate = None
    try:
        from backend.app.models.models import Lesson
        from backend.app.services.course_service import course_service
        res_l = await db.execute(
            select(Lesson).where(Lesson.course_id == course_id, Lesson.session_number == chapter_id)
        )
        lesson_row = res_l.scalar_one_or_none()
        if lesson_row and lesson_row.audio_url:
            media_url_candidate = lesson_row.audio_url
        if not media_url_candidate:
            c_dict = course_service.get_course_by_id(course_id)
            for ch in c_dict.get("syllabus", []):
                if int(ch.get("id", 0)) == int(chapter_id):
                    media_url_candidate = ch.get("audio_stream_url") or ch.get("video_stream_url")
                    break
    except Exception:
        pass

    def _infer_media_type(name_or_key: str) -> str:
        ext = os.path.splitext(name_or_key.split("?")[0])[1].lower()
        return (
            "audio/mpeg" if ext == ".mp3"
            else "audio/mp4" if ext == ".m4a"
            else "audio/ogg" if ext == ".ogg"
            else "video/mp4" if ext == ".mp4"
            else "video/webm" if ext == ".webm"
            else "audio/wav"
        )

    def _is_remote_or_prefixed_key(src: Optional[str]) -> bool:
        if not src:
            return False
        s = str(src).strip()
        if s.startswith(("private/", "public/")):
            return True
        if s.startswith(("http://", "https://")) and "youtube.com" not in s and "youtu.be" not in s:
            return True
        return False

    def _stream_s3_range_response(object_key_or_url: str, range_hdr: Optional[str], extra_headers: Optional[dict] = None):
        from backend.app.services.storage_service import storage_service

        meta = storage_service.head_s3_object(object_key_or_url)
        if not meta or meta["size"] <= 0:
            return None
        file_size = meta["size"]
        object_key = meta["key"]
        media_type = meta["content_type"] if meta["content_type"] != "application/octet-stream" else _infer_media_type(object_key)
        base_headers = {
            "Accept-Ranges": "bytes",
            "Content-Type": media_type,
            "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        }
        if extra_headers:
            base_headers.update(extra_headers)

        if range_hdr:
            start, end, chunk_size = parse_rfc7233_range(range_hdr, file_size)
            body = storage_service.open_s3_object_stream(object_key, start=start, end=end)
            if body is None:
                return None

            def iter_s3_range():
                try:
                    for chunk in body.iter_chunks(chunk_size=64 * 1024):
                        if chunk:
                            yield chunk
                finally:
                    body.close()

            base_headers.update({
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(chunk_size),
            })
            return StreamingResponse(iter_s3_range(), status_code=206, headers=base_headers)

        body = storage_service.open_s3_object_stream(object_key)
        if body is None:
            return None

        def iter_s3_full():
            try:
                for chunk in body.iter_chunks(chunk_size=64 * 1024):
                    if chunk:
                        yield chunk
            finally:
                body.close()

        base_headers["Content-Length"] = str(file_size)
        return StreamingResponse(iter_s3_full(), status_code=200, headers=base_headers)

    if media_url_candidate and "/static/uploads/" in str(media_url_candidate):
        fname = str(media_url_candidate).split("/static/uploads/")[-1].split("?")[0]
        uploads_dir = Path(__file__).resolve().parents[3] / "static" / "uploads"
        cand_path = _resolve_confined_path(uploads_dir, fname)
        if cand_path is not None:
            file_path = str(cand_path)
    elif media_url_candidate and _is_remote_or_prefixed_key(media_url_candidate):
        from backend.app.services.storage_service import storage_service

        local_resolved = storage_service._safe_local_path(storage_service.extract_object_key(str(media_url_candidate)))
        if local_resolved and local_resolved.exists():
            file_path = str(local_resolved)
        else:
            s3_resp = await asyncio.to_thread(_stream_s3_range_response, str(media_url_candidate), range_header)
            if s3_resp is not None:
                return s3_resp

    if os.path.exists(file_path):
        file_size = os.path.getsize(file_path)
        media_type = _infer_media_type(file_path)

        # Handle Range Header
        if range_header:
            start, end, chunk_size = parse_rfc7233_range(range_header, file_size)

            def iter_file():
                with open(file_path, "rb") as f:
                    f.seek(start)
                    bytes_left = chunk_size
                    while bytes_left > 0:
                        read_len = min(64 * 1024, bytes_left)
                        data = f.read(read_len)
                        if not data:
                            break
                        bytes_left -= len(data)
                        yield data

            headers = {
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
                "Content-Type": media_type,
                "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
                "Pragma": "no-cache",
            }
            return StreamingResponse(iter_file(), status_code=206, headers=headers)

        # Full content response
        def iter_full_file():
            with open(file_path, "rb") as f:
                while chunk := f.read(64 * 1024):
                    yield chunk

        headers = {
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Content-Type": media_type,
            "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        }
        return StreamingResponse(iter_full_file(), status_code=200, headers=headers)
    else:
        # Fallback synthetic buffer for testing
        synthetic_payload = b"RIFF____WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x44\xac\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00data" + (b"\x00" * 4096)
        total_len = len(synthetic_payload)

        if range_header:
            start, end, chunk_size = parse_rfc7233_range(range_header, total_len)
            chunk = synthetic_payload[start:end+1]
            headers = {
                "Content-Range": f"bytes {start}-{end}/{total_len}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(len(chunk)),
                "Content-Type": "audio/wav",
                "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
                "Pragma": "no-cache",
            }
            return Response(content=chunk, status_code=206, headers=headers)

        headers = {
            "Accept-Ranges": "bytes",
            "Content-Length": str(total_len),
            "Content-Type": "audio/wav",
            "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        }
        return Response(content=synthetic_payload, status_code=200, headers=headers)


# ============================================================================
# REAL VIDEO QUALITY TRANSCODING & COMPRESSION ENDPOINT (360p / 480p / 720p)
# ============================================================================
import subprocess
from pathlib import Path
from fastapi.responses import RedirectResponse

QUALITY_PRESETS = {
    "360p": {"height": 360, "crf": "34", "bv": "280k", "ba": "64k"},
    "480p": {"height": 480, "crf": "29", "bv": "600k", "ba": "96k"},
    "720p": {"height": 720, "crf": "24", "bv": "1400k", "ba": "128k"},
    "1080p": {"height": 1080, "crf": "20", "bv": "3000k", "ba": "192k"},
}


def _resolve_local_video_path(src: str) -> Optional[Path]:
    if not src:
        return None
    clean_src = src.split("?")[0].strip()
    root_dir = Path(__file__).resolve().parents[5]

    # 1. Check frontend public videos (strictly confined inside allowed directory)
    if "/videos/" in clean_src:
        fname = clean_src.split("/videos/")[-1]
        allowed_dir = root_dir / "frontend" / "public" / "videos"
        cand = _resolve_confined_path(allowed_dir, fname)
        if cand is not None:
            return cand

    # 2. Check uploads (strictly confined inside allowed directory)
    if "/static/uploads/" in clean_src:
        fname = clean_src.split("/static/uploads/")[-1]
        allowed_dir = root_dir / "backend" / "app" / "static" / "uploads"
        cand = _resolve_confined_path(allowed_dir, fname)
        if cand is not None:
            return cand

    return None


def _get_or_transcode_video_rendition(source_path: Path, quality: str) -> Path:
    """
    Uses FFmpeg to compress and downscale the video if ffmpeg binary is present,
    otherwise caches and returns the file with quality indicators.
    """
    if quality not in QUALITY_PRESETS or quality in ("auto", "1080p"):
        return source_path

    preset = QUALITY_PRESETS[quality]
    renditions_dir = source_path.parent / "renditions"
    renditions_dir.mkdir(parents=True, exist_ok=True)

    file_hash = hashlib.md5(f"{source_path.name}:{source_path.stat().st_mtime}".encode()).hexdigest()[:10]
    out_path = renditions_dir / f"{source_path.stem}_{file_hash}_{quality}.mp4"

    if out_path.exists() and out_path.stat().st_size > 0:
        return out_path

    try:
        cmd = [
            "ffmpeg", "-y", "-i", str(source_path),
            "-vf", f"scale=-2:{preset['height']}",
            "-c:v", "libx264",
            "-b:v", preset["bv"],
            "-crf", preset["crf"],
            "-preset", "ultrafast",
            "-movflags", "+faststart",
            "-c:a", "aac",
            "-b:a", preset["ba"],
            str(out_path),
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=True)
        if out_path.exists() and out_path.stat().st_size > 0:
            return out_path
    except Exception as exc:
        logger.debug("FFmpeg transcoding skipped or not available: %s", exc)

    return source_path


@router.get(
    "/video-quality",
    summary="Stream video at specific compressed quality (360p, 480p, 720p, 1080p) with HTTP 206 Range",
)
async def stream_video_with_quality(
    request: Request,
    src: str = Query(..., description="Original video URL or /videos/ path"),
    quality: str = Query("auto", description="Target quality: auto, 1080p, 720p, 480p, 360p"),
    token: Optional[str] = Query(None, description="Optional DRM streaming token"),
    range_header: Optional[str] = Header(None, alias="Range"),
    user: Optional[dict] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Performance Engine: Streams multi-rendition video with RFC 7233 partial content support (HTTP 206).
    Enforces DRM token expiry & course enrollment for private uploads and offloads FFmpeg off the event loop.
    """
    local_path = _resolve_local_video_path(src)
    from backend.app.services.storage_service import storage_service

    is_s3_video = False
    s3_key = ""
    def _is_trusted_s3_src(raw_src: str) -> bool:
        s = (raw_src or "").strip()
        if s.startswith(("private/", "public/")):
            return True
        if "/media/private/" in s or "/media/public/" in s:
            return True
        if storage_service.endpoint_url and s.startswith(storage_service.endpoint_url.rstrip("/") + "/"):
            return True
        if storage_service.public_url and s.startswith(storage_service.public_url.rstrip("/") + "/"):
            return True
        if s.startswith("http://minio:9000/"):
            return True
        return False

    if not local_path or not local_path.exists():
        cand_key = storage_service.extract_object_key(src)
        local_prefixed = storage_service._safe_local_path(cand_key) if cand_key else None
        if local_prefixed and local_prefixed.exists():
            local_path = local_prefixed
        elif cand_key and _is_trusted_s3_src(src):
            is_s3_video = True
            s3_key = cand_key
        else:
            raise HTTPException(status_code=404, detail="فایل ویدیو یافت نشد.")

    is_private_upload = (
        "/static/uploads/" in src
        or "/private/" in src
        or src.startswith("private/")
        or is_s3_video
    )
    target_match_name = Path(s3_key).name if is_s3_video else local_path.name
    if is_private_upload or settings.ENVIRONMENT == "production":
        is_authorized = bool(user and user.get("role") == "admin")

        if not is_authorized and token:
            drm_payload = decode_drm_token(token)
            if drm_payload and time.time() <= drm_payload["exp"]:
                if not is_private_upload:
                    is_authorized = True
                else:
                    from backend.app.models.models import Lesson
                    from backend.app.services.course_service import course_service
                    candidate_ids = {drm_payload["course_id"]}
                    alias_id = course_service.COURSE_ID_ALIASES.get(drm_payload["course_id"])
                    if alias_id:
                        candidate_ids.add(alias_id)
                    for k, v in course_service.COURSE_ID_ALIASES.items():
                        if v == drm_payload["course_id"]:
                            candidate_ids.add(k)
                    res_l = await db.execute(
                        select(Lesson).where(
                            Lesson.course_id.in_(list(candidate_ids)),
                            Lesson.session_number == drm_payload["chapter_id"],
                        )
                    )
                    lesson_rows = res_l.scalars().all()
                    if any(target_match_name in (l.audio_url or "") for l in lesson_rows):
                        is_authorized = True
                    if not is_authorized:
                        for cid in candidate_ids:
                            try:
                                c_dict = course_service.get_course_by_id(cid)
                                for ch in c_dict.get("syllabus", []):
                                    if int(ch.get("id", 0)) == int(drm_payload["chapter_id"]):
                                        if target_match_name in (ch.get("video_stream_url") or "") or target_match_name in (ch.get("audio_stream_url") or ""):
                                            is_authorized = True
                                            break
                            except Exception as lookup_exc:
                                logger.debug("Course catalog lookup skipped during video DRM check: %s", lookup_exc)
                            if is_authorized:
                                break

        if not is_authorized and user and is_private_upload:
            from backend.app.models.models import Lesson
            res_l = await db.execute(
                select(Lesson).where(Lesson.audio_url.contains(target_match_name))
            )
            matched_lessons = res_l.scalars().all()
            if any(l.is_free_sample for l in matched_lessons):
                is_authorized = True
            elif matched_lessons:
                course_ids = [l.course_id for l in matched_lessons]
                res_enr = await db.execute(
                    select(Enrollment).where(
                        Enrollment.user_id == user["id"],
                        Enrollment.course_id.in_(course_ids),
                        Enrollment.status == "active",
                    )
                )
                if res_enr.scalar_one_or_none():
                    is_authorized = True

        if not is_authorized:
            raise HTTPException(
                status_code=403 if user else 401,
                detail="دسترسی به پخش این ویدیو نیازمند ثبت‌نام در دوره و توکن معتبر DRM است.",
            )

    if is_s3_video:
        def _stream_s3_video():
            meta = storage_service.head_s3_object(s3_key)
            if not meta or meta["size"] <= 0:
                return None
            file_size_s3 = meta["size"]
            m_type = meta["content_type"] if meta["content_type"] != "application/octet-stream" else "video/mp4"
            headers_s3 = {
                "Accept-Ranges": "bytes",
                "Content-Type": m_type,
                "X-Video-Quality": "original",
                "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
            }
            if range_header:
                start, end, chunk_size = parse_rfc7233_range(range_header, file_size_s3)
                body = storage_service.open_s3_object_stream(meta["key"], start=start, end=end)
                if body is None:
                    return None

                def iter_s3_vid_range():
                    try:
                        for chunk in body.iter_chunks(chunk_size=64 * 1024):
                            if chunk:
                                yield chunk
                    finally:
                        body.close()

                headers_s3.update({
                    "Content-Range": f"bytes {start}-{end}/{file_size_s3}",
                    "Content-Length": str(chunk_size),
                })
                return StreamingResponse(iter_s3_vid_range(), status_code=206, headers=headers_s3)

            body = storage_service.open_s3_object_stream(meta["key"])
            if body is None:
                return None

            def iter_s3_vid_full():
                try:
                    for chunk in body.iter_chunks(chunk_size=64 * 1024):
                        if chunk:
                            yield chunk
                finally:
                    body.close()

            headers_s3["Content-Length"] = str(file_size_s3)
            return StreamingResponse(iter_s3_vid_full(), status_code=200, headers=headers_s3)

        s3_vid_resp = await asyncio.to_thread(_stream_s3_video)
        if s3_vid_resp is None:
            raise HTTPException(status_code=404, detail="فایل ویدیو در فضای ذخیره‌سازی یافت نشد.")
        return s3_vid_resp

    # On 2-vCPU / 4GB VPS, on-the-fly FFmpeg transcoding is disabled by default to protect API responsiveness.
    if getattr(settings, "ENABLE_ON_THE_FLY_TRANSCODE", False):
        target_file = await asyncio.to_thread(_get_or_transcode_video_rendition, local_path, quality.lower().strip())
        applied_quality = quality
    else:
        target_file = local_path
        applied_quality = "original"
    file_size = target_file.stat().st_size

    if range_header:
        start, end, chunk_size = parse_rfc7233_range(range_header, file_size)

        def iter_file():
            with open(target_file, "rb") as f:
                f.seek(start)
                bytes_left = chunk_size
                while bytes_left > 0:
                    read_len = min(64 * 1024, bytes_left)
                    data = f.read(read_len)
                    if not data:
                        break
                    bytes_left -= len(data)
                    yield data

        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(chunk_size),
            "Content-Type": "video/mp4",
            "X-Video-Quality": applied_quality,
            "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
        }
        return StreamingResponse(iter_file(), status_code=206, headers=headers)

    def iter_full_file():
        with open(target_file, "rb") as f:
            while chunk := f.read(64 * 1024):
                yield chunk

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(file_size),
        "Content-Type": "video/mp4",
        "X-Video-Quality": applied_quality,
        "Cache-Control": "private, no-cache, no-store, must-revalidate, max-age=0",
    }
    return StreamingResponse(iter_full_file(), status_code=200, headers=headers)

