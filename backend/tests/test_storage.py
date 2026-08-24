import io
import pytest
from app.storage import validate_upload, save_upload, UploadValidationError
from app import config as config_module


def test_validate_upload_rejects_unsupported_extension():
    with pytest.raises(UploadValidationError) as exc_info:
        validate_upload("notes.txt", 100)
    assert exc_info.value.status_code == 415


def test_validate_upload_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr(config_module.settings, "max_upload_size_mb", 1)
    with pytest.raises(UploadValidationError) as exc_info:
        validate_upload("audio.mp3", 2 * 1024 * 1024)
    assert exc_info.value.status_code == 413


def test_validate_upload_rejects_empty_file():
    with pytest.raises(UploadValidationError):
        validate_upload("audio.mp3", 0)


def test_validate_upload_accepts_supported_type():
    validate_upload("audio.wav", 1024)  # should not raise


def test_save_upload_writes_file_with_meeting_id_name(tmp_path, monkeypatch):
    monkeypatch.setattr(config_module.settings, "audio_storage_dir", str(tmp_path))
    source = io.BytesIO(b"fake-audio-bytes")
    dest = save_upload(source, "recording.mp3", "meeting-123")
    assert dest.name == "meeting-123.mp3"
    assert dest.read_bytes() == b"fake-audio-bytes"
