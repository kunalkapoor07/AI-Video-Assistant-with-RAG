"""Provider-independent timed transcript records and deterministic evidence search."""
from dataclasses import dataclass
import math
import re


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


def offset_segments(records, *, offset: float, duration: float) -> list[Segment]:
    """Map provider-local timestamps into source-media time, safely clamped."""
    if not math.isfinite(offset) or not math.isfinite(duration) or offset < 0 or duration < 0:
        raise ValueError("Invalid source timeline.")
    segments = []
    for record in records:
        try:
            start = float(record["start"])
            end = float(record["end"])
            text = record["text"].strip()
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if not (text and math.isfinite(start) and math.isfinite(end) and end > start):
            continue
        start, end = max(0.0, start), min(duration, end)
        if end > start:
            segments.append(Segment(offset + start, offset + end, text))
    return sorted(segments, key=lambda s: (s.start, s.end))


def stamp(seconds: float) -> str:
    value = max(0, int(seconds))
    return f"{value // 3600:02d}:{value // 60 % 60:02d}:{value % 60:02d}"


def stamp_range(start: float, end: float) -> str:
    return f"{stamp(start)}–{stamp(math.ceil(end))}"


def render_transcript(segments: list[Segment]) -> str:
    return "\n".join(f"[{stamp_range(s.start, s.end)}] {s.text}" for s in segments)


STOP = {"what", "when", "where", "who", "which", "was", "were", "the", "a", "an", "is", "in", "did", "to", "for", "of", "and"}


def _words(value: str) -> set[str]:
    return set(re.findall(r"\w+", value.lower(), flags=re.UNICODE)) - STOP


def search_excerpts(query: str, segments: list[Segment], k: int = 4) -> list[Segment]:
    """Deterministic offline keyword baseline, not generated answers."""
    query_words = _words(query)
    scored = [(len(query_words & _words(s.text)), i, s) for i, s in enumerate(segments)]
    return [s for score, _, s in sorted(scored, key=lambda row: (-row[0], row[1])) if score > 0][:k]
