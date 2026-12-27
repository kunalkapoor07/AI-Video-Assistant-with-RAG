"""Hosted meeting workspace. Works without keys, and uses a model only when unlocked."""

import hmac
import os
import re
from datetime import date
from html import escape
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

from core.exports import calendar, markdown
from core.meeting import MAX_TRANSCRIPT_CHARS, find_notes, find_passages, read_transcript, reply
from core.sample import SAMPLE_SUMMARY, SAMPLE_TITLE, SAMPLE_TRANSCRIPT
from hosted_providers import answer_question, generate_brief, transcribe_media

PROVIDER_ERRORS = (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError)

load_dotenv()
st.set_page_config(page_title="AI Video Assistant", page_icon=":material/forum:", layout="wide")
st.html(Path(__file__).with_name("web_theme.css"))


def open_meeting(title, transcript, summary="", sample=False):
    lines = read_transcript(transcript)
    number = st.session_state.get("number", 0) + 1  # keeps widgets of one meeting apart from the next
    st.session_state.update(number=number, title=title, lines=lines, notes=find_notes(lines), summary=summary,
                            sample=sample, by_model=False, chat=[], marked=set())


if "lines" not in st.session_state:
    open_meeting(SAMPLE_TITLE, SAMPLE_TRANSCRIPT, SAMPLE_SUMMARY, sample=True)

state = st.session_state
access_code = os.getenv("VIDEO_ASSISTANT_ACCESS_CODE", "").strip()
openai_key = os.getenv("OPENAI_API_KEY", "").strip()
mistral_key = os.getenv("MISTRAL_API_KEY", "").strip()
has_provider = bool(access_code and (openai_key or mistral_key))
unlocked = has_provider and state.get("unlocked", False)


def moment(line):
    """A link that scrolls to the line. Built from the line number only, so no text is trusted."""
    return f"[{line.source}](#line-{line.number})"


def plain(text):
    """Show transcript text as it is, even where it looks like Markdown."""
    return re.sub(r"([\\`*_{}\[\]()<>#+\-.!|~:$&])", r"\\\1", text)


@st.dialog("Use your own meeting", width="large")
def load_dialog():
    if unlocked and openai_key:
        source = st.segmented_control("Source", ["Transcript", "Recording"], default="Transcript")
    else:
        source = "Transcript"
    title = st.text_input("Meeting name", max_chars=120, placeholder="Weekly planning")
    if source == "Recording":
        st.caption("OpenAI receives the recording. Upload only what you have permission to share. "
                   "This transcript has no times, so answers point to line numbers.")
        upload = st.file_uploader("Recording, up to 4 MB", type=["mp3", "mp4", "m4a", "wav", "webm"], max_upload_size=4)
        if upload and st.button("Transcribe", type="primary"):
            try:
                with st.spinner("Transcribing the recording"):
                    text = transcribe_media(upload.name, upload.getvalue(), upload.type, openai_key)
                open_meeting(title.strip() or "Your meeting", text)
            except PROVIDER_ERRORS:
                st.error("The recording could not be transcribed. Check its format or try a shorter clip.")
            else:
                st.rerun()
        return
    st.caption("Plain text, SRT or VTT. It stays in this session and is not sent to an AI provider unless you ask for that.")
    text = st.text_area("Transcript", height=240, max_chars=MAX_TRANSCRIPT_CHARS,
                        placeholder="[00:22] Priya: I will prepare the recordings by Friday.")
    if st.button("Load transcript", type="primary"):
        try:
            open_meeting(title.strip() or "Your meeting", text)
        except ValueError as error:
            st.error(str(error))
        else:
            st.rerun()


def add_answer(question):
    entry = {"question": question, "answer": None, **reply(question, state.lines, state.notes)}
    if unlocked and mistral_key:
        passages = entry["lines"] if entry["notes"] else find_passages(question, state.lines, limit=8)
        try:
            result = answer_question(question, passages, mistral_key) if passages else None
        except PROVIDER_ERRORS:
            entry["warning"] = "The AI provider did not answer, so these are matching passages."
        else:
            if result:
                entry.update(answer=result[0], lines=result[1], notes=[])
    state.chat.append(entry)
    state.marked = {line.number for line in entry["lines"]}


def show_answer(entry):
    if entry.get("warning"):
        st.warning(entry["warning"])
    if entry["answer"]:
        st.text(entry["answer"])
        st.caption("Written by an AI model from the lines below. Check them.")
    if not entry["lines"]:
        st.write("Nothing in the transcript matches those words. Try a name or term people used in the meeting.")
    if entry["notes"]:
        rows = [(state.lines[note.line - 1], f"{note.owner}: {note.text}" if note.owner else note.text) for note in entry["notes"]]
    else:
        rows = [(line, f"{line.speaker}: {line.text}" if line.speaker else line.text) for line in entry["lines"]]
    for line, text in rows:
        st.markdown(f"{moment(line)} {plain(text)}")


