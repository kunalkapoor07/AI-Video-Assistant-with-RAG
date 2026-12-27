"""Run the local app's invented meeting. Heavy speech and model libraries are replaced by stubs."""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

STUBS = ("core.extractor", "core.summarizer", "core.transcriber", "core.rag_engine", "utils.audio_processor")


class LocalApp(unittest.TestCase):
    def test_invented_meeting_can_be_opened_and_asked(self):
        stubs = {name: MagicMock() for name in STUBS}
        stubs["core.rag_engine"].ask_question = lambda chain, question: chain.invoke(question)
        with patch.dict(sys.modules, stubs):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=15)
            next(b for b in app.button if b.label == "Try an invented meeting").click().run()
            next(box for box in app.text_input if box.label == "Ask about this meeting").set_value("pilot budget")
            next(b for b in app.button if b.label == "Ask").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("fifty thousand rupees" in item.value for item in app.text))


if __name__ == "__main__":
    unittest.main()
