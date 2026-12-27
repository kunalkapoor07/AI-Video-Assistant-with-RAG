import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from starlette.testclient import TestClient
from streamlit.testing.v1 import AppTest

from hosted_providers import MAX_MEDIA_BYTES, generate_brief, transcribe_media
from hosted_transcript import SAMPLE_TRANSCRIPT, find_evidence, split_transcript


class HostedTests(unittest.TestCase):
    def test_pasted_subtitles_keep_original_timestamps(self):
        text = "WEBVTT\n\n00:03.000 --> 00:05.000\nRelease notes are ready.\n"
        hits = find_evidence("release notes", split_transcript(text))
        self.assertEqual([(hit.text, hit.timestamp) for hit in hits], [("Release notes are ready.", "00:03")])

    def test_retrieval_returns_matching_cues_without_guessing(self):
        excerpts = split_transcript(SAMPLE_TRANSCRIPT)
        self.assertEqual(find_evidence("Priya", excerpts)[0].timestamp, "00:22")
        self.assertEqual(find_evidence("bookkeeping", excerpts), [])

    def test_oversized_recording_never_reaches_provider(self):
        with patch("hosted_providers.requests.post") as post:
            with self.assertRaises(ValueError):
                transcribe_media("meeting.wav", b"a" * (MAX_MEDIA_BYTES + 1), "audio/wav", "fake")
        post.assert_not_called()

    def test_provider_response_is_validated(self):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": '{"summary":"Pilot","actions":["Review"]}'}}]}
        with patch("hosted_providers.requests.post", return_value=response):
            self.assertEqual(generate_brief("Meeting transcript", "fake")["actions"], ["Review"])
        response.json.return_value["choices"][0]["message"]["content"] = '{"summary":"Pilot","actions":[17]}'
        with patch("hosted_providers.requests.post", return_value=response):
            with self.assertRaises(ValueError):
                generate_brief("Meeting transcript", "fake")

    def test_sample_loads_without_provider_access(self):
        path = Path(__file__).resolve().parents[1] / "web_app.py"
        env = dict(OPENAI_API_KEY="", MISTRAL_API_KEY="", VIDEO_ASSISTANT_ACCESS_CODE="")
        with patch.dict(os.environ, env), patch("hosted_providers.requests.post") as post:
            app = AppTest.from_file(str(path)).run(timeout=15)
        post.assert_not_called()
        self.assertFalse(app.exception)
        self.assertIn("Meeting summary", [item.value for item in app.subheader])

    def test_asgi_health(self):
        from asgi import app

        with TestClient(app) as client:
            response = client.get("/_stcore/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text.strip(), "ok")
