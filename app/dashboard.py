"""Brightleaf MMM scenario-planning dashboard.

Run locally:  streamlit run app/dashboard.py
Uses the live API when API_URL is set (e.g. on Render); otherwise runs the optimiser directly.
"""
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
API_URL = os.getenv("API_URL", "").rstrip("/")
COLORS = {"tv": "#4C72B0", "youtube": "#DD8452", "meta": "#55A868", "retail_media": "#C44E52", "influencer": "#8172B3"}
LABELS = {"tv": "TV", "youtube": "YouTube", "meta": "Meta", "retail_media": "Retail media", "influencer": "Influencer"}

st.set_page_config(page_title="Brightleaf MMM", page_icon="📊", layout="wide")


# ---------- data access: API if configured, else local optimiser ----------
@st.cache_resource
def local_api():
    """Import the FastAPI app's functions directly (no HTTP) when no API_URL is set."""
    sys.path.insert(0, str(ROOT))
    from app import api
    return api


def get(path, **params):
    if API_URL:
        r = requests.get(f"{API_URL}{path}", params=params, timeout=120)
        r.raise_for_status()
        return r.json()
    api = local_api()
    return {"/plan/current": api.current_plan, "/channels/roi": api.channel_roi,
            "/channels/response-curves": lambda: api.response_curves(**params)}[path]()


@st.cache_data(show_spinner=False)
def load_static():
    return get("/plan/current"), get("/channels/roi"), get("/channels/response-curves", points=31, max_multiple=2.0)


@st.cache_data(show_spinner=False)
def run_optimiser(budget, bound):
    if API_URL:
        r = requests.post(f"{API_URL}/optimise", json={"total_budget": budget, "bound": bound}, timeout=120)
        if r.status_code != 200:
            raise ValueError(r.json().get("detail", r.text))
        return r.json()
    api = local_api()
    return api.optimise(api.OptimiseRequest(total_budget=budget, bound=bound))


# ---------- header and controls ----------
st.title("Brightleaf Foods: marketing mix and budget planner")
st.caption("Bayesian MMM on 156 weeks (Jan 2022 – Dec 2024), calibrated with 3 lift tests. "
           "All values in ₹ crore per year; ranges are 90% intervals. Data is semi-synthetic.")

with st.spinner("Loading model…" + (" (the free API may take ~1 minute to wake up)" if API_URL else "")):
    plan, roi, curves = load_static()
today = plan["total_budget_cr"]

with st.sidebar:
    st.header("Scenario")
    budget = st.number_input("Annual media budget (₹ cr)", min_value=10.0, max_value=1000.0, value=float(today), step=5.0,
                             help=f"Today's budget is ₹{today:.1f} cr. Any amount works; far from today is flagged.")
    bound_pct = st.slider("Max change per channel (±%)", 5, 60, 30, 5,
                          help="How far each channel may move from the current mix scaled to this budget.")
    st.caption(f"Today: ₹{today:.1f} cr media (plus ₹14.4 cr in-store promotion, not optimised).")
    st.caption("Mode: " + ("live API" if API_URL else "local model"))

try:
    with st.spinner("Optimising…"):
        res = run_optimiser(round(budget, 1), bound_pct / 100)
except Exception as e:  # noqa: BLE001
    st.error(f"Could not run the optimiser: {e}")
    st.stop()

ch = pd.DataFrame(res["channels"]).set_index("channel")

# ---------- KPI cards ----------
k1, k2, k3, k4 = st.columns(4)
k1.metric("Budget", f"₹{res['total_budget_cr']:.1f} cr", f"{(res['budget_vs_today'] - 1) * 100:+.0f}% vs today")
k2.metric("Media sales, current mix", f"₹{res['media_sales_current_mix_cr']:.1f} cr")
k3.metric("Media sales, recommended", f"₹{res['media_sales_recommended_cr']:.1f} cr",
          f"+₹{res['incremental_sales_cr']:.1f} cr")
k4.metric("Chance the new split wins", f"{res['prob_gain']:.0%}",
          f"90% range ₹{res['incremental_sales_cr_5']:.1f} to {res['incremental_sales_cr_95']:.1f} cr", delta_color="off")
if res["extrapolated"]:
    st.caption(f"ⓘ This budget is {res['budget_vs_today']:.1f}× the 2022–24 level, so results are directional.")

tab1, tab2, tab3, tab4 = st.tabs(["Budget split", "Channel ROI", "Response curves", "Contribution"])

