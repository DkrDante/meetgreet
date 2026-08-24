from unittest.mock import MagicMock

import pytest

from app.services.asr.base import TranscriptionError
from app.services.asr.local_whisper_provider import LocalWhisperProvider


def _make_provider():
    return LocalWhisperProvider(model_size="base")


def _fake_segment(text: str):
    segment = MagicMock()
    segment.text = text
    return segment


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


def test_transcribe_joins_segments_from_model(tmp_path, monkeypatch):
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-audio-bytes")

    provider = _make_provider()
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        [_fake_segment(" Hello "), _fake_segment("world. ")],
        MagicMock(),
    )
    monkeypatch.setattr(provider, "_get_model", lambda: fake_model)

    result = provider.transcribe(audio_file)

    assert result == "Hello world."
    fake_model.transcribe.assert_called_once_with(str(audio_file))


def test_transcribe_raises_when_no_speech_detected(tmp_path, monkeypatch):
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-audio-bytes")

    provider = _make_provider()
    fake_model = MagicMock()
    fake_model.transcribe.return_value = ([], MagicMock())
    monkeypatch.setattr(provider, "_get_model", lambda: fake_model)

    with pytest.raises(TranscriptionError):
        provider.transcribe(audio_file)


def test_transcribe_wraps_model_exception_as_transcription_error(tmp_path, monkeypatch):
    audio_file = tmp_path / "clip.mp3"
    audio_file.write_bytes(b"fake-audio-bytes")

    provider = _make_provider()

    def _raise(*_args, **_kwargs):
        raise RuntimeError("model blew up")

    monkeypatch.setattr(
        provider, "_get_model", lambda: MagicMock(transcribe=_raise)
    )

    with pytest.raises(TranscriptionError):
        provider.transcribe(audio_file)


def test_model_is_lazily_constructed_once(monkeypatch):
    provider = _make_provider()
    constructed = []

    class FakeWhisperModel:
        def __init__(self, model_size, device, compute_type):
            constructed.append((model_size, device, compute_type))

    monkeypatch.setattr(
        "faster_whisper.WhisperModel", FakeWhisperModel, raising=False
    )

    model_a = provider._get_model()
    model_b = provider._get_model()

    assert model_a is model_b
    assert constructed == [("base", "cpu", "int8")]
