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


# ---------- weekly data shared by Home and the Data explorer ----------
FESTIVALS = {"Diwali": "fest_diwali", "Pre-Diwali": "fest_pre_diwali", "Dussehra / Navratri": "fest_dussehra_navratri",
             "Holi": "fest_holi", "Eid": "fest_eid", "Raksha Bandhan": "fest_raksha_bandhan", "Onam": "fest_onam",
             "Pongal": "fest_pongal", "Ganesh Chaturthi": "fest_ganesh", "Christmas / New Year": "fest_christmas_ny"}
SHOPS = {"All shops": "sales_value_cr", "Kirana": "sales_kirana_cr", "Modern trade": "sales_modern_trade_cr",
         "Quick commerce": "sales_quick_commerce_cr"}
SPEND = {c: f"{c}_spend_cr" for c in LABELS}
YEARS = ["2022", "2023", "2024", "All 3 years"]
PARTS = ["Whole year", "Jan–Mar", "Apr–Jun", "Jul–Sep", "Oct–Dec", "Festive season"]


@st.cache_data(show_spinner=False)
def weekly():
    """Weekly dataset plus the model's weekly sales breakdown and handy flags."""
    w = pd.read_csv(ROOT / "data/processed_data/brightleaf_mmm_weekly.csv", parse_dates=["week_start"])
    d = pd.read_csv(ROOT / "models/app_decomposition_weekly.csv", parse_dates=["week_start"])
    for c in LABELS:
        w[f"{c}_sales_cr"] = d[c].values                  # sales the model credits to each channel
    w["ad_sales_cr"] = d[list(LABELS)].sum(axis=1).values
    w["ad_spend_cr"] = w[list(SPEND.values())].sum(axis=1)
    w["festival"] = w[list(FESTIVALS.values())].max(axis=1) > 0
    w["promo"] = w.instore_promo_spend_cr > 0
    w["normal"] = ~(w.festival | (w.ipl_season > 0) | (w.ecom_sale_event > 0) | w.promo)
    w["year"] = w.week_start.dt.year
    w["month"] = w.week_start.dt.month
    return w


def period_mask(w, year, part):
    """Weeks for a year (or all 3) and a part of the year. Returns (mask, label for sentences)."""
    y, m = w.week_start.dt.year, w.week_start.dt.month
    ym = pd.Series(True, index=w.index) if year == "All 3 years" else (y == int(year))
    q = {"Jan–Mar": [1, 2, 3], "Apr–Jun": [4, 5, 6], "Jul–Sep": [7, 8, 9], "Oct–Dec": [10, 11, 12]}
    if part in q:
        pm = m.isin(q[part])
    elif part == "Festive season":                       # Dussehra/Navratri through Diwali, each year
        pm = pd.Series(False, index=w.index)
        for yr in y.unique():
            in_yr = y == yr
            start = w.loc[in_yr & (w.fest_dussehra_navratri > 0), "week_start"].min()
            end = w.loc[in_yr & (w.fest_diwali > 0), "week_start"].max()
            pm |= in_yr & (w.week_start >= start) & (w.week_start <= end)
    else:
        pm = pd.Series(True, index=w.index)
    yl = "2022–24" if year == "All 3 years" else year
    label = yl if part == "Whole year" else (f"the festive season of {yl}" if part == "Festive season" else f"{part} {yl}")
    return ym & pm, label


def same_part_year_before(w, year, part):
    """Mask for the same part of the previous year (None when not available)."""
    if year in ("All 3 years", "2022"):
        return None
    return period_mask(w, str(int(year) - 1), part)[0]


@st.cache_data(show_spinner=False)
def tracker_demo():
    """Demo 'actuals': the 13 weeks the model never saw, with its forecast and 90% range."""
    f = pd.read_csv(ROOT / "models/app_fit_weekly.csv", parse_dates=["week_start"])
    h = f[f.is_holdout == 1].copy().reset_index(drop=True)
    w = weekly().set_index("week_start")
    h["ad_spend_cr"] = h.week_start.map(w.ad_spend_cr)
    return h[["week_start", "actual", "predicted", "lo90", "hi90", "ad_spend_cr"]]


def tracker_status(t):
    """On track / Watch / Off track from weekly actual vs forecast."""
    gap = (t.actual / t.predicted - 1) * 100
    outside = (t.actual < t.lo90) | (t.actual > t.hi90)
    below_run = (gap < -5).astype(int).groupby((gap >= -5).cumsum()).cumsum().max()
    total_gap = (t.actual.sum() / t.predicted.sum() - 1) * 100
    if below_run >= 3 or abs(total_gap) > 10:
        return "act", "Off track", total_gap
    if abs(total_gap) > 5 or outside.sum() >= 2:
        return "watch", "Watch", total_gap
    return "good", "On track", total_gap
