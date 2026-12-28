import unittest
from datetime import date

from core.exports import calendar, due_date, markdown
from core.meeting import find_notes, find_passages, read_transcript, reply
from core.sample import SAMPLE_TRANSCRIPT
from evaluation.score import CASES, score


class Reading(unittest.TestCase):
    def test_formats_keep_time_and_speaker(self):
        for text, expected in {
            "WEBVTT\n\n00:03.000 --> 00:05.000\n<v Priya>Notes are ready.</v>": (3, "Priya", "Notes are ready."),
            "1\n00:01:03,500 --> 00:01:05,000\nPriya: Notes are ready.": (63, "Priya", "Notes are ready."),
            "[1:02:03] Priya: Notes are ready.": (3723, "Priya", "Notes are ready."),
            "00:03 Notes are ready.": (3, None, "Notes are ready."),
            "Notes are ready.": (None, None, "Notes are ready."),
        }.items():
            with self.subTest(text=text):
                line, = read_transcript(text)
                self.assertEqual((line.start, line.speaker, line.text), expected)

    def test_line_numbers_stand_in_for_missing_times(self):
        self.assertEqual([line.source for line in read_transcript("Ann: One.\nBen: Two.")], ["line 1", "line 2"])

    def test_empty_transcripts_are_refused(self):
        for text in ("  ", "WEBVTT\n\n00:01.000 --> 00:02.000\n"):
            with self.assertRaises(ValueError):
                read_transcript(text)


class Notes(unittest.TestCase):
    def test_owner_comes_from_the_name_or_the_speaker(self):
        notes = find_notes(read_transcript("[00:01] Ann: Ben, can you call the bank by Friday?\n[00:02] Ben: Sure. I'll book the room."))
        self.assertEqual([(n.owner, n.due) for n in notes["actions"]], [("Ben", "Friday"), ("Ben", None)])

    def test_plain_statements_are_not_notes(self):
        notes = find_notes(read_transcript("The report will cover last year.\nShe will see.\nWe might approve it next week."))
        self.assertEqual(notes["actions"] + notes["questions"], [])


class Answers(unittest.TestCase):
    def setUp(self):
        self.lines = read_transcript(SAMPLE_TRANSCRIPT)
        self.notes = find_notes(self.lines)

    def test_first_passage_answers_when(self):
        self.assertEqual(find_passages("When is the launch?", self.lines)[0].source, "00:44")

    def test_list_questions_use_the_lists(self):
        answer = reply("What does Ines need to do?", self.lines, self.notes)
        self.assertEqual((answer["kind"], {n.owner for n in answer["notes"]}), ("actions", {"Ines"}))

    def test_no_match_says_so(self):
        self.assertEqual(reply("bookkeeping", self.lines, self.notes)["kind"], "none")


class Exports(unittest.TestCase):
    def test_due_dates(self):
        monday = date(2026, 5, 4)
        for phrase, expected in {"Friday": (5, 8), "Monday": (5, 11), "next Friday": (5, 15), "tomorrow": (5, 5),
                                 "the end of the week": (5, 8), "end of the month": (5, 31), "3 August": (8, 3)}.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(due_date(phrase, monday), date(2026, *expected))
        self.assertEqual(due_date("2 January", monday), date(2027, 1, 2))
        for vague in (None, "next week", "31 February"):
            self.assertIsNone(due_date(vague, monday))

    def test_calendar_lines_are_short_and_escaped(self):
        notes = find_notes(read_transcript("Ann will send é, ü; and " + "very " * 20 + "long notes by Friday."))
        text, count = calendar("Plan", notes["actions"], date(2026, 5, 4))
        self.assertEqual(count, 1)
        self.assertTrue(all(len(line.encode()) <= 75 for line in text.split("\r\n")))
        self.assertIn("\\,", text)
        self.assertIn("\\;", text)

    def test_markdown_keeps_ticks_and_sources(self):
        lines = read_transcript(SAMPLE_TRANSCRIPT)
        text = markdown("Launch", find_notes(lines), lines, {0})
        self.assertIn("- [x] Fix the checkout page by Wednesday (Tom, due Wednesday, 00:25)", text)
        self.assertIn("- [ ] Send a test build", text)


class Evaluation(unittest.TestCase):
    def test_published_scores(self):
        import json
        unseen = [c for c in json.loads(CASES.read_text(encoding="utf-8")) if not c["used_for_rules"]]
        self.assertEqual({name: (r["correct"], r["found"], r["expected"]) for name, r in score(unseen).items()}, {
            "actions": (10, 10, 11), "decisions": (2, 2, 4), "questions": (3, 6, 4), "owner and due date": (10, 11, 11),
            "by words, right line first": (11, 17, 17), "by words, in the top 3": (14, 17, 17),
        "by meaning, right line first": (14, 17, 17), "by meaning, in the top 3": (14, 17, 17)})


if __name__ == "__main__":
    unittest.main()
