"""Bounded transcript parsing and local evidence search for the hosted app."""

import re
from collections import Counter
from dataclasses import dataclass

MAX_TRANSCRIPT_CHARS = 36_000
_TIMING = re.compile(
    r"^(?P<start>(?:\d{1,3}:)?[0-5]\d:[0-5]\d)(?:[,.]\d{3})?\s+-->\s+"
)
_INLINE = re.compile(r"^\[(?P<start>(?:\d{1,3}:)?[0-5]\d:[0-5]\d)\]\s*")
_TERMS = re.compile(r"[^\W_]+")
_STOP = frozenset(
    "a an and are did do does for from had have how in is it me of on or that the "
    "there they to was were what when where which who will with would you".split()
)


@dataclass(frozen=True)
class Excerpt:
    text: str
    timestamp: str | None = None


def split_transcript(transcript: str) -> list[Excerpt]:
    if not transcript.strip():
        raise ValueError("Enter a transcript first.")
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        raise ValueError(f"Use at most {MAX_TRANSCRIPT_CHARS:,} characters per transcript.")
    chunks = []
    timestamp = None
    lines = []

    def flush():
        if lines:
            words = " ".join(lines).split()
            for offset in range(0, len(words), 100):
                chunks.append(Excerpt(" ".join(words[offset:offset + 100]), timestamp))
            lines.clear()

    for raw in transcript.lstrip("\ufeff").splitlines():
        line = raw.strip()
        if not line or line == "WEBVTT":
            flush()
            timestamp = None
            continue
        if line.isdecimal() and timestamp is None and not lines:
            continue
        if match := _TIMING.match(line):
            flush()
            timestamp = match["start"]
            continue
        if match := _INLINE.match(line):
            flush()
            timestamp = match["start"]
            line = line[match.end():]
        if line:
            lines.append(line)
    flush()
    if not chunks:
        raise ValueError("No spoken text was found in this transcript.")
    return chunks


def _terms(text: str) -> set[str]:
    words = set(_TERMS.findall(text.casefold()))
    return words - _STOP


def find_evidence(question: str, excerpts: list[Excerpt], limit: int = 4) -> list[Excerpt]:
    query = _terms(question)
    candidates = [(excerpt, _terms(excerpt.text) & query) for excerpt in excerpts]
    frequency = Counter(word for _, words in candidates for word in words)
    return [
        excerpt for excerpt, _ in sorted(
            ((excerpt, words) for excerpt, words in candidates if words),
            key=lambda item: sum(1 / frequency[word] for word in sorted(item[1])),
            reverse=True,
        )[:limit]
    ]


SAMPLE_TRANSCRIPT = """[00:00] We are reviewing a pilot for a searchable archive of team meetings.
[00:22] Priya will prepare three consented sample recordings by Friday.
[00:47] We decided to store only approved transcripts. The original audio will be deleted after transcription.
[01:09] Lucas will write an evaluation checklist by Tuesday. The checklist should cover action-item accuracy and timestamp quality.
[01:31] The team still needs to choose a retention period for approved transcripts.
[01:55] The next review will decide whether we can share the pilot with another team."""

SAMPLE_BRIEF = {
    "summary": "The team agreed to pilot a searchable meeting archive using approved transcripts.",
    "actions": ["Priya will prepare three consented recordings by Friday.", "Lucas will write an evaluation checklist by Tuesday."],
    "decisions": ["Keep approved transcripts and delete the original audio after transcription."],
    "questions": ["How long should approved transcripts be retained?"],
}
