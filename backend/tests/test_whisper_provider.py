from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from openai import APIConnectionError, APIError, InternalServerError, RateLimitError

from app.services.asr.base import TranscriptionError
from app.services.asr.whisper_provider import WhisperASRProvider


def _make_provider():
    return WhisperASRProvider(api_key="test-key", model="whisper-1")


def test_transcribe_raises_on_empty_file(tmp_path):
    empty_file = tmp_path / "empty.mp3"
    empty_file.write_bytes(b"")
    provider = _make_provider()
    with pytest.raises(TranscriptionError):
        provider.transcribe(empty_file)


def test_transcribe_raises_on_missing_file(tmp_path):
    provider = _make_provider()
    with pytest.raises(TranscriptionError):
        provider.transcribe(tmp_path / "does_not_exist.mp3")


def test_transcribe_small_file_calls_api_once(tmp_path):
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-mp3-bytes")

    provider = _make_provider()
    fake_response = MagicMock(text="hello world")
    with patch.object(
        provider._client.audio.transcriptions, "create", return_value=fake_response
    ) as mock_create:
        result = provider.transcribe(audio_file)

    assert result == "hello world"
    mock_create.assert_called_once()


def test_transcribe_wraps_api_error_as_transcription_error(tmp_path):
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-mp3-bytes")

    provider = _make_provider()
    with patch.object(
        provider._client.audio.transcriptions,
        "create",
        side_effect=APIError("boom", request=MagicMock(), body=None),
    ):
        with pytest.raises(TranscriptionError):
            provider.transcribe(audio_file)


def test_transcribe_wraps_rate_limit_error_after_retries_exhausted(tmp_path):
    """After tenacity's 3 retry attempts on RateLimitError are exhausted, the
    raw OpenAI exception must not escape transcribe() -- it must be wrapped
    as TranscriptionError so downstream callers only ever need to catch the
    ASRProvider abstraction's error type."""
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-mp3-bytes")

    provider = _make_provider()
    rate_limit_error = RateLimitError(
        "rate limited", response=MagicMock(status_code=429), body=None
    )

    # Speed up the test by removing tenacity's exponential backoff sleep
    # between retry attempts instead of waiting out the real ~4s of backoff.
    with patch.object(WhisperASRProvider._transcribe_chunk.retry, "sleep", lambda _: None):
        with patch.object(
            provider._client.audio.transcriptions,
            "create",
            side_effect=rate_limit_error,
        ) as mock_create:
            with pytest.raises(TranscriptionError) as exc_info:
                provider.transcribe(audio_file)

    assert mock_create.call_count == 3
    assert not isinstance(exc_info.value, RateLimitError)


def test_transcribe_retries_then_wraps_internal_server_error(tmp_path):
    """5xx errors (InternalServerError) must be retried, per the design spec, and once
    retries are exhausted the raw OpenAI exception must be wrapped as TranscriptionError."""
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-mp3-bytes")

    provider = _make_provider()
    server_error = InternalServerError(
        "internal server error", response=MagicMock(status_code=500), body=None
    )

    with patch.object(WhisperASRProvider._transcribe_chunk.retry, "sleep", lambda _: None):
        with patch.object(
            provider._client.audio.transcriptions,
            "create",
            side_effect=server_error,
        ) as mock_create:
            with pytest.raises(TranscriptionError) as exc_info:
                provider.transcribe(audio_file)

    assert mock_create.call_count == 3
    assert not isinstance(exc_info.value, InternalServerError)


def test_transcribe_retries_then_wraps_connection_error(tmp_path):
    """Connection drops (APIConnectionError) must be retried too, and wrapped as
    TranscriptionError once retries are exhausted."""
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-mp3-bytes")

    provider = _make_provider()
    connection_error = APIConnectionError(request=MagicMock())

    with patch.object(WhisperASRProvider._transcribe_chunk.retry, "sleep", lambda _: None):
        with patch.object(
            provider._client.audio.transcriptions,
            "create",
            side_effect=connection_error,
        ) as mock_create:
            with pytest.raises(TranscriptionError) as exc_info:
                provider.transcribe(audio_file)

    assert mock_create.call_count == 3
    assert not isinstance(exc_info.value, APIConnectionError)
