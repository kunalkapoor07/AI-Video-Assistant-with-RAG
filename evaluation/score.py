"""Score the note rules and passage search on five labelled, invented meetings.

Two meetings were used while the rules were written. The other three were
labelled first and are reported separately. Run: python -m evaluation.score
"""
import json
from pathlib import Path

from core.embedder import embed
from core.meeting import find_notes, find_passages, read_transcript, seconds
from evaluation.real_meetings import vectors_for

CASES = Path(__file__).with_name("meetings.json")


def _tally(found, expected):
    return {"correct": len(found & expected), "found": len(found), "expected": len(expected)}


def score_meeting(case):
    lines = read_transcript(case["transcript"])
    notes = find_notes(lines)
    start = {line.number: line.start for line in lines}
    result = {kind: _tally({start[note.line] for note in notes[kind]},
                           {seconds(item[0] if kind == "actions" else item) for item in case[kind]})
              for kind in ("actions", "decisions", "questions")}
    details = {seconds(at): (owner, due) for at, owner, due in case["actions"]}
    matched = [note for note in notes["actions"] if start[note.line] in details]
    result["owner and due date"] = {
        "correct": sum((note.owner, note.due and note.due.lower()) == details[start[note.line]] for note in matched),
        "found": len(matched), "expected": len(matched)}
    vectors, asked = vectors_for(lines), embed([question for question, _ in case["asks"]]).tolist()
    for name in ("words", "meaning"):
        first = top = 0
        for (question, at), vector in zip(case["asks"], asked):
            hits = [line.start for line in find_passages(question, lines, 3, (vectors, vector) if name == "meaning" else None)]
            first += hits[:1] == [seconds(at)]
            top += seconds(at) in hits
        result[f"by {name}, right line first"] = {"correct": first, "found": len(case["asks"]), "expected": len(case["asks"])}
        result[f"by {name}, in the top 3"] = {"correct": top, "found": len(case["asks"]), "expected": len(case["asks"])}
    return result


def score(cases):
    total = {}
    for case in cases:
        for name, tally in score_meeting(case).items():
            row = total.setdefault(name, dict.fromkeys(tally, 0))
            for key, value in tally.items():
                row[key] += value
    return total


if __name__ == "__main__":
    everything = json.loads(CASES.read_text(encoding="utf-8"))
    for title, used in (("Used while writing the rules", True), ("Not used while writing the rules", False)):
        print(title)
        for name, row in score([c for c in everything if c["used_for_rules"] is used]).items():
            print(f"  {name:30}{row['correct']:3} right of {row['found']:3} given, {row['expected']:3} expected")
