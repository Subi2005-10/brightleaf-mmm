"""Where the pages get their numbers: the live API if API_URL is set, otherwise the model files directly."""
import os
import sys
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
API_URL = os.getenv("API_URL", "").rstrip("/")
LABELS = {"tv": "TV", "youtube": "YouTube", "meta": "Meta", "retail_media": "Retail media", "influencer": "Influencer"}
COLORS = {"tv": "#2F5F8A", "youtube": "#E07B2E", "meta": "#3E9A6B", "retail_media": "#C2557A", "influencer": "#7C6BB0"}


@st.cache_resource
def _local_api():
    sys.path.insert(0, str(ROOT))
    from app import api
    return api


@st.cache_data(show_spinner=False)
def optimise(budget=None, bound=0.30):
    """Best split for a budget (None = today's)."""
    if API_URL:
        r = requests.post(f"{API_URL}/optimise", json={"total_budget": budget, "bound": bound}, timeout=120)
        r.raise_for_status()
        return r.json()
    api = _local_api()
    return api.optimise(api.OptimiseRequest(total_budget=budget, bound=bound))


@st.cache_data(show_spinner=False)
def roi():
    """ROI per channel over 2022-24 (₹ back per ₹1, with 90% range)."""
    if API_URL:
        return requests.get(f"{API_URL}/channels/roi", timeout=120).json()
    return _local_api().channel_roi()


@st.cache_data(show_spinner=False)
def sales_breakdown():
    """3-year sales split into base demand, events & promos, and each ad channel (₹ cr)."""
    d = pd.read_csv(ROOT / "models/app_decomposition_weekly.csv").drop(columns=["week_start", "is_holdout"]).sum()
    out = {"base": d["base demand"] + d["seasonality"],
           "events": d["distribution & competitor"] + d["festivals & IPL"] + d["promotions"] + d["e-com sale weeks"]}
    out.update({c: d[c] for c in LABELS})
    return out


@st.cache_data(show_spinner=False)
def holdout_check():
    """Error on the 13 weeks the model never saw, and how many fell inside its 90% range."""
    f = pd.read_csv(ROOT / "models/app_fit_weekly.csv")
    h = f[f.is_holdout == 1]
    mape = ((h.actual - h.predicted).abs() / h.actual).mean() * 100
    inside = int(((h.actual >= h.lo90) & (h.actual <= h.hi90)).sum())
    return mape, inside, len(h)


@st.cache_data(show_spinner=False)
def lift_tests_matched():
    """How many lift tests contain the model's ROI inside the test's 90% range."""
    lt = pd.read_csv(ROOT / "data/synthetic_data/lift_tests.csv")
    r = {x["channel"]: x["roi"] for x in roi()}
    hits = sum(lo <= r[c] <= hi for c, lo, hi in zip(lt.channel, lt.ci90_low, lt.ci90_high))
    return hits, len(lt)


@st.cache_data(show_spinner=False)
def yearly_sales():
    """Total sales and quick-commerce share by year."""
    w = pd.read_csv(ROOT / "data/processed_data/brightleaf_mmm_weekly.csv", parse_dates=["week_start"])
    g = w.groupby(w.week_start.dt.year)[["sales_value_cr", "sales_quick_commerce_cr"]].sum()
    g["qc_share"] = g.sales_quick_commerce_cr / g.sales_value_cr * 100
    return g


@st.cache_data(show_spinner=False)
def curves(points=41, max_multiple=2.0):
    """Each channel's sales as its spend goes from 0 to 2x today (with 90% range)."""
    if API_URL:
        return requests.get(f"{API_URL}/channels/response-curves", params={"points": points, "max_multiple": max_multiple}, timeout=120).json()
    return _local_api().response_curves(points=points, max_multiple=max_multiple)
