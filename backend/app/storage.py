import shutil
from pathlib import Path
from typing import BinaryIO
from app.config import settings

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a"}


class UploadValidationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def validate_upload(filename: str, size_bytes: int) -> None:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UploadValidationError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            status_code=415,
        )
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise UploadValidationError(
            f"File too large ({size_bytes / 1024 / 1024:.1f}MB). Max is {settings.max_upload_size_mb}MB.",
            status_code=413,
        )
    if size_bytes == 0:
        raise UploadValidationError("Uploaded file is empty", status_code=400)


def save_upload(file_obj: BinaryIO, filename: str, meeting_id: str) -> Path:
    ext = Path(filename or "").suffix.lower()
    dest = settings.audio_storage_path / f"{meeting_id}{ext}"
    with dest.open("wb") as out:
        shutil.copyfileobj(file_obj, out)
    return dest
