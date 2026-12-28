"""Turn sentences into vectors with all-MiniLM-L6-v2, a small open model that runs on a normal processor.

docs/search.js follows the same steps in the browser with the same model file.
"""
import re
import unicodedata
from functools import cache
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parents[1] / "docs" / "model"
MAX_TOKENS = 256
_WORDS = re.compile(r"[^\W_]+|[^\w\s]|_")


@cache
def _vocabulary():
    return {word: i for i, word in enumerate((FOLDER / "vocab.txt").read_text(encoding="utf-8").split("\n"))}


def tokens(text):
    """WordPiece ids: split each word into the longest known pieces, from the left."""
    words = _vocabulary()
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    ids = [words["[CLS]"]]
    for word in _WORDS.findall(plain):
        pieces, start = [], 0
        while start < len(word):
            for end in range(len(word), start, -1):
                piece = words.get(("##" if start else "") + word[start:end])
                if piece is not None:
                    break
            else:
                pieces = [words["[UNK]"]]
                break
            pieces.append(piece)
            start = end
        ids += pieces
    return ids[:MAX_TOKENS - 1] + [words["[SEP]"]]


@cache
def _session():
    import onnxruntime
    return onnxruntime.InferenceSession(FOLDER / "all-MiniLM-L6-v2-int8.onnx", providers=["CPUExecutionProvider"])


def embed(texts, batch=32):
    """One vector of length 1 for each text. Similar meanings point the same way."""
    lists = [tokens(text) for text in texts]
    order = sorted(range(len(lists)), key=lambda i: len(lists[i]))
    vectors = np.zeros((len(lists), 384), "float32")
    for at in range(0, len(order), batch):
        chosen = order[at:at + batch]
        ids = np.zeros((len(chosen), len(lists[chosen[-1]])), "int64")
        for row, i in enumerate(chosen):
            ids[row, :len(lists[i])] = lists[i]
        mask = (ids > 0).astype("int64")
        states = _session().run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
        total = (states * mask[..., None]).sum(axis=1)
        vectors[chosen] = total / np.linalg.norm(total, axis=1, keepdims=True)
    return vectors
