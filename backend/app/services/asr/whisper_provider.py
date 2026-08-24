import tempfile
from pathlib import Path
from openai import (
    OpenAI,
    APIConnectionError,
    APIError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.services.asr.base import ASRProvider, TranscriptionError
from app.services.asr.chunking import split_audio, MAX_CHUNK_BYTES

# Transient errors worth retrying (rate limit, timeout, 5xx, connection drop). These are
# APIError subclasses, so they must be checked/re-raised before the generic `except APIError`
# fallback below -- otherwise that fallback would swallow them without ever retrying.
RETRYABLE_ERRORS = (RateLimitError, APITimeoutError, InternalServerError, APIConnectionError)


class WhisperASRProvider(ASRProvider):
    def __init__(self, api_key: str, model: str = "whisper-1"):
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def transcribe(self, audio_path: Path) -> str:
        try:
            file_size = audio_path.stat().st_size
        except OSError as exc:
            raise TranscriptionError(f"Cannot read audio file: {exc}") from exc

        if file_size == 0:
            raise TranscriptionError("Audio file is empty")

        if file_size <= MAX_CHUNK_BYTES:
            return self._transcribe_chunk_or_raise(audio_path)

        with tempfile.TemporaryDirectory() as tmp_dir:
            try:
                chunk_paths = split_audio(audio_path, Path(tmp_dir))
            except Exception as exc:
                raise TranscriptionError(f"Failed to split audio into chunks: {exc}") from exc
            transcripts = [self._transcribe_chunk_or_raise(p) for p in chunk_paths]
        return " ".join(t.strip() for t in transcripts if t.strip())

    def _transcribe_chunk_or_raise(self, chunk_path: Path) -> str:
        try:
            return self._transcribe_chunk(chunk_path)
        except RETRYABLE_ERRORS as exc:
            raise TranscriptionError(f"Whisper API error after retries: {exc}") from exc

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type(RETRYABLE_ERRORS),
        reraise=True,
    )
    def _transcribe_chunk(self, chunk_path: Path) -> str:
        try:
            with open(chunk_path, "rb") as f:
                response = self._client.audio.transcriptions.create(model=self._model, file=f)
            return response.text
        except RETRYABLE_ERRORS:
            raise
        except APIError as exc:
            raise TranscriptionError(f"Whisper API error: {exc}") from exc
