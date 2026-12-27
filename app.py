"""Local app: download or upload media, transcribe it, then summarise and chat with citations."""
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st
from dotenv import load_dotenv

from core.demo import demo_result
from core.extractor import extract_action_items, extract_key_decisions, extract_questions
from core.rag_engine import ask_question, build_rag_chain
from core.summarizer import generate_title, summarize
from core.timeline import render_transcript
from core.transcriber import transcribe_timed
from utils.audio_processor import is_youtube_url, process_input

MAX_UPLOAD_BYTES = 100 * 1024 * 1024

load_dotenv()
st.set_page_config(page_title="AI Video Assistant", page_icon=":material/movie:", layout="wide")
st.session_state.setdefault("result", None)
st.session_state.setdefault("chat", [])


def input_problem(url, upload):
    if not url and upload is None:
        return "Enter a YouTube link or upload a file."
    if url and upload is not None:
        return "Choose either a YouTube link or a file."
    if url and not is_youtube_url(url):
        return "Only YouTube links are supported. Use the upload for other files."
    if upload is not None and upload.size > MAX_UPLOAD_BYTES:
        return "Uploads are limited to 100 MiB."
    return None


def analyse(url, upload, language, status):
    with TemporaryDirectory(prefix="meeting_") as work_dir:
        source = url
        if upload is not None:
            path = Path(work_dir) / ("upload" + Path(upload.name).suffix.lower())
            path.write_bytes(upload.getbuffer())
            source = str(path)
        status.write("Preparing the audio")
        chunks = process_input(source, work_dir=work_dir)
        status.write("Transcribing")
        segments = transcribe_timed(chunks, language)
    transcript = render_transcript(segments)
    status.write("Writing the summary")
    result = {"title": generate_title(transcript), "transcript": transcript, "summary": summarize(transcript)}
    status.write("Listing actions, decisions and questions")
    result.update(action_items=extract_action_items(transcript), key_decisions=extract_key_decisions(transcript),
                  open_questions=extract_questions(transcript))
    status.write("Preparing the chat")
    result["rag_chain"] = build_rag_chain(transcript, segments=segments)
    return result


with st.sidebar:
    st.header("Choose a meeting")
    link = st.text_input("YouTube link", placeholder="https://youtube.com/watch?v=...").strip()
    media = st.file_uploader("Or upload a recording", type=["mp4", "mov", "mkv", "webm", "mp3", "wav", "m4a", "ogg"])
    spoken = st.selectbox("Language", ["english", "hinglish"], format_func=str.title)
    st.caption("Use only meetings you have permission to process. The AI providers you set up may receive the audio and transcript.")
    start = st.button("Analyse", type="primary", width="stretch")
    demo = st.button("Try an invented meeting", width="stretch")

if demo:
    st.session_state.update(result=demo_result(), chat=[])

if start:
    if problem := input_problem(link, media):
        st.error(problem)
    else:
        st.session_state.update(result=None, chat=[])
        with st.status("Analysing the meeting", expanded=True) as progress:
            try:
                st.session_state.result = analyse(link, media, spoken, progress)
            except Exception:  # providers and media tools raise many types, and none should end the session
                progress.update(label="The meeting could not be analysed", state="error")
                st.error("Check the file, your API keys and your connection, then try again.")
            else:
                progress.update(label="Meeting ready", state="complete", expanded=False)

result = st.session_state.result
if not result:
    st.title("AI Video Assistant")
    st.write("Choose a YouTube video or a recording on the left. You get a transcript with times, a summary, "
             "action items, and a chat that cites the transcript.")
    st.stop()

st.title(result["title"])
if result.get("demo_mode"):
    st.info("This meeting is invented. The chat finds matching words and does not use an AI model.")
st.write(result["summary"])

chat, notes, transcript = st.tabs(["Chat", "Notes", "Transcript"])
with chat:
    for message in st.session_state.chat:
        with st.chat_message(message["role"]):
            st.text(message["content"])
    with st.form("ask", clear_on_submit=True, border=False):
        question = st.text_input("Ask about this meeting", placeholder="What did we decide?").strip()
        if st.form_submit_button("Ask", type="primary") and question:
            try:
                with st.spinner("Looking through the transcript"):
                    answer = ask_question(result["rag_chain"], question)
            except Exception:  # same reason as above
                st.error("The AI provider could not answer. Try again.")
            else:
                st.session_state.chat += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
                st.rerun()
with notes:
    for heading, key in (("Action items", "action_items"), ("Decisions", "key_decisions"), ("Open questions", "open_questions")):
        st.subheader(heading)
        st.text(result[key])
with transcript:
    st.download_button("Download transcript", result["transcript"], file_name="meeting-transcript.txt", mime="text/plain")
    st.text(result["transcript"])
