from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from faster_whisper import WhisperModel

_model: WhisperModel | None = None
_model_path: str | None = None

VOICETYPER_MODELS = Path.home() / ".voicetyper" / "models"

LOCAL_MODEL_PATHS = {
    "medium": VOICETYPER_MODELS / "faster-whisper-medium",
    "small": VOICETYPER_MODELS / "faster-whisper-small",
}


@dataclass
class Segment:
    start: float
    end: float
    text: str


def _resolve_model(model_size: str) -> str:
    local = LOCAL_MODEL_PATHS.get(model_size)
    if local and local.exists() and (local / "model.bin").exists():
        return str(local)
    return model_size


def _get_model(model_size: str = "medium") -> WhisperModel:
    global _model, _model_path
    resolved = _resolve_model(model_size)
    if _model is None or _model_path != resolved:
        _model = WhisperModel(resolved, device="cpu", compute_type="int8")
        _model_path = resolved
    return _model


MAX_WORDS_PER_SEGMENT = 6


def _split_segment_by_words(seg, max_words: int = MAX_WORDS_PER_SEGMENT) -> list[Segment]:
    """Split a long segment into shorter chunks using word-level timestamps."""
    words = seg.words
    if not words or len(words) <= max_words:
        return [Segment(start=seg.start, end=seg.end, text=seg.text.strip())]

    chunks: list[Segment] = []
    for i in range(0, len(words), max_words):
        group = words[i : i + max_words]
        text = "".join(w.word for w in group).strip()
        if text:
            chunks.append(Segment(start=group[0].start, end=group[-1].end, text=text))
    return chunks


def transcribe(
    video_path: str | Path,
    language: str = "pt",
    model_size: str = "medium",
    max_words: int = MAX_WORDS_PER_SEGMENT,
) -> list[Segment]:
    model = _get_model(model_size)
    segments_iter, _info = model.transcribe(
        str(video_path),
        language=language,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        word_timestamps=True,
    )

    results: list[Segment] = []
    for seg in segments_iter:
        text = seg.text.strip()
        if not text:
            continue
        chunks = _split_segment_by_words(seg, max_words)
        results.extend(chunks)

    return results
