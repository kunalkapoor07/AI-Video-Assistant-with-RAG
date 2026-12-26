"""Timestamp-aware Whisper and Sarvam transcription."""
import os
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
import requests
import whisper
from pydub import AudioSegment

from core.timeline import Segment, offset_segments, render_transcript

SARVAM_PIECE_SECONDS = 25
SARVAM_STT_TRANSLATE_URL = "https://api.sarvam.ai/speech-to-text-translate"
_model = None


def load_model():
    global _model
    if _model is None:
        _model = whisper.load_model(os.getenv("WHISPER_MODEL", "small"))
    return _model


def wav_duration(path: str) -> float:
    with wave.open(path, "rb") as audio:
        return audio.getnframes() / audio.getframerate()


def transcribe_whisper_timed(chunk_path: str, offset: float, duration: float) -> list[Segment]:
    result = load_model().transcribe(chunk_path, task="transcribe")
    records = result.get("segments", [])
    segments = offset_segments(records, offset=offset, duration=duration)
    if not segments:
        segments = offset_segments(
            [{"start": 0, "end": duration, "text": result.get("text", "")}],
            offset=offset, duration=duration,
        )
    return segments


def _send_to_sarvam(piece_path: str) -> str:
    key = os.getenv("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("SARVAM_API_KEY is not configured.")
    with open(piece_path, "rb") as file:
        response = requests.post(
            SARVAM_STT_TRANSLATE_URL,
            headers={"api-subscription-key": key},
            files={"file": (os.path.basename(piece_path), file, "audio/wav")},
            data={"model": os.getenv("SARVAM_STT_MODEL", "saaras:v2.5"), "with_diarization": "false"},
            timeout=120,
        )
    response.raise_for_status()
    return response.json().get("transcript", "").strip()


def transcribe_sarvam_timed(chunk_path: str, offset: float, duration: float) -> list[Segment]:
    """Sarvam translation uses known 25s input windows, not word-level timing."""
    audio = AudioSegment.from_wav(chunk_path)
    piece_ms = SARVAM_PIECE_SECONDS * 1000
    segments = []
    with TemporaryDirectory(prefix="sarvam_piece_") as work_dir:
        for i, start in enumerate(range(0, len(audio), piece_ms)):
            piece = audio[start:start + piece_ms]
            piece_path = Path(work_dir) / f"piece_{i}.wav"
            piece.export(piece_path, format="wav")
            text = _send_to_sarvam(str(piece_path))
            segments.extend(offset_segments(
                [{"start": start / 1000, "end": (start + len(piece)) / 1000, "text": text}],
                offset=offset, duration=duration,
            ))
    return segments


def transcribe_chunk_whisper(chunk_path: str) -> str:
    return " ".join(s.text for s in transcribe_whisper_timed(chunk_path, 0, wav_duration(chunk_path)))


def transcribe_chunk_sarvam(chunk_path: str) -> str:
    return " ".join(s.text for s in transcribe_sarvam_timed(chunk_path, 0, wav_duration(chunk_path)))


def transcribe_chunk(chunk_path: str, language: str = "english") -> str:
    return transcribe_chunk_sarvam(chunk_path) if language.lower() == "hinglish" else transcribe_chunk_whisper(chunk_path)


def transcribe_timed(chunks: list, language: str = "english") -> list[Segment]:
    if language.lower() not in {"english", "hinglish"}:
        raise ValueError("Unsupported transcription language.")
    provider = transcribe_sarvam_timed if language.lower() == "hinglish" else transcribe_whisper_timed
    segments, offset = [], 0.0
    for chunk in chunks:
        duration = wav_duration(chunk)
        segments.extend(provider(chunk, offset, duration))
        offset += duration
    if not segments:
        raise ValueError("No usable speech was transcribed.")
    return segments


def transcribe_all(chunks: list, language: str = "english") -> str:
    return render_transcript(transcribe_timed(chunks, language))
