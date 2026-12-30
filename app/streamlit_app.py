"""Brightleaf web app - run with:  streamlit run app/streamlit_app.py

Six pages that tell one story. Six pages that tell one story, from what happened to what to do next.
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # so pages can `from app import ...`
st.set_page_config(page_title="Brightleaf · Marketing mix", page_icon="🌾", layout="wide",
                   initial_sidebar_state="expanded")

from app import ui  # noqa: E402


def placeholder(pid, label):
    def page():
        ui.setup(pid)
        ui.header(label, "This page is being built next.")
    page.__name__ = pid
    return page


BUILT = {"home": "pages_/home.py", "sales": "pages_/sales.py", "drivers": "pages_/drivers.py", "channels": "pages_/channels.py",
         "planner": "pages_/planner.py", "recs": "pages_/recs.py"}
pages = []
for pid, label, path in ui.PAGES:
    src = BUILT.get(pid) or placeholder(pid, label)
    pages.append(st.Page(src, title=label, url_path=path or "home", default=(pid == "home")))
st.navigation(pages, position="hidden").run()