def show_notes():
    for kind, heading, empty in (("actions", "Action items", "No action items found."),
                                 ("decisions", "Decisions", "No decisions found."),
                                 ("questions", "Open questions", "No open questions found.")):
        st.subheader(heading)
        if not state.notes[kind]:
            st.caption(empty)
        for i, note in enumerate(state.notes[kind]):
            where = moment(state.lines[note.line - 1])
            if kind == "actions":
                st.checkbox(plain(note.text), key=f"done_{state.number}_{i}")
                who = plain(note.owner) if note.owner else "No owner named"
                st.caption(f"{who}, {'due ' + plain(note.due) if note.due else 'no date'}. {where}")
            else:
                st.markdown(f"{plain(note.text)} {where}")
    st.caption("Written by an AI model. Check each item against its line." if state.by_model else
               "Found by sentence patterns, not by a model. They miss some items, so check the transcript.")


def show_save():
    done = {i for i in range(len(state.notes["actions"])) if state.get(f"done_{state.number}_{i}")}
    st.subheader("Save")
    held = st.date_input("Meeting date", value=date.today())
    st.download_button("Download notes", markdown(state.title, state.notes, state.lines, done, state.summary),
                       file_name="meeting-notes.md", mime="text/markdown")
    waiting = [note for i, note in enumerate(state.notes["actions"]) if i not in done]
    events, count = calendar(state.title, waiting, held)
    st.download_button("Download due dates for calendar", events, file_name="meeting-due-dates.ics",
                       mime="text/calendar", disabled=not count)
    if waiting:
        st.caption(f"{count} of {len(waiting)} unfinished items name a clear date.")


def show_transcript():
    rows = "".join(
        f'<li id="line-{line.number}" class="{"on" if line.number in state.marked else ""}"><span>{line.source}</span>'
        f'<p>{f"<strong>{escape(line.speaker)}</strong> " if line.speaker else ""}{escape(line.text)}</p></li>'
        for line in state.lines)
    st.subheader("Transcript")
    st.html(f'<ol class="va-lines">{rows}</ol>')


head, actions = st.columns([3, 1], vertical_alignment="bottom")
with head:
    st.html(f'<h1 class="va-title">{escape(state.title)}</h1>')
    speakers = {line.speaker for line in state.lines if line.speaker}
    st.caption(("An invented meeting to try. " if state.sample else "") + f"{len(state.lines)} lines"
               + (f", {len(speakers)} speakers" if speakers else ""))
with actions:
    if st.button("Use your own meeting", type="primary"):
        load_dialog()
    if has_provider and not unlocked:
        with st.popover("Unlock AI features"), st.form("unlock", border=False):
            entered = st.text_input("Access code", type="password")
            if st.form_submit_button("Unlock"):
                if hmac.compare_digest(entered.encode(), access_code.encode()):
                    state.unlocked = True
                    st.rerun()
                st.error("That access code is incorrect.")

left, right = st.columns([11, 10], gap="large")
with left:
    if state.summary:
        st.text(state.summary)
    if unlocked and mistral_key:
        if st.button("Write a summary and notes with AI", help="Mistral receives the transcript."):
            try:
                with st.spinner("Writing the summary"):
                    summary, notes = generate_brief(state.lines, mistral_key)
            except PROVIDER_ERRORS:
                st.error("The AI provider could not write a summary. Your transcript and notes are unchanged.")
            else:
                # A new number clears ticks that belonged to the old list.
                state.update(summary=summary, notes=notes, by_model=True, number=state.number + 1)
                st.rerun()
        st.caption("AI features are on. Mistral receives your questions with the matching passages.")
    st.subheader("Ask about this meeting")
    with st.form("ask", clear_on_submit=True, border=False):
        box, send = st.columns([5, 1], vertical_alignment="bottom")
        asked = box.text_input("Your question", max_chars=200, placeholder="When is the launch?", label_visibility="collapsed")
        if send.form_submit_button("Ask", type="primary") and asked.strip():
            add_answer(asked.strip())
    for entry in reversed(state.chat):
        with st.container(border=True):
            st.markdown("**You asked**")
            st.text(entry["question"])
            show_answer(entry)
    if not (unlocked and mistral_key):
        st.caption("Answers quote the transcript word for word. No AI model is used.")
    show_notes()
    show_save()
with right:
    show_transcript()
