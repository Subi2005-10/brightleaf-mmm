"""Shared look for every page: colours, fonts, the fixed Brightleaf sidebar and small HTML helpers.

Pages call `setup(active)` first, then build their content with `html(...)` and the card helpers.
"""
import os
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"
API_DOCS = os.getenv("API_DOCS_URL", os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/") + "/docs")
GITHUB = os.getenv("GITHUB_URL", "https://github.com/")

GREEN, GOLD, ROSE, BLUE, CREAM = "#1F4D2B", "#F2C14E", "#F2A7B8", "#5B8DB8", "#FBFAF4"
BALOO = "font-family:'Baloo 2','Trebuchet MS',sans-serif"

# Sidebar groups: (group label, [(page id, label, url path)])
GROUPS = [
    ("THE STORY", [("home", "Home", ""), ("sales", "Sales story", "sales-story"), ("explorer", "Data explorer", "data-explorer"),
                   ("drivers", "What drives sales", "what-drives-sales"), ("channels", "Channel performance", "channel-performance")]),
    ("PLAN IT", [("planner", "Budget planner", "budget-planner"), ("calendar", "Festival calendar", "festival-calendar"),
                 ("recs", "Recommendations", "recommendations"), ("tracker", "Plan tracker", "plan-tracker")]),
    ("TRUST", [("checks", "Model checks", "model-checks")]),
]
PAGES = [p for _, items in GROUPS for p in items]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Baloo+2:wght@500;700;800&family=Dancing+Script:wght@700&family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="st-"], .stApp { font-family: Inter, 'Segoe UI', sans-serif; }
[data-testid="stIconMaterial"], [data-testid="stExpanderIcon"], span[class*="material"] { font-family: 'Material Symbols Rounded' !important; }
.stApp { background: #FBFAF4; }
header[data-testid="stHeader"], [data-testid="stToolbar"], footer { display: none; }
.block-container, [data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: none !important; }
div[data-testid="stVerticalBlock"] { gap: 0; }
[data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
a { color: #1F4D2B; } a:hover { color: #2E6B3A; }

/* fixed, compact sidebar that fits one screen */
section[data-testid="stSidebar"] { width: 260px !important; min-width: 260px !important;
  background: linear-gradient(180deg, #F1E2BC 0%, #E6CF97 100%); }
section[data-testid="stSidebar"] > div { background: transparent; }
[data-testid="stSidebarHeader"], [data-testid="stSidebarCollapseButton"] { display: none; }
[data-testid="stSidebarUserContent"] { padding: 18px 16px 12px !important; }
section[data-testid="stSidebar"] a { color: #1F4D2B !important; }
.bl-side { display: flex; flex-direction: column; height: calc(100vh - 34px); }
.bl-nav a { display: flex; align-items: center; min-height: 30px; padding: 0 12px; border-radius: 8px;
  color: #2F3B2C !important; text-decoration: none; font-size: 14px; white-space: nowrap; }
.bl-nav a.on { padding: 0 9px; background: rgba(31,77,43,0.13); border-left: 3px solid #1F4D2B; color: #1F4D2B !important; font-weight: 700; }
.bl-nav a:hover { background: rgba(31,77,43,0.07); }
.bl-group { font-size: 11px; font-weight: 700; letter-spacing: 1.6px; color: #6B5520; margin: 10px 0 2px 12px; }

/* main-area type scale */
.stMain h1 { font-size: 30px !important; }
.stMain h2 { font-size: 20px !important; line-height: 1.25 !important; }

/* widget areas and styled containers */
[class*="st-key-pad"] { padding: 22px 40px 0 40px; max-width: 1240px; box-sizing: border-box; }
[class*="st-key-card"] { border-radius: 16px; padding: 18px 20px !important; box-shadow: 0 2px 10px rgba(31,77,43,0.07); }
[class*="st-key-card"] div[data-testid="stVerticalBlock"] { gap: 10px !important; }
[class*="st-key-card-white"] { background: radial-gradient(ellipse 420px 200px at 88% 10%, rgba(242,167,184,0.26), rgba(242,167,184,0) 70%), #FFFFFF; border: 1px solid #F2C4D1; }
[class*="st-key-card-filter"] { background: #FFFFFF; }
[class*="st-key-card-filter"] { border-top: 4px solid #F2C14E; }
[class*="st-key-card-rose"] { background: radial-gradient(ellipse 420px 200px at 88% 12%, rgba(242,167,184,0.30), rgba(242,167,184,0) 70%), #FFFFFF; border: 1px solid #F2C4D1; }
[class*="st-key-card-cream"] { background: #FBF3DC; border: 1px solid #EBD9A6; }
[class*="st-key-card-green"] { background: #DDE8D8; }
[class*="st-key-card-budget"] { background: #FFFFFF; border-top: 4px solid #F2C14E; }
[data-testid="stTabs"] button p { font-size: 14px; font-weight: 600; }
[data-baseweb="select"] > div, [data-testid="stNumberInputContainer"] { background: #FFFFFF; border-radius: 8px; }
</style>
"""


def html(markup: str):
    """Render a block of our own HTML. Markdown treats indented/blank lines specially, so flatten it first."""
    st.markdown(" ".join(line.strip() for line in markup.splitlines()), unsafe_allow_html=True)


def sidebar(active: str):
    """Small logo, grouped page links, our range, and API / GitHub links pinned at the bottom."""
    logo = (ASSETS / "logo_sidebar.svg").read_text(encoding="utf-8").replace('width="168" height="168"', 'width="58" height="58"')
    products = (ASSETS / "products.html").read_text(encoding="utf-8")
    barley = (ASSETS / "barley.svg").read_text(encoding="utf-8")
    nav = ""
    for group, items in GROUPS:
        nav += f'<div class="bl-group">{group}</div>'
        nav += "".join(f'<a href="/{path}" target="_self" class="{"on" if pid == active else ""}">{label}</a>' for pid, label, path in items)
    with st.sidebar:
        html(f"""
<div class="bl-side">
<div style="display:flex;align-items:center;gap:10px;padding:0 4px 6px">{logo}
<div><div style="{BALOO};font-size:22px;font-weight:800;color:#1F4D2B;line-height:1">Brightleaf</div>
<div style="font-size:11.5px;color:#5C4A1A;line-height:1.3">Marketing mix &amp; budget planner</div></div></div>
<nav class="bl-nav" style="display:flex;flex-direction:column;gap:1px">{nav}</nav>
<div style="flex:1 1 0;min-height:60px;display:flex;justify-content:center;align-items:center;overflow:hidden;padding:6px 0">
<div style="height:100%;max-height:230px;display:flex">{barley}</div></div>
<div style="padding-top:6px">
<div style="width:118px;margin:0 auto 6px">{products}</div>
<div style="border-top:1px solid rgba(138,106,31,0.25);padding-top:8px;display:flex;flex-direction:column;gap:2px;font-size:13px">
<span style="padding:0 12px;color:#2E6B3A;font-weight:600">● Model live · data to Dec 2024</span>
<a href="{API_DOCS}" target="_blank" style="padding:4px 12px;font-weight:600">API docs ↗</a>
<a href="{GITHUB}" target="_blank" style="padding:4px 12px;font-weight:600">GitHub code ↗</a>
</div></div></div>""")


def header(title: str, subtitle: str):
    """Dark-green band at the top of each page."""
    html(f"""<header style="background:#1F4D2B;padding:20px 40px 22px;display:flex;flex-direction:column;gap:4px">
<h1 style="margin:0;padding:0;{BALOO};font-weight:800;line-height:1.1;color:#FBFAF4">{title}</h1>
<p style="margin:0;font-size:15px;color:#DDE8D8">{subtitle}</p></header>""")


def kpi(colour, label, value, sub, source=""):
    """White KPI card with a coloured top border; `source` is 'from our data' or 'model estimate'."""
    tag = f'<span style="font-size:11px;color:#8A7A4A;font-style:italic">{source}</span>' if source else ""
    return f"""<div style="background:#FFFFFF;border-top:4px solid {colour};border-radius:14px;padding:14px 16px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:3px;min-width:0">
<div style="display:flex;justify-content:space-between;gap:6px"><span style="font-size:13px;color:#4A5A4C">{label}</span>{tag}</div>
<span style="{BALOO};font-size:26px;font-weight:800;color:#1F4D2B;line-height:1.1">{value}</span>
<span style="font-size:12.5px;color:#4A5A4C">{sub}</span></div>"""


def kpi_row(cards, min_width=190):
    html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax({min_width}px,1fr));gap:12px">{"".join(cards)}</div>')


def title(text, colour="#1F4D2B", sub=""):
    """Card headline that states the finding, with an optional one-line caption."""
    cap = f'<div style="font-size:14px;line-height:1.45;color:#3F4A41">{sub}</div>' if sub else ""
    html(f'<div style="display:flex;flex-direction:column;gap:4px;padding-bottom:6px"><h2 style="margin:0;padding:0;{BALOO};font-weight:700;color:{colour}">{text}</h2>{cap}</div>')


def summary(points, closing=""):
    """Dark-green 'What this page tells us' card; points are (bold lead, rest) pairs written from live numbers."""
    items = "".join(f"<li><b>{a}</b> {b}</li>" for a, b in points)
    end = f'<p style="margin:0;font-size:14px;color:#E9E4CF">{closing}</p>' if closing else ""
    html(f"""<section style="background:#1F4D2B;border-radius:16px;padding:20px 22px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:10px">
<h2 style="margin:0;padding:0;{BALOO};color:#F2C14E">What this page tells us</h2>
<ol style="margin:0;padding-left:22px;display:flex;flex-direction:column;gap:8px;font-size:15px;line-height:1.45;color:#FBFAF4">{items}</ol>{end}</section>""")


def alert(level, text):
    """Traffic-light chip in our colours: 'good' (green), 'watch' (gold), 'act' (rose)."""
    bg, fg, dot = {"good": ("#E3EFE0", "#1F4D2B", "#4FAE5C"), "watch": ("#FBF0D2", "#6B5520", "#E0A526"),
                   "act": ("#FBE6EC", "#8E2E4D", "#C2557A")}[level]
    return f'<div style="display:flex;gap:10px;align-items:flex-start;background:{bg};color:{fg};border-radius:10px;padding:10px 12px;font-size:14px;line-height:1.4"><span style="color:{dot};font-size:16px;line-height:1.2">●</span><span>{text}</span></div>'


def next_link(href, label):
    html(f'<div style="padding:18px 40px 40px"><a href="{href}" target="_self" style="display:inline-flex;align-items:center;min-height:44px;padding:0 20px;border-radius:12px;background:#1F4D2B;color:#FBFAF4;font-weight:600;text-decoration:none">{label} →</a></div>')


def mockup(name: str):
    """Static part of a page taken from the finished mockup (assets/pages/<name>.html)."""
    html((ASSETS / "pages" / f"{name}.html").read_text(encoding="utf-8"))


def plotly_style(fig, height=300, legend_top=True):
    """Same chart look everywhere: transparent background, Inter, light grid."""
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30 if legend_top else 10, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter", size=12, color="#3F4A41"),
                      legend=dict(orientation="h", y=1.12, x=0) if legend_top else dict(orientation="h", y=-0.2))
    fig.update_yaxes(gridcolor="#ECE6D6", zeroline=False)
    fig.update_xaxes(showgrid=False)
    return fig


def setup(active: str):
    """Call once at the top of every page."""
    html(CSS)
    sidebar(active)
