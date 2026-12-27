"""Lightweight, serverless meeting workspace."""

import hmac
import os
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

from hosted_providers import generate_brief, transcribe_media
from hosted_transcript import (
    MAX_TRANSCRIPT_CHARS, SAMPLE_BRIEF, SAMPLE_TRANSCRIPT, find_evidence, split_transcript,
)

load_dotenv()
st.set_page_config(page_title="AI Video Assistant", page_icon=":material/movie:", layout="wide")
st.html(Path(__file__).with_name("web_theme.css"))

for key, value in {
    "transcript_source": "", "input_transcript": "", "brief": None, "unlocked": False,
}.items():
    st.session_state.setdefault(key, value)


def show_brief(brief):
    with st.container(border=True):
        st.subheader("Meeting summary")
        st.text(brief["summary"])
    for title, key in (
        ("Action items", "actions"), ("Decisions", "decisions"), ("Open questions", "questions"),
    ):
        with st.container(border=True):
            st.subheader(title)
            for item in brief[key]:
                st.text(item)
            if not brief[key]:
                st.caption("No items identified.")


def show_transcript(transcript, key):
    excerpts = split_transcript(transcript)
    st.subheader("Find in transcript")
    query = st.text_input(
        "Search for a topic, decision, or person", key=f"search_{key}",
        placeholder="Who is preparing the sample recordings?", max_chars=160,
    )
    if query.strip():
        found = find_evidence(query, excerpts)
        if not found:
            st.info("No matching passages. Try a word or name used in the transcript.")
        for excerpt in found:
            with st.container(border=True):
                if excerpt.timestamp:
                    st.caption(excerpt.timestamp)
                st.text(excerpt.text)
    with st.expander("Read full transcript"):
        st.text(transcript)


def set_transcript(transcript):
    split_transcript(transcript)
    st.session_state.transcript_source = transcript
    st.session_state.brief = None


def request_brief(transcript, key):
    with st.spinner("Preparing a meeting brief…"):
        try:
            st.session_state.brief = generate_brief(transcript, key)
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
            st.error("The meeting brief could not be generated. Your transcript is still available.")


access_code = os.getenv("VIDEO_ASSISTANT_ACCESS_CODE", "").strip()
openai_key = os.getenv("OPENAI_API_KEY", "").strip()
mistral_key = os.getenv("MISTRAL_API_KEY", "").strip()
can_use_provider = bool(access_code and st.session_state.unlocked)

st.html("""
<section class="va-hero">
    <div class="va-wave" aria-hidden="true"></div>
    <h1>AI Video Assistant</h1>
    <p>Find decisions, actions, and evidence in a meeting transcript.</p>
</section>
""")
view = st.segmented_control(
    "Workspace", ["Example", "Your transcript", "Hosted processing"], default="Example",
    key="workspace_view", label_visibility="collapsed",
) or "Example"

if view == "Example":
    st.caption("Fictional meeting · Search and browse without keys or model calls.")
    brief, transcript = st.tabs(["Meeting brief", "Transcript evidence"])
    with brief:
        show_brief(SAMPLE_BRIEF)
    with transcript:
        show_transcript(SAMPLE_TRANSCRIPT, "example")
    st.stop()

if view == "Hosted processing":
    st.header("Process a recording")
    if not access_code or not (openai_key or mistral_key):
        st.info("Provider processing is unavailable. You can explore the example or search a transcript without provider keys.")
        st.stop()
    if not can_use_provider:
        with st.form("unlock"):
            entered = st.text_input("Workspace access code", type="password")
            if st.form_submit_button("Unlock", type="primary"):
                if hmac.compare_digest(entered.encode(), access_code.encode()):
                    st.session_state.unlocked = True
                    st.rerun()
                st.error("That access code is incorrect.")
        st.stop()
    if openai_key:
        st.caption("Upload a short recording you have permission to share. OpenAI receives the file for transcription.")
        upload = st.file_uploader(
            "Recording", type=["mp3", "mp4", "m4a", "wav", "webm"], max_upload_size=4,
        )
        if upload and st.button("Transcribe recording", type="primary"):
            with st.spinner("Transcribing recording…"):
                try:
                    generated = transcribe_media(upload.name, upload.getvalue(), upload.type, openai_key)
                    set_transcript(generated)
                except (requests.RequestException, ValueError, KeyError, TypeError):
                    st.error("The recording could not be transcribed. Check its format or try a shorter clip.")
                else:
                    st.success("Transcript ready. Search it below or open Your transcript.")
    else:
        st.caption("Transcription requires an OpenAI key on the server. You can still create briefs from pasted transcripts.")
    if st.session_state.transcript_source and mistral_key:
        st.caption("Mistral receives the transcript when you request a brief.")
        if st.button("Generate meeting brief"):
            request_brief(st.session_state.transcript_source, mistral_key)
else:
    st.header("Search your transcript")
    st.caption("Paste plain text, SRT or VTT. Search runs in this app without sending the transcript to a model provider.")
    with st.form("transcript_form"):
        entered = st.text_area("Transcript text", key="input_transcript", max_chars=MAX_TRANSCRIPT_CHARS, height=200)
        if st.form_submit_button("Load transcript", type="primary"):
            try:
                set_transcript(entered)
            except ValueError as error:
                st.error(str(error))
    if st.session_state.transcript_source and can_use_provider and mistral_key:
        st.caption("Mistral receives the transcript when you request a brief.")
        if st.button("Generate meeting brief"):
            request_brief(st.session_state.transcript_source, mistral_key)

if st.session_state.transcript_source:
    if st.session_state.brief:
        show_brief(st.session_state.brief)
    show_transcript(st.session_state.transcript_source, "current")
