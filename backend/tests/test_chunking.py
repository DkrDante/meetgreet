from pydub import AudioSegment
import app.services.asr.chunking as chunking_module
from app.services.asr.chunking import compute_chunk_boundaries, split_audio, MAX_CHUNK_BYTES


def test_small_file_produces_single_boundary():
    audio = AudioSegment.silent(duration=1000)
    boundaries = compute_chunk_boundaries(audio, file_size_bytes=1024)
    assert boundaries == [1000]


def test_large_file_produces_multiple_ordered_boundaries():
    audio = AudioSegment.silent(duration=10_000)
    boundaries = compute_chunk_boundaries(audio, file_size_bytes=MAX_CHUNK_BYTES * 3)
    assert len(boundaries) > 1
    assert boundaries == sorted(boundaries)
    assert boundaries[-1] == 10_000


def test_split_audio_returns_single_chunk_for_small_file(tmp_path):
    audio = AudioSegment.silent(duration=2000)
    src = tmp_path / "input.wav"
    audio.export(src, format="wav")

    chunk_paths = split_audio(src, tmp_path / "chunks")
    assert len(chunk_paths) == 1
    assert chunk_paths[0].exists()


def test_split_audio_preserves_total_duration_when_forced_to_split(tmp_path, monkeypatch):
    monkeypatch.setattr(chunking_module, "MAX_CHUNK_BYTES", 2000)

    audio = AudioSegment.silent(duration=5000)
    src = tmp_path / "input.wav"
    audio.export(src, format="wav")

    chunk_paths = chunking_module.split_audio(src, tmp_path / "chunks")
    assert len(chunk_paths) > 1
    reassembled_ms = sum(len(AudioSegment.from_file(p)) for p in chunk_paths)
    assert abs(reassembled_ms - 5000) < 50
