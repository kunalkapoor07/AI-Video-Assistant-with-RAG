"""Public Vercel entry point. The original local app stays in app.py."""

from pathlib import Path

import streamlit as st

app = st.App(Path(__file__).with_name("web_app.py"))
