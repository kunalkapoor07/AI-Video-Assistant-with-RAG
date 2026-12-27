"""Open the browser demo in Chrome and compare it with the Python version."""
import json
import unittest
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

import build_browser_files
from core.exports import calendar, markdown
from core.meeting import as_dicts, find_notes, find_passages, read_transcript, reply
from core.sample import SAMPLE_TRANSCRIPT
from evaluation.score import CASES


class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(CASES.read_text(encoding="utf-8"))
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(channel="chrome")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.errors = []
        self.page = self.browser.new_page(viewport={"width": 390, "height": 800})
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.goto(build_browser_files.OUTPUT.with_name("index.html").as_uri())

    def tearDown(self):
        overflow = self.page.evaluate("document.documentElement.scrollWidth - innerWidth")
        self.page.close()
        self.assertEqual(self.errors, [])
        self.assertLessEqual(overflow, 0, "the page scrolls sideways on a phone")

    def test_shared_file_is_current(self):
        self.assertEqual(build_browser_files.OUTPUT.read_text(encoding="utf-8"), build_browser_files.build())

    def test_notes_and_search_match_python(self):
        questions = ["What did we decide?", "What are the open questions?", "Who has to do what?"]
        for case in [*self.cases, {"name": "Sample", "transcript": SAMPLE_TRANSCRIPT, "asks": []}]:
            lines = read_transcript(case["transcript"])
            notes = find_notes(lines)
            asked = questions + [question for question, _ in case["asks"]]
            with self.subTest(meeting=case["name"]):
                theirs = self.page.evaluate(
                    """([text, asked]) => { const lines = readTranscript(text), notes = findNotes(lines);
                       return { notes, found: asked.map(q => findPassages(q, lines).map(l => l.number)),
                         replies: asked.map(q => { const r = reply(q, lines, notes); return [r.kind, r.lines.map(l => l.number)]; }) }; }""",
                    [case["transcript"], asked])
                self.assertEqual(theirs["notes"], as_dicts(notes))
                self.assertEqual(theirs["found"], [[line.number for line in find_passages(q, lines)] for q in asked])
                ours = [reply(q, lines, notes) for q in asked]
                self.assertEqual(theirs["replies"], [[r["kind"], [line.number for line in r["lines"]]] for r in ours])

    def test_exports_match_python(self):
        for case in self.cases:
            lines = read_transcript(case["transcript"])
            notes = find_notes(lines)
            for day in ("2026-05-04", "2026-12-31"):
                with self.subTest(meeting=case["name"], day=day):
                    theirs = self.page.evaluate(
                        """([title, text, day]) => { const lines = readTranscript(text), notes = findNotes(lines);
                           return [toMarkdown(title, notes, lines, new Set([0])), toCalendar(title, notes.actions, day).text]; }""",
                        [case["name"], case["transcript"], day])
                    self.assertEqual(theirs, [markdown(case["name"], notes, lines, {0}),
                                              calendar(case["name"], notes["actions"], date.fromisoformat(day))[0]])

    def test_ask_jump_and_return(self):
        self.page.fill("#question", "When is the launch?")
        self.page.press("#question", "Enter")
        moment = self.page.locator("#chat .moment").first
        self.assertEqual(moment.inner_text(), "00:44")
        moment.click()
        self.assertEqual(self.page.evaluate("document.activeElement.id"), "line-5")
        self.page.click("#back")
        self.assertTrue(moment.evaluate("node => node === document.activeElement"))

    def test_own_transcript_is_shown_as_text(self):
        self.page.click("#open-load")
        self.page.fill("#text", " ")
        self.page.click("#load-form .primary")
        self.assertIn("transcript", self.page.locator("#load-error").inner_text())
        self.page.fill("#text", "[00:01] Eve: I'll send <img src=x onerror=alert(1)> by Friday.")
        self.page.fill("#video", "https://youtu.be/abcdefghijk")
        self.page.click("#load-form .primary")
        self.assertEqual(self.page.locator("main img").count(), 0)
        self.assertIn("t=1s", self.page.locator("#lines a").first.get_attribute("href"))

    def test_only_youtube_links_are_accepted(self):
        for link in ("javascript:alert(1)", "https://youtube.com.evil.test/watch?v=abcdefghijk", "http://youtu.be/abcdefghijk"):
            self.assertIsNone(self.page.evaluate("link => videoLink(link, 5)", link))

    def test_downloads(self):
        self.page.locator("#actions input").first.check()
        with self.page.expect_download() as download:
            self.page.click("#save-md")
        self.assertIn("- [x] Fix the checkout page", Path(download.value.path()).read_text(encoding="utf-8"))
        with self.page.expect_download():
            self.page.click("#save-ics")


if __name__ == "__main__":
    unittest.main()
