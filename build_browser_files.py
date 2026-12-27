"""Copy the shared rules and the sample meeting into docs/ for the browser."""
import json
from pathlib import Path

from core.meeting import RULES
from core.sample import SAMPLE_TITLE, SAMPLE_TRANSCRIPT

OUTPUT = Path(__file__).resolve().parent / "docs" / "shared.js"


def build() -> str:
    sample = {"title": SAMPLE_TITLE, "transcript": SAMPLE_TRANSCRIPT}
    return (f"const RULES = {json.dumps(RULES, indent=1)};\n"
            f"const SAMPLE = {json.dumps(sample, indent=1)};\n")


if __name__ == "__main__":
    OUTPUT.write_text(build(), encoding="utf-8")
