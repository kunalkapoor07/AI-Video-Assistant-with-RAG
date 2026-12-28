"""Read a transcript, find passages, and list actions, decisions and questions.

Everything here runs without a model. docs/meeting.js follows the same steps for
the browser, and both read core/rules.json. tests/test_browser.py compares them.
"""
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

MAX_TRANSCRIPT_CHARS = 200_000
MAX_LINE_WORDS = 80
RULES = json.loads((Path(__file__).with_name("rules.json")).read_text(encoding="utf-8"))
_STOP = frozenset(RULES["stop"].split())
_NOT_NAMES = frozenset(RULES["not_names"].split())


def _rule(name, flags=0):
    return re.compile(RULES[name], flags)


_TIMING, _INLINE, _VOICE = _rule("timing"), _rule("inline"), _rule("voice")
_SPEAKER, _SENTENCE, _NAMED = _rule("speaker"), _rule("sentence"), _rule("named_action")
_LEAD, _OWN, _MARKED, _NOT_ACTION, _DECISION, _UNDECIDED, _QUESTION, _ANSWERED, _DUE = (
    _rule(name, re.I) for name in ("lead", "own_action", "marked_action", "not_action", "decision",
                                   "undecided", "question", "answered_question", "due"))
_ASK = {kind: _rule(f"ask_{kind}", re.I) for kind in ("questions", "decisions", "actions")}
_WANTS = [(_rule(f"ask_{kind}", re.I), _rule(f"has_{found}", re.I)) for kind, found in (("when", "time"), ("amount", "amount"))]


@dataclass(frozen=True)
class Line:
    number: int               # position in the transcript, from 1
    text: str
    start: int | None = None  # seconds
    speaker: str | None = None

    @property
    def source(self):
        """What a reader is shown as the place this came from."""
        return stamp(self.start) if self.start is not None else f"line {self.number}"


@dataclass(frozen=True)
class Note:
    text: str
    line: int
    owner: str | None = None
    due: str | None = None


def seconds(value):
    total = 0
    for part in value.split(":"):
        total = total * 60 + int(part)
    return total


def stamp(value):
    hours, rest = divmod(int(value), 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60:02d}:{rest % 60:02d}"


def read_transcript(transcript):
    """Accept plain text, SRT, VTT, or lines that start with a time or a speaker."""
    if not transcript.strip():
        raise ValueError("Enter a transcript first.")
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        raise ValueError(f"Use at most {MAX_TRANSCRIPT_CHARS:,} characters per transcript.")
    lines, parts = [], []
    start = speaker = None

    def flush():
        words = " ".join(parts).split()
        for at in range(0, len(words), MAX_LINE_WORDS):
            lines.append(Line(len(lines) + 1, " ".join(words[at:at + MAX_LINE_WORDS]), start, speaker))
        parts.clear()

    for raw in transcript.lstrip("\ufeff").splitlines():
        text = raw.strip()
        if not text or text.startswith(("WEBVTT", "NOTE ")):
            flush()
            start = speaker = None
            continue
        if text.isdecimal() and not parts:
            continue
        if match := _TIMING.match(text):
            flush()
            start, speaker = seconds(match[1]), None
            continue
        if match := _INLINE.match(text):
            flush()
            start, speaker = seconds(match[1]), None
            text = text[match.end():]
        if match := _VOICE.match(text) or _SPEAKER.match(text):
            flush()
            speaker = match[1].strip()
            text = text[match.end():]
        text = re.sub(r"</?[a-z][^>]*>", "", text)
        if text:
            parts.append(text)
    flush()
    if not lines:
        raise ValueError("No spoken text was found in this transcript.")
    return lines


# ---------- Notes ----------
def _tidy(text):
    text = text.strip().rstrip(".!")
    return text[:1].upper() + text[1:]


def _due(text):
    match = _DUE.search(text)
    return match[1] or match[2] if match else None


def _action(sentence, line):
    if sentence.endswith("?") and not re.search(r"\b(?:can|could|would) you\b", sentence, re.I):
        return None
    if _NOT_ACTION.search(sentence):
        return None
    if match := _MARKED.match(sentence):
        inner = _NAMED.match(match[1])
        named = inner and not set(inner[1].split()) & _NOT_NAMES
        return Note(_tidy(inner[2] if named else match[1]), line.number, inner[1] if named else None, _due(sentence))
    if match := _OWN.match(sentence):
        return Note(_tidy(match[1]), line.number, line.speaker, _due(sentence))
    if (match := _NAMED.match(sentence)) and not set(match[1].split()) & _NOT_NAMES:
        return Note(_tidy(match[2].rstrip("?")), line.number, match[1], _due(sentence))
    return None


def find_notes(lines):
    """Sort each sentence into at most one list. Rules miss things, so every note keeps its source."""
    notes = {"actions": [], "decisions": [], "questions": []}
    for line in lines:
        for raw in _SENTENCE.split(line.text):
            sentence = _LEAD.sub("", raw.strip())
            sentence = sentence[:1].upper() + sentence[1:]
            if len(sentence.split()) < 3:
                continue
            action = _action(sentence, line)
            if _QUESTION.search(sentence):
                notes["questions"].append(Note(_tidy(sentence), line.number))
            elif action:
                notes["actions"].append(action)
            elif sentence.endswith("?"):
                if not _ANSWERED.match(sentence):
                    notes["questions"].append(Note(sentence, line.number))
            elif _DECISION.search(sentence) and not _UNDECIDED.search(sentence):
                notes["decisions"].append(Note(_tidy(sentence), line.number))
    return notes


