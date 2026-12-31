"""Brightleaf web app - run with:  python -m streamlit run app/streamlit_app.py

Pages are grouped in the sidebar: The story (evidence), Plan it (tools) and Trust (model checks).
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # so pages can `from app import ...`
st.set_page_config(page_title="Brightleaf · Marketing mix", page_icon="🌾", layout="wide",
                   initial_sidebar_state="expanded")

from app import ui  # noqa: E402

BUILT = {"home": "pages_/home.py", "sales": "pages_/sales.py", "explorer": "pages_/explorer.py", "drivers": "pages_/drivers.py",
         "channels": "pages_/channels.py", "planner": "pages_/planner.py", "recs": "pages_/recs.py",
         "tracker": "pages_/tracker.py", "calendar": "pages_/calendar.py"}


def placeholder(pid, label):
    def page():
        ui.setup(pid)
        ui.header(label, "This page is being built next.")
    page.__name__ = pid
    return page


pages = [st.Page(BUILT.get(pid) or placeholder(pid, label), title=label, url_path=path or "home", default=(pid == "home"))
         for pid, label, path in ui.PAGES]
st.navigation(pages, position="hidden").run()
