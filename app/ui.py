"""Shared look for every page: colours, fonts, the yellow sidebar and small HTML helpers.

Pages call `setup(active)` first, then build their content with `html(...)`.
"""
import os
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"
API_DOCS = os.getenv("API_DOCS_URL", os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/") + "/docs")
GITHUB = os.getenv("GITHUB_URL", "https://github.com/")

# Brand colours (same as the mockups)
GREEN, DARK, CREAM, GOLD, ROSE = "#1F4D2B", "#1A1A1A", "#FBFAF4", "#F2C14E", "#F2A7B8"

# The six pages: (id, label, url path)
PAGES = [("home", "Home", ""), ("sales", "Sales story", "sales-story"),
         ("drivers", "What drives sales", "what-drives-sales"), ("channels", "Channel performance", "channel-performance"),
         ("planner", "Budget planner", "budget-planner"), ("recs", "Recommendations", "recommendations")]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Baloo+2:wght@500;700;800&family=Dancing+Script:wght@700&family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="st-"], .stApp { font-family: Inter, 'Segoe UI', sans-serif; }
.stApp { background: #FBFAF4; }
header[data-testid="stHeader"], [data-testid="stToolbar"], footer { display: none; }
.block-container { padding: 0 !important; max-width: none !important; }
[data-testid="stMainBlockContainer"] { padding: 0 !important; }
section[data-testid="stSidebar"] { width: 280px !important; min-width: 280px !important;
  background: linear-gradient(180deg, #F1E2BC 0%, #E6CF97 100%); }
section[data-testid="stSidebar"] > div { background: transparent; }
[data-testid="stSidebarHeader"], [data-testid="stSidebarCollapseButton"] { display: none; }
[data-testid="stSidebarUserContent"] { padding: 28px 20px !important; }
[data-testid="stElementContainer"] { margin: 0; }
div[data-testid="stVerticalBlock"] { gap: 0; }
a { color: #1F4D2B; } a:hover { color: #2E6B3A; }
section[data-testid="stSidebar"] a { color: #1F4D2B !important; }
.bl-nav a { display: flex; align-items: center; min-height: 44px; padding: 0 18px; border-radius: 10px;
  color: #2F3B2C; text-decoration: none; font-size: 14px; white-space: nowrap; }
.bl-nav a.on { padding: 0 14px; color: #1F4D2B !important; background: rgba(31,77,43,0.12); border-left: 4px solid #1F4D2B; color: #1F4D2B; font-weight: 700; }
.bl-nav a:hover { background: rgba(31,77,43,0.07); }
[class*="st-key-pad"] { padding: 32px 48px 0 48px; max-width: 1180px; box-sizing: border-box; }
[class*="st-key-card"] { border-radius: 16px; padding: 20px 22px !important; box-shadow: 0 2px 10px rgba(31,77,43,0.07); }
.st-key-card-rose { background: radial-gradient(ellipse 420px 200px at 88% 12%, rgba(242,167,184,0.30), rgba(242,167,184,0) 70%), #FFFFFF; border: 1px solid #F2C4D1; }
.st-key-card-cream { background: #FBF3DC; border: 1px solid #EBD9A6; }
.st-key-card-green { background: #DDE8D8; }
.st-key-card-budget { background: #FFFFFF; border-top: 4px solid #F2C14E; }
.st-key-pad-plan { padding-top: 22px; }
[class*="st-key-card"] div[data-testid="stVerticalBlock"] { gap: 10px !important; }
[data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-card"] [data-testid="stMarkdownContainer"] p { margin-bottom: 0; }
[data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"]) { margin-bottom: 4px; }
section[data-testid="stSidebar"] label p { font-size: 12px; font-weight: 700; color: #2F3B2C; }
section[data-testid="stSidebar"] div[data-baseweb="select"] > div { background: #FFFFFF; border-radius: 8px; }
</style>
"""


def html(markup: str):
    """Render a block of our own HTML (cards, charts made of divs)."""
    # Markdown treats indented or blank lines as code/paragraphs, so flatten the HTML first.
    flat = " ".join(line.strip() for line in markup.splitlines())
    st.markdown(flat, unsafe_allow_html=True)


def sidebar(active: str, filters=None):
    """Logo, page links, (optional filters), barley watermark, our range, and API/GitHub links."""
    links = "".join(f'<a href="/{path or "home"}" target="_self" class="{"on" if pid == active else ""}">{label}</a>'
                    for pid, label, path in PAGES)
    logo = (ASSETS / "logo_sidebar.svg").read_text(encoding="utf-8")
    barley = (ASSETS / "barley.svg").read_text(encoding="utf-8")
    products = (ASSETS / "products.html").read_text(encoding="utf-8")
    with st.sidebar:
        html(f"""
<div style="display:flex;flex-direction:column;gap:24px;font-family:Inter,'Segoe UI',sans-serif;margin-bottom:20px">
<div style="display:flex;justify-content:center;padding:8px;border-radius:120px;background:radial-gradient(circle, rgba(242,167,184,0.35) 0%, rgba(242,167,184,0) 70%)">{logo}</div>
<nav class="bl-nav" style="display:flex;flex-direction:column;gap:4px">{links}</nav>
</div>""")
        result = None
        if filters:
            html('<div style="font-size:12px;font-weight:700;letter-spacing:2px;color:#5C4A1A;margin:4px 0 8px">FILTERS</div>')
            result = filters()
        else:
            html(f'<div style="display:flex;justify-content:center;height:260px;overflow:hidden">{barley}</div>')
        html(f"""
<div style="border-top:1px solid rgba(138,106,31,0.25);padding-top:16px;margin-top:24px">
<div style="font-size:12px;font-weight:700;letter-spacing:2px;color:#5C4A1A;margin-bottom:10px">OUR RANGE</div>
{products}
</div>
<div style="display:flex;flex-direction:column;margin-top:24px">
<a href="{API_DOCS}" target="_blank" style="display:flex;align-items:center;min-height:44px;padding:0 14px;font-size:14px;font-weight:600">API docs ↗</a>
<a href="{GITHUB}" target="_blank" style="display:flex;align-items:center;min-height:44px;padding:0 14px;font-size:14px;font-weight:600">GitHub code ↗</a>
</div>""")
    return result


def mockup(name: str):
    """Static part of a page taken from the finished mockup (assets/pages/<name>.html)."""
    html((ASSETS / "pages" / f"{name}.html").read_text(encoding="utf-8"))


def header(title: str, subtitle: str):
    """Dark-green band at the top of each page."""
    html(f"""
<header style="background:#1F4D2B;padding:28px 48px 30px;display:flex;flex-direction:column;gap:6px">
  <h1 style="margin:0;padding:0;font-family:'Baloo 2','Trebuchet MS',sans-serif;font-size:40px;font-weight:800;line-height:1.1;color:#FBFAF4">{title}</h1>
  <p style="margin:0;font-size:16px;color:#DDE8D8">{subtitle}</p>
</header>""")


def setup(active: str, filters=None):
    """Call once at the top of every page. Returns whatever `filters()` returns."""
    html(CSS)
    return sidebar(active, filters)
