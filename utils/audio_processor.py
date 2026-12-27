"""Convert authorized media to mono WAV and chunk it into isolated workspaces."""
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp
from pydub import AudioSegment

DOWNLOAD_DIR = "downloades"


def is_youtube_url(source: str) -> bool:
    try:
        parsed = urlparse(source)
        return (
            parsed.scheme in {"http", "https"}
            and parsed.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
            and parsed.username is None and parsed.password is None
            and parsed.port in {None, 443, 80}
        )
    except ValueError:
        return False


def download_youtube_audio(url: str, work_dir: str = DOWNLOAD_DIR) -> str:
    if not is_youtube_url(url):
        raise ValueError("Use a valid YouTube URL.")
    directory = Path(work_dir)
    directory.mkdir(parents=True, exist_ok=True)
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(directory / "source.%(ext)s"),
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}],
        "quiet": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "max_filesize": 100 * 1024 * 1024,
        "match_filter": yt_dlp.utils.match_filter_func("duration <= 7200"),
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(url, download=True)
    result = directory / "source.wav"
    if not result.is_file():
        raise ValueError("No downloadable audio was produced (check URL and size/duration limits).")
    return str(result)


def convert_to_wav(input_path: str, work_dir: str | None = None) -> str:
    path = Path(input_path)
    output = Path(work_dir) / "normalized.wav" if work_dir else path.with_name(path.stem + "_converted.wav")
    audio = AudioSegment.from_file(path)
    audio.set_channels(1).set_frame_rate(16000).export(output, format="wav")
    return str(output)


def chunk_audio(wav_path: str, chunk_minutes: int = 10) -> list[str]:
    if chunk_minutes <= 0:
        raise ValueError("Chunk duration must be positive.")
    audio = AudioSegment.from_wav(wav_path).set_channels(1).set_frame_rate(16000)
    if not len(audio):
        raise ValueError("The file does not contain usable audio.")
    if len(audio) > 120 * 60 * 1000:
        raise ValueError("Audio longer than two hours is unsupported.")
    chunk_ms = chunk_minutes * 60000
    chunks = []
    for i, start in enumerate(range(0, len(audio), chunk_ms)):
        chunk_path = f"{wav_path}_chunk_{i}.wav"
        audio[start:start + chunk_ms].export(chunk_path, format="wav")
        chunks.append(chunk_path)
    return chunks


def process_input(source: str, *, work_dir: str | None = None) -> list[str]:
    if source.startswith(("http://", "https://")):
        wav_path = download_youtube_audio(source, work_dir or DOWNLOAD_DIR)
    else:
        wav_path = convert_to_wav(source, work_dir)
    return chunk_audio(wav_path)
