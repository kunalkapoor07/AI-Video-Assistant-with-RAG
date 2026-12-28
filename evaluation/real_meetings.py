"""Compare word search with search by meaning on real meetings.

QMSum (Zhong et al., 2021) has transcripts of product, university and parliament
meetings, with questions and the turns that answer them, marked by people.
Settings were chosen on its "val" meetings. "test" and "train" were scored once.

    git clone --depth 1 https://github.com/Yale-LILY/QMSum
    python -m evaluation.real_meetings QMSum test
"""
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from core.embedder import embed
from core.meeting import MAX_LINE_WORDS, Line, find_passages, worth_reading


def read(path):
    """Lines as the app would split them, the turn each came from, and the marked questions."""
    meeting = json.loads(Path(path).read_text(encoding="utf-8"))
    lines, turns = [], []
    for number, turn in enumerate(meeting["meeting_transcripts"]):
        text = re.sub(r" ([.,?!';:])", r"\1", re.sub(r"\{\w+\}", "", turn["content"]))
        words = text.split()
        for at in range(0, len(words), MAX_LINE_WORDS):
            lines.append(Line(len(lines) + 1, " ".join(words[at:at + MAX_LINE_WORDS]), None, turn["speaker"]))
            turns.append(number)
    asks = [(ask["query"], {turn for first, last in ask["relevant_text_span"] for turn in range(int(first), int(last) + 1)})
            for ask in meeting["specific_query_list"]]
    return lines, turns, [ask for ask in asks if ask[1]]


def vectors_for(lines):
    read_out = [i for i, line in enumerate(lines) if worth_reading(line)]
    found = np.zeros((len(lines), 384))
    found[read_out] = embed([f"{lines[i].speaker}: {lines[i].text}" if lines[i].speaker else lines[i].text for i in read_out])
    return found.tolist()


def score_meeting(path):
    """For each question and method: is the first line right, is any of three, and the share of three."""
    lines, turns, asks = read(path)
    if not asks:
        return []
    vectors, wanted = vectors_for(lines), embed([question for question, _ in asks]).tolist()
    rows = []
    for (question, answer), vector in zip(asks, wanted):
        row = []
        for meaning in (None, (vectors, vector)):
            right = [turns[line.number - 1] in answer for line in find_passages(question, lines, 3, meaning)]
            row.append((bool(right[:1] == [True]), any(right), sum(right) / 3))
        rows.append(row)
    return rows


def main(folder, split, every=1):
    paths = sorted((Path(folder) / "data" / "ALL" / split).glob("*.json"))[::every]
    with ProcessPoolExecutor() as pool:
        rows = np.array([row for rows in pool.map(score_meeting, paths) for row in rows], float)
    words, meaning = rows[:, 0], rows[:, 1]
    draws = np.random.default_rng(1).integers(0, len(rows), (4000, len(rows)))
    print(f"{len(paths)} meetings, {len(rows)} questions")
    for i, name in enumerate(("first line right", "a right line in three", "share of three right")):
        low, high = np.quantile((meaning - words)[draws, i].mean(axis=1), [0.025, 0.975])
        print(f"{name:22} words {words[:, i].mean():.3f}   meaning {meaning[:, i].mean():.3f}   gain {low:+.3f} to {high:+.3f}")


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:]))
