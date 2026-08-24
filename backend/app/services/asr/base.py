from abc import ABC, abstractmethod
from pathlib import Path


class TranscriptionError(Exception):
    pass


class ASRProvider(ABC):
    @abstractmethod
    def transcribe(self, audio_path: Path) -> str:
        ...