# ---------- tab 1: recommended vs current ----------
with tab1:
    st.subheader("Recommended vs current split at the same budget")
    order = ch.sort_values("current_mix_cr").index
    fig = go.Figure()
    fig.add_bar(y=[LABELS[c] for c in order], x=ch.loc[order, "current_mix_cr"], name="Current mix",
                orientation="h", marker_color="#BBBBBB",
                hovertemplate="%{y}: ₹%{x:.1f} cr<extra>current mix</extra>")
    fig.add_bar(y=[LABELS[c] for c in order], x=ch.loc[order, "recommended_cr"], name="Recommended (channel colour)",
                orientation="h", marker_color=[COLORS[c] for c in order],
                text=[f"{v:+.0f}%" for v in ch.loc[order, "change_pct"]], textposition="outside",
                hovertemplate="%{y}: ₹%{x:.1f} cr<extra>recommended</extra>")
    fig.update_layout(barmode="group", height=420, xaxis_title="₹ crore per year", legend_orientation="h",
                      legend_y=1.1, margin=dict(l=10, r=40, t=30, b=10))
    st.plotly_chart(fig, width="stretch")
    show = ch.rename(index=LABELS, columns={"current_mix_cr": "Current mix (₹ cr)", "recommended_cr": "Recommended (₹ cr)",
                                            "change_pct": "Change %", "marginal_roi_after": "Next ₹1 returns (₹)"})
    st.dataframe(show.style.format("{:.2f}"), width="stretch")
    st.caption("Money moves from channels whose next ₹1 returns less to those whose next ₹1 returns more, "
               "until returns balance or a channel hits its limit.")

# ---------- tab 2: ROI ----------
with tab2:
    st.subheader("ROI and marginal ROI by channel, 2022–24")
    r = pd.DataFrame(roi).set_index("channel").sort_values("roi")
    fig = go.Figure()
    for col, lo, hi, name, sym in [("roi", "roi_5", "roi_95", "ROI (average)", "circle"),
                                   ("marginal_roi", "marginal_roi_5", "marginal_roi_95", "Marginal ROI (next ₹1)", "diamond")]:
        fig.add_scatter(x=r[col], y=[LABELS[c] for c in r.index], mode="markers", name=name,
                        marker=dict(size=12, symbol=sym, color=[COLORS[c] for c in r.index] if col == "roi" else "black"),
                        error_x=dict(type="data", symmetric=False, array=r[hi] - r[col], arrayminus=r[col] - r[lo]),
                        hovertemplate="%{y}: %{x:.2f}<extra>" + name + "</extra>")
    fig.add_vline(x=1, line_dash="dash", line_color="red", annotation_text="break-even")
    fig.update_layout(height=420, xaxis_title="₹ sales per ₹ spent", legend_orientation="h", legend_y=1.1,
                      margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("Retail media has the highest return; TV and influencer are close to break-even at the margin. "
               "ROI matches all 3 lift tests (YouTube, Meta, retail media).")

# ---------- tab 3: response curves ----------
with tab3:
    st.subheader("Response curves: annual sales created vs annual spend")
    pick = st.selectbox("Channel", [c["channel"] for c in curves], format_func=LABELS.get)
    c = next(x for x in curves if x["channel"] == pick)
    fig = go.Figure()
    fig.add_scatter(x=c["spend_cr"] + c["spend_cr"][::-1], y=c["sales_cr_95"] + c["sales_cr_5"][::-1], fill="toself",
                    fillcolor="rgba(120,120,120,0.15)", line=dict(width=0), name="90% band", hoverinfo="skip")
    fig.add_scatter(x=c["spend_cr"], y=c["sales_cr"], mode="lines", line=dict(color=COLORS[pick], width=3),
                    name="expected", hovertemplate="spend ₹%{x:.1f} cr → sales ₹%{y:.1f} cr<extra></extra>")
    fig.add_vline(x=c["current_spend_cr"], line_dash="dot", annotation_text="today")
    fig.add_vline(x=ch.loc[pick, "recommended_cr"], line_dash="dash", line_color=COLORS[pick],
                  annotation_text="recommended", annotation_position="bottom right")
    fig.update_layout(height=420, xaxis_title="annual spend (₹ cr)", yaxis_title="sales created (₹ cr)",
                      legend_orientation="h", legend_y=1.1, margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("The curve flattens as spend grows (saturation): each extra rupee adds less than the one before.")

# ---------- tab 4: contribution ----------
with tab4:
    st.subheader("Sales created by each channel, 2022–24")
    r = pd.DataFrame(roi).set_index("channel").sort_values("sales_created_cr_3yr")
    fig = go.Figure(go.Bar(x=r["sales_created_cr_3yr"], y=[LABELS[c] for c in r.index], orientation="h",
                           marker_color=[COLORS[c] for c in r.index],
                           text=[f"₹{v:.0f} cr from ₹{s:.0f} cr spend" for v, s in zip(r["sales_created_cr_3yr"], r["spend_cr_3yr"])],
                           textposition="outside", hovertemplate="%{y}: ₹%{x:.1f} cr<extra></extra>"))
    fig.update_layout(height=380, xaxis_title="sales created over 3 years (₹ cr)", margin=dict(l=10, r=120, t=10, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Media created ₹{r['sales_created_cr_3yr'].sum():.0f} cr of sales from ₹{r['spend_cr_3yr'].sum():.0f} cr "
               "of spend over 3 years; the rest of sales comes from base demand, seasonality, festivals, price and promotions.")

st.divider()
st.caption("Brightleaf MMM · PyMC-Marketing Bayesian model · optimiser keeps weekly flighting and compares against the "
           "current mix scaled to the same budget.")
