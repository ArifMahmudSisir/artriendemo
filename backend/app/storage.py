"""Private image storage under settings.upload_dir. Never mounted as static files."""
import io
import uuid
from typing import Literal

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError

from .config import settings

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
_FORMATS = {"JPEG": (".jpg", "image/jpeg"), "PNG": (".png", "image/png"), "WEBP": (".webp", "image/webp")}
_MEDIA_BY_EXT = {ext: media for ext, media in _FORMATS.values()}


def save_image(file: UploadFile, kind: Literal["photo", "fabric"]) -> str:
    """Validate (by decoding) and store an upload; return its path relative to upload_dir."""
    body = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(body) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image is larger than 8 MB.")
    try:
        with Image.open(io.BytesIO(body)) as img:
            fmt = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise HTTPException(415, "Upload a JPG, PNG or WEBP image.")
    if fmt not in _FORMATS:
        raise HTTPException(415, "Upload a JPG, PNG or WEBP image.")
    folder = settings.upload_dir / f"{kind}s"
    folder.mkdir(parents=True, exist_ok=True)
    rel = f"{kind}s/{uuid.uuid4().hex}{_FORMATS[fmt][0]}"
    (settings.upload_dir / rel).write_bytes(body)
    return rel


def file_response(rel_path: str) -> FileResponse:
    root = settings.upload_dir.resolve()
    full = (root / rel_path).resolve()
    if not full.is_relative_to(root) or not full.is_file():
        raise HTTPException(404, "Not found")
    media = _MEDIA_BY_EXT.get(full.suffix.lower(), "application/octet-stream")
    return FileResponse(full, media_type=media, headers={"Cache-Control": "private, max-age=3600"})
