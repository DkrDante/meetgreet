from pathlib import Path
from pydub import AudioSegment
from pydub.silence import detect_silence

MAX_CHUNK_BYTES = 24 * 1024 * 1024  # stay under Whisper's 25MB request limit
SILENCE_SEARCH_WINDOW_MS = 5000
SILENCE_THRESH_DB = -40
MIN_SILENCE_LEN_MS = 300


def compute_chunk_boundaries(audio: AudioSegment, file_size_bytes: int) -> list[int]:
    duration_ms = len(audio)
    if file_size_bytes <= MAX_CHUNK_BYTES or duration_ms == 0:
        return [duration_ms]

    bytes_per_ms = file_size_bytes / duration_ms
    max_chunk_ms = max(1, int(MAX_CHUNK_BYTES / bytes_per_ms))

    boundaries = []
    cursor = 0
    while cursor < duration_ms:
        target = min(cursor + max_chunk_ms, duration_ms)
        if target < duration_ms:
            target = _nearest_silence_cut(audio, target)
            if target <= cursor:
                target = min(cursor + max_chunk_ms, duration_ms)
        boundaries.append(target)
        cursor = target
    return boundaries


def _nearest_silence_cut(audio: AudioSegment, target_ms: int) -> int:
    window_start = max(0, target_ms - SILENCE_SEARCH_WINDOW_MS)
    window_end = min(len(audio), target_ms + SILENCE_SEARCH_WINDOW_MS)
    window = audio[window_start:window_end]
    silences = detect_silence(
        window, min_silence_len=MIN_SILENCE_LEN_MS, silence_thresh=SILENCE_THRESH_DB
    )
    if not silences:
        return target_ms
    closest = min(
        silences, key=lambda s: abs((window_start + (s[0] + s[1]) // 2) - target_ms)
    )
    return window_start + (closest[0] + closest[1]) // 2


def split_audio(audio_path: Path, output_dir: Path) -> list[Path]:
    audio = AudioSegment.from_file(audio_path)
    file_size_bytes = audio_path.stat().st_size
    boundaries = compute_chunk_boundaries(audio, file_size_bytes)

    output_dir.mkdir(parents=True, exist_ok=True)
    chunk_paths = []
    cursor = 0
    for i, boundary in enumerate(boundaries):
        chunk = audio[cursor:boundary]
        chunk_path = output_dir / f"chunk_{i:03d}.mp3"
        chunk.export(chunk_path, format="mp3")
        chunk_paths.append(chunk_path)
        cursor = boundary
    return chunk_paths
