"""Open the browser demo in Chrome and compare it with the Python version."""
import functools
import http.server
import json
import threading
import unittest
from datetime import date
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

import build_browser_files
from core import embedder
from core.exports import calendar, markdown
from core.meeting import as_dicts, find_notes, find_passages, read_transcript, reply
from core.sample import SAMPLE_TRANSCRIPT
from evaluation.real_meetings import vectors_for
from evaluation.score import CASES


OUT_OF_ORDER = "Café naïve, 42% \u2014 \"ok\"? Don't: ünïcode हिन्दी " + "x" * 300


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Meaning(unittest.TestCase):
    """Search by meaning needs a real address, because browsers block it for files opened from disk."""

    @classmethod
    def setUpClass(cls):
        folder = build_browser_files.OUTPUT.parent
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=folder))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(channel="chrome")
        cls.page = cls.browser.new_page()
        cls.page.goto(f"http://127.0.0.1:{cls.server.server_port}/index.html")
        cls.page.check("#meaning")
        cls.page.wait_for_function("meeting.vectors", timeout=60000)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def test_tokens_and_vectors_match_python(self):
        texts = ["When is the launch?", OUT_OF_ORDER]
        self.assertEqual(self.page.evaluate("texts => texts.map(model.tokens)", texts), [embedder.tokens(t) for t in texts])
        theirs = np.array(self.page.evaluate("texts => model.embed(texts)", texts))
        # The two runtimes round 8-bit numbers differently, so the vectors are close but not equal.
        self.assertGreater((theirs * embedder.embed(texts)).sum(axis=1).min(), 0.98)

    def test_ranking_matches_python(self):
        for case in json.loads(CASES.read_text(encoding="utf-8")):
            lines = read_transcript(case["transcript"])
            vectors, asked = vectors_for(lines), embedder.embed([question for question, _ in case["asks"]]).tolist()
            for (question, _), vector in zip(case["asks"], asked):
                with self.subTest(question=question):
                    theirs = self.page.evaluate("([t, q, m]) => findPassages(q, readTranscript(t), 4, m).map(l => l.number)",
                                                [case["transcript"], question, [vectors, vector]])
                    self.assertEqual(theirs, [line.number for line in find_passages(question, lines, 4, (vectors, vector))])

    def test_other_words_find_the_line_and_other_subjects_find_nothing(self):
        for question, answer in (("Which date do we go live?", "14 May"), ("What is the capital of France?", "Nothing in the transcript")):
            self.page.fill("#question", question)
            self.page.press("#question", "Enter")
            self.page.wait_for_function("q => document.querySelector('#chat').lastElementChild?.textContent.startsWith(q)", arg=question)
            self.assertIn(answer, self.page.locator("#chat > li").last.inner_text())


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

    def test_search_by_meaning_explains_why_it_cannot_start_from_disk(self):
        self.page.click("#meaning")
        self.page.wait_for_function("document.querySelector('#meaning-note').textContent.includes('needs the live page')")
        self.assertFalse(self.page.is_checked("#meaning"))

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
