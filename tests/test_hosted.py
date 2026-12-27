import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from starlette.testclient import TestClient
from streamlit.testing.v1 import AppTest

from core.meeting import read_transcript
from core.sample import SAMPLE_TRANSCRIPT
from hosted_providers import MAX_MEDIA_BYTES, answer_question, generate_brief, transcribe_media

APP = str(Path(__file__).resolve().parents[1] / "web_app.py")
LINES = read_transcript(SAMPLE_TRANSCRIPT)


def model_says(content):
    response = Mock()
    response.json.return_value = {"choices": [{"message": {"content": json.dumps(content)}}]}
    return patch("hosted_providers.requests.post", return_value=response)


class Providers(unittest.TestCase):
    def test_oversized_recording_never_reaches_provider(self):
        with patch("hosted_providers.requests.post") as post:
            with self.assertRaises(ValueError):
                transcribe_media("meeting.wav", b"a" * (MAX_MEDIA_BYTES + 1), "audio/wav", "fake")
        post.assert_not_called()

    def test_notes_without_a_real_line_are_dropped(self):
        with model_says({"summary": "Launch", "actions": [
                {"text": "Fix checkout", "owner": "Tom", "due": None, "line": 3},
                {"text": "Invented", "owner": "Tom", "due": None, "line": 99}]}):
            _, notes = generate_brief(LINES, "fake")
        self.assertEqual([(n.text, n.owner, n.line) for n in notes["actions"]], [("Fix checkout", "Tom", 3)])

    def test_malformed_notes_are_rejected(self):
        for bad in ({"summary": "x", "actions": [17]}, {"summary": "x", "actions": [{"text": "x", "owner": 3, "line": 1}]},
                    {"actions": []}, ["x"]):
            with self.subTest(bad=bad), model_says(bad), self.assertRaises(ValueError):
                generate_brief(LINES, "fake")

    def test_answer_needs_a_citation_from_the_given_passages(self):
        with model_says({"answer": "14 May.", "lines": [5, 99]}):
            answer, lines = answer_question("When is the launch?", LINES[3:6], "fake")
        self.assertEqual((answer, [line.source for line in lines]), ("14 May.", ["00:44"]))
        for uncited in ([], [1]):
            with model_says({"answer": "14 May.", "lines": uncited}):
                self.assertIsNone(answer_question("When is the launch?", LINES[3:6], "fake"))


class Workspace(unittest.TestCase):
    def run_app(self, **keys):
        env = {"OPENAI_API_KEY": "", "MISTRAL_API_KEY": "", "VIDEO_ASSISTANT_ACCESS_CODE": "", **keys}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        app = AppTest.from_file(APP).run(timeout=15)
        self.assertFalse(app.exception)
        return app

    def ask(self, app, question):
        app.text_input[0].set_value(question)
        next(button for button in app.button if button.label == "Ask").click().run(timeout=15)
        self.assertFalse(app.exception)
        return [item.value for item in [*app.text, *app.markdown]]

    def test_sample_answers_without_any_provider(self):
        with patch("hosted_providers.requests.post") as post:
            texts = self.ask(self.run_app(), "When is the launch?")
        post.assert_not_called()
        self.assertTrue(any("14 May" in text for text in texts))

    def test_locked_app_never_calls_a_provider(self):
        with patch("hosted_providers.requests.post") as post:
            self.ask(self.run_app(MISTRAL_API_KEY="fake", VIDEO_ASSISTANT_ACCESS_CODE="code"), "When is the launch?")
        post.assert_not_called()

    def test_unlocked_app_shows_cited_answer_and_survives_provider_failure(self):
        app = self.run_app(MISTRAL_API_KEY="fake", VIDEO_ASSISTANT_ACCESS_CODE="code")
        app.session_state["unlocked"] = True
        app.run()
        with model_says({"answer": "The launch is on 14 May.", "lines": [5]}):
            self.assertIn("The launch is on 14 May.", self.ask(app, "When is the launch?"))
        with patch("hosted_providers.requests.post", side_effect=ValueError):
            self.ask(app, "When is the launch?")
        self.assertTrue(app.warning)

    def test_transcript_text_cannot_add_html(self):
        app = self.run_app()
        app.session_state["lines"] = read_transcript("[00:01] Eve: <img src=x onerror=alert(1)> will load now")
        app.session_state["notes"] = {"actions": [], "decisions": [], "questions": []}
        app.run()
        self.assertFalse(any("<img" in block.proto.body for block in app.get("html")))

    def test_asgi_health(self):
        from asgi import app

        with TestClient(app) as client:
            response = client.get("/_stcore/health")
        self.assertEqual((response.status_code, response.text.strip()), (200, "ok"))


if __name__ == "__main__":
    unittest.main()
