"""Turn notes into a Markdown file or calendar entries."""
import re
from datetime import date, timedelta

from core.meeting import Line, Note

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december")


def due_date(phrase: str | None, meeting: date) -> date | None:
    """Turn "friday" or "3 august" into a date after the meeting. None when it is too vague."""
    if not phrase:
        return None
    words = phrase.lower().removeprefix("the ")
    if words in ("today", "tonight") or re.fullmatch(r"end of (?:the |this )?day", words):
        return meeting
    if words == "tomorrow":
        return meeting + timedelta(days=1)
    if re.fullmatch(r"end of (?:the |this )?week", words):
        words = "friday"
    if re.fullmatch(r"end of (?:the |this )?month", words):
        first_of_next = (meeting.replace(day=1) + timedelta(days=32)).replace(day=1)
        return first_of_next - timedelta(days=1)
    day = next((i for i, name in enumerate(DAYS) if words.split()[-1] == name), None)
    if day is not None:
        ahead = (day - meeting.weekday()) % 7 or 7
        if words.startswith("next ") and ahead + meeting.weekday() < 7:
            ahead += 7  # "next Friday" said on a Monday means the week after
        return meeting + timedelta(days=ahead)
    month = next((i + 1 for i, name in enumerate(MONTHS) if name in words), None)
    number = re.search(r"\d{1,2}", words)
    if month and number:
        for year in (meeting.year, meeting.year + 1):
            try:
                found = date(year, month, int(number[0]))
            except ValueError:
                return None
            if found >= meeting:
                return found
    return None


def markdown(title: str, notes: dict[str, list[Note]], lines: list[Line], done: set[int] = frozenset(),
             summary: str = "") -> str:
    def source(note):
        return lines[note.line - 1].source

    parts = [f"# {title}", ""]
    if summary:
        parts += [summary, ""]
    parts += ["## Action items", ""]
    for i, note in enumerate(notes["actions"]):
        detail = ", ".join(filter(None, (note.owner, f"due {note.due}" if note.due else None, source(note))))
        parts.append(f"- [{'x' if i in done else ' '}] {note.text} ({detail})")
    for heading, kind in (("Decisions", "decisions"), ("Open questions", "questions")):
        parts += ["", f"## {heading}", "", *(f"- {note.text} ({source(note)})" for note in notes[kind])]
    parts += ["", "## Transcript", ""]
    parts += [f"[{line.source}] {line.speaker + ': ' if line.speaker else ''}{line.text}  " for line in lines]
    return "\n".join(parts) + "\n"


def _escape(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line):
    """Calendar files allow 75 bytes a line. Longer ones continue after a space."""
    pieces, current = [], ""
    for letter in line:
        if len((current + letter).encode()) > (75 if not pieces else 74):
            pieces.append(current)
            current = ""
        current += letter
    return "\r\n ".join([*pieces, current])


def calendar(title: str, actions: list[Note], meeting: date) -> tuple[str, int]:
    """Return the calendar text and how many actions had a usable date."""
    rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Meeting notes//EN"]
    count = 0
    for i, note in enumerate(actions):
        due = due_date(note.due, meeting)
        if not due:
            continue
        count += 1
        name = f"{note.owner}: {note.text}" if note.owner else note.text
        rows += ["BEGIN:VEVENT", f"UID:{meeting:%Y%m%d}-{i}-{note.line}@meeting-notes", f"DTSTAMP:{meeting:%Y%m%d}T000000Z",
                 f"DTSTART;VALUE=DATE:{due:%Y%m%d}", f"DTEND;VALUE=DATE:{due + timedelta(days=1):%Y%m%d}",
                 f"SUMMARY:{_escape(name)}", f"DESCRIPTION:{_escape('From ' + title)}", "END:VEVENT"]
    rows.append("END:VCALENDAR")
    return "\r\n".join(map(_fold, rows)) + "\r\n", count
