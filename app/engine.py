"""Planning engine for any period (year, half, quarter, month, festival season) and any channel split.

It reuses the model maths in src/optimizer.py. The plan year is 2024's 52 weeks: a plan for a period changes
spend only in that period's weeks (keeping each channel's weekly pattern) and counts the sales those weeks
create, including the carry-over in the weeks just after.
"""
import sys

import numpy as np
import pandas as pd
import streamlit as st
from scipy.optimize import minimize

from app.data import ROOT

sys.path.insert(0, str(ROOT / "src"))
import optimizer as opt  # noqa: E402

CH = opt.CHANNELS
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PERIOD_TYPES = ["Full year", "Half year", "Quarter", "Month", "Festival season"]
CHOICES = {"Full year": ["Whole year"], "Half year": ["Jan–Jun", "Jul–Dec"], "Quarter": ["Jan–Mar", "Apr–Jun", "Jul–Sep", "Oct–Dec"],
           "Month": MONTHS, "Festival season": ["Dussehra → Diwali", "Holi", "IPL season", "Christmas / New Year"]}


@st.cache_resource(show_spinner=False)
def model():
    return opt.load_model()


@st.cache_data(show_spinner=False)
def plan_weeks():
    """The 52 plan-year weeks (2024) with month and festival flags."""
    w = pd.read_csv(ROOT / "data/processed_data/brightleaf_mmm_weekly.csv", parse_dates=["week_start"]).tail(opt.PLAN_WEEKS).reset_index(drop=True)
    return w


def weeks_for(ptype, choice):
    """Indices (0-51) of the plan-year weeks in a period."""
    w = plan_weeks()
    m = w.week_start.dt.month
    if ptype == "Full year":
        mask = pd.Series(True, index=w.index)
    elif ptype == "Half year":
        mask = m <= 6 if choice == "Jan–Jun" else m >= 7
    elif ptype == "Quarter":
        q = CHOICES["Quarter"].index(choice)
        mask = m.between(3 * q + 1, 3 * q + 3)
    elif ptype == "Month":
        mask = m == MONTHS.index(choice) + 1
    else:
        if choice == "Dussehra → Diwali":
            start = w.loc[w.fest_dussehra_navratri > 0, "week_start"].min()
            end = w.loc[w.fest_diwali > 0, "week_start"].max()
            mask = (w.week_start >= start - pd.Timedelta(weeks=2)) & (w.week_start <= end)   # 2 weeks of build-up
        elif choice == "Holi":
            hw = w.loc[w.fest_holi > 0, "week_start"].min()
            mask = (w.week_start >= hw - pd.Timedelta(weeks=3)) & (w.week_start <= hw)
        elif choice == "IPL season":
            mask = w.ipl_season > 0
        else:
            mask = w.fest_christmas_ny > 0
    return np.flatnonzero(mask.values)


def today_split(idx):
    """₹ cr each channel spent in these weeks in 2024 (today's split)."""
    return model()["spend"][-opt.PLAN_WEEKS:][idx].sum(0)


def _sales(alloc, idx, draws=slice(None)):
    """Sales (channel, samples) created in the period + 8 weeks of carry-over, for a ₹ cr split over the period."""
    m = model()
    base_spend = m["spend"]
    n = len(base_spend)
    start = n - opt.PLAN_WEEKS
    cols = idx + start
    window = np.arange(cols.min(), min(cols.max() + m["l_max"] + 1, n))
    out = []
    for i in range(len(CH)):
        s = base_spend[:, i].copy()
        pattern = s[cols]
        pattern = pattern / pattern.sum() if pattern.sum() > 0 else np.full(len(cols), 1 / len(cols))
        s[cols] = alloc[i] * pattern
        out.append(opt.channel_sales(m, i, s, draws)[window].sum(0))
    return np.array(out)


@st.cache_data(show_spinner=False)
def evaluate(alloc, idx_key):
    """Full-posterior sales for a split: (channel, samples).
    For part of a year, sales that earlier weeks' ads carry into the period are removed, so the figure is only
    what this period's spend creates. The full year keeps the optimiser's own definition (same as Home)."""
    idx = np.array(idx_key)
    out = _sales(np.array(alloc, dtype=float), idx)
    if len(idx) < opt.PLAN_WEEKS:
        out = out - _sales(np.zeros(len(CH)), idx)
    return out


@st.cache_data(show_spinner=False)
def recommend(total, idx_key, bound=0.30):
    """Best split of `total` ₹ cr over the period, each channel within ±bound of today's mix scaled to the budget."""
    idx = np.array(idx_key)
    anchor = today_split(idx)
    anchor = anchor / anchor.sum() * total
    rng = np.random.default_rng(42)
    sub = rng.choice(model()["alpha"].shape[1], size=400, replace=False)
    ref = _sales(anchor, idx, sub).sum(0).mean()
    obj = lambda r: -_sales(anchor * r, idx, sub).sum(0).mean() / ref
    cons = {"type": "eq", "fun": lambda r: (r * anchor).sum() / total - 1}
    res = minimize(obj, np.ones(len(CH)), method="SLSQP", bounds=[(1 - bound, 1 + bound)] * len(CH), constraints=cons,
                   options={"ftol": 1e-9, "eps": 1e-6, "maxiter": 200})
    return tuple(float(v) for v in anchor * res.x), tuple(float(v) for v in anchor)


@st.cache_resource(show_spinner=False)
def saved_plans():
    """Last plan saved on the Budget planner. Page links reload the app, so the plan is kept here as well as in the session."""
    return {}
