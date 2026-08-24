from pathlib import Path

from app.services.asr.base import ASRProvider, TranscriptionError


class LocalWhisperProvider(ASRProvider):
    def __init__(self, model_size: str = "base"):
        self._model_size = model_size
        self._model = None

    def _get_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(self._model_size, device="cpu", compute_type="int8")
        return self._model

    def transcribe(self, audio_path: Path) -> str:
        try:
            file_size = audio_path.stat().st_size
        except OSError as exc:
            raise TranscriptionError(f"Cannot read audio file: {exc}") from exc

        if file_size == 0:
            raise TranscriptionError("Audio file is empty")

        try:
            model = self._get_model()
            segments, _info = model.transcribe(str(audio_path))
            text = " ".join(segment.text.strip() for segment in segments)
        except TranscriptionError:
            raise
        except Exception as exc:
            raise TranscriptionError(f"Local Whisper transcription failed: {exc}") from exc

        if not text.strip():
            raise TranscriptionError("Local Whisper produced no transcribable speech")

        return text.strip()