# ---------- Search ----------
def stem(word):
    for ending in ("ingly", "edly", "ing", "ies", "ed", "es", "ly", "s", "e"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word[:-len(ending)] + ("y" if ending == "ies" else "")
            break
    return word[:-1] if len(word) > 4 and word[-1] == word[-2] else word


def terms(text):
    return [stem(word) for word in re.findall(r"[^\W_]+", text.casefold().replace("'s", "").replace("\u2019s", ""))
            if word not in _STOP]


def word_scores(question, lines):
    """BM25: how strongly each line shares the question's words, with rare words counting more."""
    wanted = set(terms(question))
    bags = [Counter(terms(f"{line.speaker or ''} {line.text}")) for line in lines]
    average = sum(sum(bag.values()) for bag in bags) / len(bags) or 1
    spread = {word: sum(word in bag for bag in bags) for word in wanted}
    own = []
    for bag in bags:
        length = sum(bag.values()) / average
        own.append(sum(
            math.log(1 + (len(bags) - spread[word] + 0.5) / (spread[word] + 0.5))
            * bag[word] * 2.2 / (bag[word] + 1.2 * (0.25 + 0.75 * length))
            for word in wanted if bag[word]))
    return own


def find_passages(question, lines, limit=4, meaning=None):
    """The best lines for a question, best first.

    By words alone, a line also gets a little credit from its neighbours, which
    often hold the topic. With meaning = (line vectors, question vector) from
    core/embedder.py, lines that say the same thing in other words count too.
    """
    own = word_scores(question, lines)
    if meaning is not None:
        return _by_meaning(own, lines, limit, *meaning)
    scores = [score and score + 0.2 * (sum(own[max(0, i - 1):i]) + sum(own[i + 1:i + 2])) for i, score in enumerate(own)]
    # "When" should prefer a line that names a time, and "how much" one that names an amount.
    for asks, has in _WANTS:
        if asks.search(question.strip()):
            scores = [score * 1.5 if has.search(line.text) else score for score, line in zip(scores, lines)]
    best = max(scores)
    ranked = sorted((i for i, score in enumerate(scores) if score > 0 and score >= best * 0.35),
                    key=lambda i: (-scores[i], i))
    return [lines[i] for i in ranked[:limit]]


NEARBY = (0.1, 0.3, 0.6, 1.0, 0.6, 0.3, 0.1)   # credit for words up to three lines away
CLOSE = 0.25                                   # a line less like the question than this is not about it


def worth_reading(line):
    """Lines such as "Yeah, okay" carry no topic, so they get no vector."""
    return len(line.text.split()) > 3


def _standard(values):
    mean = sum(values) / len(values)
    spread = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))
    return [(v - mean) / (spread + 1e-9) for v in values]


def _by_meaning(own, lines, limit, vectors, wanted):
    """Add up how close the line is, how close the talk around it is, and the shared words."""
    count, reach = len(lines), min(8, len(lines) // 20)
    size = len(wanted)
    weights = [min(40, len(line.text.split())) if any(vector) else 0 for line, vector in zip(lines, vectors)]
    alike = [sum(a * b for a, b in zip(vector, wanted)) for vector in vectors]
    # The average direction of the lines around each line, from running totals.
    totals = [[0.0] * size]
    for vector, weight in zip(vectors, weights):
        totals.append([t + v * weight for t, v in zip(totals[-1], vector)])
    around = []
    for i in range(count):
        low, high = totals[max(0, i - reach)], totals[min(count, i + reach + 1)]
        total = [b - a for a, b in zip(low, high)]
        length = math.sqrt(sum(t * t for t in total))
        around.append(sum(t * w for t, w in zip(total, wanted)) / length if length > 1e-9 else 0.0)
    words = [sum(weight * own[i + step - 3] for step, weight in enumerate(NEARBY) if 0 <= i + step - 3 < count) for i in range(count)]
    most = max(words)
    scores = [a + b + (1.5 * w / most if most else 0) for a, b, w in zip(_standard(alike), _standard(around), words)]
    kept = [i for i in range(count) if own[i] > 0 or alike[i] >= CLOSE]
    return [lines[i] for i in sorted(kept, key=lambda i: (-scores[i], i))[:limit]]


def answer_from_notes(question, notes, lines):
    """Questions about the lists themselves, such as "What did we decide?". None when it is not one."""
    kind = next((name for name, rule in _ASK.items() if rule.search(question)), None)
    if kind is None:
        return None
    extra = set(terms(_ASK[kind].sub(" ", question))) - {"meet", "team", "list", "tell", "get", "made", "mak", "still"}
    chosen = notes[kind]
    if extra:
        chosen = [note for note in chosen
                  if extra <= set(terms(f"{note.owner or ''} {note.text} {lines[note.line - 1].text}"))]
        if not chosen:
            return None
    return kind, chosen


def reply(question, lines, notes, meaning=None):
    """An answer made only of the transcript's own words, with the lines it came from."""
    listed = answer_from_notes(question, notes, lines)
    if listed:
        kind, chosen = listed
        return {"kind": kind, "notes": chosen, "lines": [lines[n] for n in sorted({x.line - 1 for x in chosen})]}
    found = find_passages(question, lines, meaning=meaning)
    return {"kind": "passages" if found else "none", "notes": [], "lines": found}


def as_dicts(notes):
    return {kind: [asdict(note) for note in items] for kind, items in notes.items()}
