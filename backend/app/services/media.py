"""Media validation, image processing and storage abstraction.

Bytes never enter PostgreSQL: the database stores metadata plus a storage key.
`LocalStorage` is the development backend; an S3-compatible backend implements
the same `StorageBackend` protocol for production (see docs/DECISIONS.md).
"""

from __future__ import annotations

import hashlib
import io
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ValidationError
from app.models import MediaFile, User
from app.models.enums import MediaKind, MediaVisibility, ProfileVisibility

ALLOWED_SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"GIF87a": "image/gif",
    b"GIF89a": "image/gif",
}

MAX_DIMENSIONS = {
    MediaKind.AVATAR: (512, 512),
    MediaKind.COVER: (1600, 600),
    MediaKind.ATTACHMENT: (2048, 2048),
}

# Videos are stored as uploaded: no transcoding in phase 2, but the container has to
# be one of these and the bytes have to carry the matching signature.
VIDEO_SIGNATURES = {
    b"\x00\x00\x00": ("video/mp4", ".mp4"),  # ftyp box; verified below
}
ALLOWED_VIDEO_MIME = {"video/mp4", "video/webm"}
THUMB_DIMENSIONS = (128, 128)


class StorageBackend(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...
    def path(self, key: str) -> Path: ...


class LocalStorage:
    """Stores files under MEDIA_ROOT, one directory per key prefix."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        target = (self.root / key).resolve()
        if not str(target).startswith(str(self.root.resolve())):
            raise ValidationError("Invalid storage key")
        return target

    def save(self, key: str, data: bytes) -> None:
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def delete(self, key: str) -> None:
        target = self._resolve(key)
        if target.exists():
            target.unlink()

    def exists(self, key: str) -> bool:
        return self._resolve(key).exists()

    def path(self, key: str) -> Path:
        return self._resolve(key)


storage: StorageBackend = LocalStorage(settings.media_root)


def set_storage(backend: StorageBackend) -> None:
    global storage
    storage = backend


@dataclass
class ProcessedImage:
    data: bytes
    thumbnail: bytes
    width: int
    height: int
    mime_type: str = "image/webp"


def detect_image_mime(data: bytes) -> str:
    for signature, mime in ALLOWED_SIGNATURES.items():
        if data.startswith(signature):
            return mime
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    raise ValidationError("Unsupported image format. Use JPEG, PNG, GIF or WebP.")


def _fit(image: Image.Image, box: tuple[int, int]) -> Image.Image:
    width, height = box
    if image.width <= width and image.height <= height:
        return image
    copy = image.copy()
    copy.thumbnail(box, Image.LANCZOS)
    return copy


def process_image(data: bytes, kind: MediaKind) -> ProcessedImage:
    if not data:
        raise ValidationError("The uploaded file is empty")
    if len(data) > settings.media_max_upload_mb * 1024 * 1024:
        raise ValidationError(f"Images must be smaller than {settings.media_max_upload_mb} MB")
    detect_image_mime(data)
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(data)) as opened:
            if opened.width * opened.height > settings.media_max_image_pixels:
                raise ValidationError("Image resolution is too large")
            image = opened.convert("RGB")
    except ValidationError:
        raise
    except UnidentifiedImageError as exc:
        raise ValidationError("That file is not a readable image") from exc
    except Exception as exc:  # noqa: BLE001 - Pillow raises several decode errors
        raise ValidationError("That image could not be processed") from exc

    if kind == MediaKind.AVATAR:
        side = min(image.width, image.height)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))
        image = _fit(image, MAX_DIMENSIONS[MediaKind.AVATAR])
    else:
        image = _fit(image, MAX_DIMENSIONS.get(kind, MAX_DIMENSIONS[MediaKind.COVER]))

    main_buffer = io.BytesIO()
    image.save(main_buffer, format="WEBP", quality=88, method=4)
    thumb = _fit(image, THUMB_DIMENSIONS)
    thumb_buffer = io.BytesIO()
    thumb.save(thumb_buffer, format="WEBP", quality=80, method=4)
    return ProcessedImage(
        data=main_buffer.getvalue(),
        thumbnail=thumb_buffer.getvalue(),
        width=image.width,
        height=image.height,
    )


def media_visibility_for(user: User) -> MediaVisibility:
    """Uploads inherit their owner's visibility; a private account means private media."""
    return (
        MediaVisibility.PRIVATE
        if user.profile.visibility == ProfileVisibility.PRIVATE
        else MediaVisibility.PUBLIC
    )


def media_url(media: MediaFile | None) -> str | None:
    if media is None or media.deleted_at is not None:
        return None
    return f"/api/v1/media/{media.id}"


def media_out(db: Session, media_id: uuid.UUID | None):
    """The public shape of one media row, or None when it is gone."""
    from app.schemas.user import MediaOut

    if media_id is None:
        return None
    media = db.get(MediaFile, media_id)
    if media is None or media.deleted_at is not None:
        return None
    return MediaOut(
        id=media.id,
        kind=media.kind.value,
        mime_type=media.mime_type,
        width=media.width,
        height=media.height,
        url=media_url(media) or "",
        thumbnail_url=f"/api/v1/media/{media.id}?variant=thumb" if media.thumbnail_key else None,
    )


def store_image(db: Session, user: User, data: bytes, kind: MediaKind, original_name: str | None = None) -> MediaFile:
    # An administrator may lower the image limit from the dashboard; the configured
    # value stays a hard ceiling, so a setting can never raise it past the deployment's.
    from app.services import platform_settings

    limit_mb = min(settings.media_max_upload_mb, platform_settings.get(db, "media_max_upload_mb"))
    if len(data) > limit_mb * 1024 * 1024:
        raise ValidationError(f"Images must be smaller than {limit_mb} MB")
    processed = process_image(data, kind)
    key = f"{kind.value}/{user.id}/{uuid.uuid4().hex}.webp"
    thumb_key = f"{kind.value}/{user.id}/{uuid.uuid4().hex}-thumb.webp"
    storage.save(key, processed.data)
    storage.save(thumb_key, processed.thumbnail)
    media = MediaFile(
        owner_id=user.id,
        kind=kind,
        storage_key=key,
        thumbnail_key=thumb_key,
        original_name=(original_name or "")[:255] or None,
        mime_type=processed.mime_type,
        byte_size=len(processed.data),
        width=processed.width,
        height=processed.height,
        checksum=hashlib.sha256(processed.data).hexdigest(),
        visibility=media_visibility_for(user),
    )
    db.add(media)
    db.flush()
    return media


def delete_media(db: Session, media: MediaFile | None) -> None:
    if media is None or media.deleted_at is not None:
        return
    storage.delete(media.storage_key)
    if media.thumbnail_key:
        storage.delete(media.thumbnail_key)
    media.deleted_at = datetime.now(timezone.utc)
    db.flush()


def detect_video_mime(data: bytes) -> str:
    """Recognise MP4 and WebM by their container signatures, not by the filename."""
    if len(data) > 12 and data[4:8] == b"ftyp":
        return "video/mp4"
    if len(data) > 4 and data[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"
    raise ValidationError("Unsupported video format. Use MP4 or WebM.")


def store_attachment(db: Session, user: User, data: bytes, original_name: str | None = None) -> MediaFile:
    """Store a post attachment: images are re-encoded, videos are kept as uploaded.

    Filenames on disk are always generated, so a hostile name can never reach the
    filesystem, and the stored mime type comes from the bytes rather than the client.
    """
    if not data:
        raise ValidationError("The uploaded file is empty")

    try:
        mime = detect_image_mime(data)
    except ValidationError:
        mime = None

    if mime is not None:
        from app.services import platform_settings

        limit_mb = min(settings.media_max_upload_mb, platform_settings.get(db, "media_max_upload_mb"))
        if len(data) > limit_mb * 1024 * 1024:
            raise ValidationError(f"Images must be smaller than {limit_mb} MB")
        processed = process_image(data, MediaKind.ATTACHMENT)
        key = f"attachment/{user.id}/{uuid.uuid4().hex}.webp"
        thumb_key = f"attachment/{user.id}/{uuid.uuid4().hex}-thumb.webp"
        storage.save(key, processed.data)
        storage.save(thumb_key, processed.thumbnail)
        media = MediaFile(
            owner_id=user.id,
            kind=MediaKind.ATTACHMENT,
            storage_key=key,
            thumbnail_key=thumb_key,
            original_name=(original_name or "")[:255] or None,
            mime_type=processed.mime_type,
            byte_size=len(processed.data),
            width=processed.width,
            height=processed.height,
            checksum=hashlib.sha256(processed.data).hexdigest(),
            visibility=media_visibility_for(user),
        )
        db.add(media)
        db.flush()
        return media

    video_mime = detect_video_mime(data)
    if len(data) > settings.media_max_video_mb * 1024 * 1024:
        raise ValidationError(f"Videos must be smaller than {settings.media_max_video_mb} MB")
    extension = ".mp4" if video_mime == "video/mp4" else ".webm"
    key = f"attachment/{user.id}/{uuid.uuid4().hex}{extension}"
    storage.save(key, data)
    media = MediaFile(
        owner_id=user.id,
        kind=MediaKind.ATTACHMENT,
        storage_key=key,
        original_name=(original_name or "")[:255] or None,
        mime_type=video_mime,
        byte_size=len(data),
        checksum=hashlib.sha256(data).hexdigest(),
        visibility=media_visibility_for(user),
    )
    db.add(media)
    db.flush()
    return media


def owned_image(db, user, media_id, *, what: str = "picture"):
    """An id the caller uploaded and that really is an image, or a clear refusal."""
    if media_id is None:
        return None
    from app.core.errors import ValidationError
    from app.models.media import MediaFile

    media = db.get(MediaFile, media_id)
    if media is None or media.deleted_at is not None or media.owner_id != user.id:
        raise ValidationError(f"You can only use an image you uploaded as a {what}")
    if not (media.mime_type or "").startswith("image/"):
        raise ValidationError(f"A {what} has to be an image")
    return media
