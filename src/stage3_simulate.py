"""
Stage 3 - Synthetic brand data (Objective 2: data that is not publicly available).

Brand-private data (sales, media spend & exposure, selling price, distribution, competitor activity)
is simulated ON TOP OF the real weekly calendar from Stage 2, from KNOWN ground-truth parameters.
Real festivals, IPL, sale events and CPI therefore drive the timing of the simulated sales.

Run:  python src/stage3_simulate.py        (seed fixed -> identical output every run)

Outputs (data/synthetic_data/)
  brand_weekly.csv                    simulated brand data, 156 weeks (joined to the calendar in Stage 4)
  lift_tests.csv                      simulated geo-holdout lift-test results
  answer_keys/ground_truth.json       true carry-over, saturation and ROI per channel
  answer_keys/truth_decomposition.csv true weekly contribution of every driver
  answer_keys/promo_calendar_truth.csv true promo weeks, discount depth and regular price
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from config import N_WEEKS, REAL, SEED, START, SYNTH
from real_sources import IPL_SEASONS as IPL

L_MAX = 8             # max carry-over length in weeks
rng = np.random.default_rng(SEED)
weeks = pd.date_range(START, periods=N_WEEKS, freq="W-MON")
t = np.arange(N_WEEKS)
years = weeks.year.values

# ----------------------------------------------------------------------------------------------
# 1. REAL weekly calendar from Stage 2
# ----------------------------------------------------------------------------------------------
cal = pd.read_csv(REAL / "calendar_weekly.csv", parse_dates=["week_start"])
assert len(cal) == N_WEEKS and (cal.week_start.values == weeks.values).all(), "run Stage 2 first"
events = pd.read_csv(REAL / "dim_event.csv", parse_dates=["start_date"])


def event_dates(key: str) -> list[pd.Timestamp]:
    return list(events.loc[events.event_key == key, "start_date"])


def week_flag(dates, lead_weeks: int = 0) -> np.ndarray:
    """1 if the week (Mon-Sun) contains the date; lead_weeks>0 flags the weeks *before* it instead."""
    f = np.zeros(N_WEEKS, dtype=int)
    for d in dates:
        d = pd.Timestamp(d)
        for i, w in enumerate(weeks):
            if lead_weeks == 0 and w <= d < w + pd.Timedelta(days=7):
                f[i] = 1
            elif lead_weeks > 0 and w + pd.Timedelta(days=7) <= d < w + pd.Timedelta(days=7 * (lead_weeks + 1)):
                f[i] = 1
    return f

# ----------------------------------------------------------------------------------------------
# 2. SIMULATED media spend (₹ crore). Annual plan ≈ ₹120 cr incl. in-store promotions.
# ----------------------------------------------------------------------------------------------
ANNUAL = {"tv": 48.0, "youtube": 18.0, "meta": 18.0, "retail_media": 14.4, "influencer": 7.2}
ANNUAL_PROMO = 14.4
CHANNELS = list(ANNUAL)

diwali_window = np.clip(cal.fest_diwali + cal.fest_pre_diwali + week_flag(event_dates("diwali"), lead_weeks=4), 0, 1).values


def ar1(n, phi, sd):
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = phi * x[i - 1] + rng.normal(0, sd)
    return x


def scale_to_annual(raw: np.ndarray, annual: float) -> np.ndarray:
    out = raw.copy().astype(float)
    for y in np.unique(years):
        m = years == y
        out[m] = raw[m] / raw[m].sum() * annual
    return out


# TV: flighted bursts around Holi, IPL, Raksha Bandhan/Independence Day, Diwali + one random flight per year
tv_on = np.zeros(N_WEEKS)
for y in [2022, 2023, 2024]:
    holi = [d for d in event_dates("holi") if d.year == y][0]
    dwl = [d for d in event_dates("diwali") if d.year == y][0]
    ipl_s = pd.Timestamp([s for s, _ in IPL if s.startswith(str(y))][0])
    rak = [d for d in event_dates("raksha_bandhan") if d.year == y][0]
    rand_start = pd.Timestamp(f"{y}-06-01") + pd.Timedelta(weeks=int(rng.integers(0, 4)))
    for start, length, w in [(holi - pd.Timedelta(weeks=2), 3, 1.0), (ipl_s, 6, 1.1),
                             (rak - pd.Timedelta(weeks=1), 3, 0.9), (dwl - pd.Timedelta(weeks=5), 6, 1.6),
                             (rand_start, 3, 0.8)]:
        m = (weeks >= start - pd.Timedelta(days=6)) & (weeks < start + pd.Timedelta(weeks=length))
        tv_on[m] = np.maximum(tv_on[m], w)
tv_raw = np.where(tv_on > 0, tv_on * (1 + rng.normal(0, 0.12, N_WEEKS)), 0.04)

yt_raw = np.exp(0.0 + 0.45 * diwali_window + 0.25 * cal.ipl_season.values + 0.25 * (tv_on > 0) + ar1(N_WEEKS, 0.6, 0.15))
meta_raw = np.exp(0.15 * diwali_window + 0.1 * cal.fest_holi.values + ar1(N_WEEKS, 0.85, 0.12) + rng.normal(0, 0.08, N_WEEKS))
retail_raw = np.exp(np.log(0.6 + 0.5 * t / N_WEEKS) + 1.1 * cal.ecom_sale_event.values + ar1(N_WEEKS, 0.5, 0.15))
infl_raw = np.zeros(N_WEEKS)
for y in [2022, 2023, 2024]:
    idx = np.where(years == y)[0]
    for s in rng.choice(idx[:-2], size=5, replace=False):
        infl_raw[s:s + 2] += 1 + rng.normal(0, 0.15)
infl_raw = np.where(infl_raw > 0, infl_raw, 0.0)

spend = pd.DataFrame({
    "tv": scale_to_annual(tv_raw, ANNUAL["tv"]),
    "youtube": scale_to_annual(yt_raw, ANNUAL["youtube"]),
    "meta": scale_to_annual(meta_raw, ANNUAL["meta"]),
    "retail_media": scale_to_annual(retail_raw, ANNUAL["retail_media"]),
    "influencer": scale_to_annual(infl_raw, ANNUAL["influencer"]),
})

# ----------------------------------------------------------------------------------------------
# 3. Ground-truth media transformation parameters
# ----------------------------------------------------------------------------------------------
TRUTH = {  # decay = geometric adstock rate, K = half-saturation (relative to mean adstocked spend), s = Hill slope
    "tv":           {"decay": 0.70, "K": 0.55, "s": 1.3, "roi": 1.6},
    "youtube":      {"decay": 0.45, "K": 1.00, "s": 1.1, "roi": 2.2},
    "meta":         {"decay": 0.30, "K": 1.10, "s": 1.0, "roi": 2.6},
    "retail_media": {"decay": 0.15, "K": 2.20, "s": 1.0, "roi": 3.4},
    "influencer":   {"decay": 0.40, "K": 0.80, "s": 1.2, "roi": 1.3},
}


def geometric_adstock(x: np.ndarray, decay: float, burn_in: float) -> np.ndarray:
    w = decay ** np.arange(L_MAX)
    w = w / w.sum()
    padded = np.concatenate([np.full(L_MAX - 1, burn_in), x])
    return np.array([np.dot(w, padded[i:i + L_MAX][::-1]) for i in range(len(x))])


def hill(z: np.ndarray, K: float, s: float) -> np.ndarray:
    return z ** s / (z ** s + K ** s)


SCALE, BETA = {}, {}
for c in CHANNELS:
    p = TRUTH[c]
    ad = geometric_adstock(spend[c].values, p["decay"], spend[c].mean())
    SCALE[c] = ad.mean()
    h = hill(ad / SCALE[c], p["K"], p["s"])
    BETA[c] = p["roi"] * spend[c].sum() / h.sum()  # calibrate so average ROI over 3 yrs == true ROI


def channel_contrib(c: str, x: np.ndarray) -> np.ndarray:
    p = TRUTH[c]
    ad = geometric_adstock(x, p["decay"], spend[c].mean())
    return BETA[c] * hill(ad / SCALE[c], p["K"], p["s"])


media_contrib = pd.DataFrame({c: channel_contrib(c, spend[c].values) for c in CHANNELS})

# ----------------------------------------------------------------------------------------------
# 4. SIMULATED controls
# ----------------------------------------------------------------------------------------------
price = np.full(N_WEEKS, 20.0)  # REGULAR (list) price per pack, ₹ - not published in the dataset
for d, pct in [("2022-05-02", 0.06), ("2023-01-02", 0.05), ("2024-02-05", 0.04)]:
    price[weeks >= pd.Timestamp(d)] *= 1 + pct
price = price * (1 + rng.normal(0, 0.004, N_WEEKS))

# --- Planned promotion calendar (trade-marketing plan, not random weekly draws) ---
# Realised depth = national average discount on selling price (diluted: not every store participates).
PROMO_PLAN = [  # (calendar column, promo type, min depth, max depth)
    ("fest_diwali", "diwali_gift_pack", 0.14, 0.18),
    ("fest_pre_diwali", "pre_diwali_scheme", 0.10, 0.14),
    ("fest_holi", "holi_scheme", 0.09, 0.12),
    ("fest_raksha_bandhan", "rakhi_combo", 0.08, 0.10),
    ("fest_christmas_ny", "year_end_offer", 0.09, 0.12),
]
promo_type = np.array([""] * N_WEEKS, dtype=object)
promo_depth = np.zeros(N_WEEKS)
for col, ptype, lo, hi in PROMO_PLAN:
    for i in np.where(cal[col].values == 1)[0]:
        if promo_depth[i] == 0:
            promo_depth[i], promo_type[i] = rng.uniform(lo, hi), ptype
# Marketplace sale events: discount in the first week of each event (modern trade + quick commerce join in)
ecom = cal.ecom_sale_event.values
for i in np.where((ecom == 1) & (np.concatenate([[0], ecom[:-1]]) == 0))[0]:
    if promo_depth[i] == 0:
        promo_depth[i], promo_type[i] = rng.uniform(0.07, 0.10), "ecom_sale_discount"
# Monthly consumer scheme: planned for every 3rd month that has no other promo, in its first week
month_key = weeks.to_period("M")
eligible = [m for m in month_key.unique() if promo_depth[np.where(month_key == m)[0]].sum() == 0]
for m in eligible[::3]:
    i = np.where(month_key == m)[0][0]
    promo_depth[i], promo_type[i] = rng.uniform(0.05, 0.08), "monthly_scheme"
promo_flag = (promo_depth > 0).astype(int)

# Average SELLING price actually observed (scanner / retail audit): regular price x (1 - discount) + noise
selling_price = price * (1 - promo_depth) * (1 + rng.normal(0, 0.005, N_WEEKS))

distribution = 62 + 14 / (1 + np.exp(-(t - 70) / 22)) + rng.normal(0, 0.4, N_WEEKS)
comp_index = np.clip(45 + 8 * cal.ipl_season.values + 6 * diwali_window + ar1(N_WEEKS, 0.7, 3.0), 5, 100)
for s in rng.choice(N_WEEKS - 3, size=10, replace=False):   # competitor campaign bursts
    comp_index[s:s + 3] = np.clip(comp_index[s:s + 3] + 22, 0, 100)
comp_price_index = 100 * (1 + 0.035 * t / 52) * (1 + rng.normal(0, 0.01, N_WEEKS))

# ----------------------------------------------------------------------------------------------
# 5. Baseline sales (₹ crore) = multiplicative drivers; total = baseline + media + noise
# ----------------------------------------------------------------------------------------------
B0 = 22.0
FEST_UPLIFT = {"fest_diwali": 0.20, "fest_pre_diwali": 0.10, "fest_dussehra_navratri": 0.05, "fest_holi": 0.06,
               "fest_eid": 0.05, "fest_raksha_bandhan": 0.05, "fest_onam": 0.03, "fest_pongal": 0.03,
               "fest_ganesh": 0.03, "fest_christmas_ny": 0.04, "ipl_season": 0.05}
doy = weeks.dayofyear.values
comp = {
    "trend": 1 + 0.06 * t / 52,
    "seasonality": (1 + 0.04 * np.sin(2 * np.pi * (doy - 60) / 365.25) + 0.015 * np.cos(4 * np.pi * doy / 365.25))
                   * (1 + 0.04 * cal.season_summer.values - 0.03 * cal.season_monsoon.values),
    "festivals": np.prod([1 + u * cal[k].values for k, u in FEST_UPLIFT.items()], axis=0),
    "price": (price / 20.0) ** -1.2,
    "promotion": (1 + 1.2 * promo_depth) * (1 - 0.3 * np.concatenate([[0], promo_depth[:-1]])),
    "distribution": (distribution / 70.0) ** 0.9,
    "competitor": (1 - 0.0025 * (comp_index - 50)) * (comp_price_index / 100) ** 0.4,
    "macro_cpi": np.exp(-0.012 * (cal.cpi_yoy_pct.values - 5.5)),
}
baseline = B0 * np.prod(list(comp.values()), axis=0)
noise_mult = 1 + rng.normal(0, 0.025, N_WEEKS)
sales = (baseline + media_contrib.sum(axis=1).values) * noise_mult

# in-store promotion trade spend (a control, not a media channel)
promo_spend = scale_to_annual(promo_depth * baseline * 0.5 + 1e-6, ANNUAL_PROMO)

# Sales by route-to-market
qc = 0.10 + 0.08 * t / N_WEEKS + 0.04 * cal.ecom_sale_event.values
mt = 0.28 - 0.01 * t / N_WEEKS + rng.normal(0, 0.004, N_WEEKS)
kir = 1 - qc - mt

# ----------------------------------------------------------------------------------------------
# 6. Impressions (spend / cost-per-unit with seasonal media inflation + noise)
# ----------------------------------------------------------------------------------------------
peak = 1 + 0.3 * diwali_window + 0.15 * cal.ipl_season.values


def exposure(spend_cr, unit_cost_inr, per, noise=0.08, extra=1.0):
    cost = unit_cost_inr * peak * extra * (1 + rng.normal(0, noise, N_WEEKS))
    return spend_cr * 1e7 / cost * per


df = cal[["week_start"]].copy()
df["sales_value_cr"] = sales
df["units_sold_mn"] = sales * 1e7 / selling_price / 1e6
df["sales_kirana_cr"] = sales * kir
df["sales_modern_trade_cr"] = sales * mt
df["sales_quick_commerce_cr"] = sales * qc
for c in CHANNELS:
    df[f"{c}_spend_cr"] = spend[c].values
df["instore_promo_spend_cr"] = promo_spend
df["tv_grp"] = exposure(spend.tv.values, 1.2e5, 1)                               # ₹1.2 lakh per GRP
df["youtube_impr_mn"] = exposure(spend.youtube.values, 110, 1000) / 1e6          # CPM ₹110
df["meta_impr_mn"] = exposure(spend.meta.values, 85, 1000) / 1e6                 # CPM ₹85
df["retail_media_impr_mn"] = exposure(spend.retail_media.values, 180, 1000,
                                      extra=1 + 0.35 * cal.ecom_sale_event.values) / 1e6
df["influencer_views_mn"] = exposure(spend.influencer.values, 250, 1000, noise=0.2) / 1e6
df["avg_selling_price_inr"] = selling_price   # promo flag & depth are DERIVED from this in Stage 5
df["distribution_pct"] = distribution
df["competitor_index"] = comp_index
df["competitor_price_index"] = comp_price_index
num = df.select_dtypes("float").columns
df[num] = df[num].round(4)

# ----------------------------------------------------------------------------------------------
# 7. Ground truth, decomposition, lift tests
# ----------------------------------------------------------------------------------------------
def marginal_roi(c: str, bump: float = 0.01) -> float:
    base = channel_contrib(c, spend[c].values).sum()
    up = channel_contrib(c, spend[c].values * (1 + bump)).sum()
    return (up - base) / (spend[c].sum() * bump)


truth_out = {
    "description": "True parameters used to generate Brightleaf data. Use ONLY to validate model recovery.",
    "seed": SEED, "weeks": N_WEEKS, "period": [str(weeks[0].date()), str(weeks[-1].date())],
    "units": "₹ crore for sales and spend",
    "adstock": "geometric, normalised weights, l_max=8",
    "saturation": "Hill: z^s/(z^s+K^s), z = adstocked spend / mean adstocked spend",
    "channels": {c: {**TRUTH[c], "beta": round(BETA[c], 4), "scale_mean_adstock": round(SCALE[c], 4),
                     "total_spend_cr": round(spend[c].sum(), 2),
                     "total_contribution_cr": round(media_contrib[c].sum(), 2),
                     "marginal_roi": round(marginal_roi(c), 3)} for c in CHANNELS},
    "baseline": {"B0_cr_per_week": B0, "trend_growth_per_year": 0.06, "price_elasticity": -1.2,
                 "promo_uplift_per_unit_depth": 1.2, "post_promo_dip": 0.3, "distribution_elasticity": 0.9,
                 "competitor_index_effect_per_point": -0.0025, "competitor_price_elasticity": 0.4,
                 "cpi_effect_per_pp": -0.012, "festival_uplifts": FEST_UPLIFT, "noise_sd": 0.025},
    "shares": {"media_share_of_sales": round(media_contrib.values.sum() / sales.sum(), 4)},
}

decomp = pd.DataFrame({"week_start": weeks, "baseline_total_cr": baseline * noise_mult})
for c in CHANNELS:
    decomp[f"{c}_contribution_cr"] = media_contrib[c].values * noise_mult
for k, v in comp.items():
    decomp[f"mult_{k}"] = v
decomp["sales_value_cr"] = sales

lift_rows = []
for c, start, n_w in [("meta", "2023-06-05", 4), ("youtube", "2024-02-05", 4), ("retail_media", "2024-05-06", 4)]:
    m = (weeks >= pd.Timestamp(start)) & (weeks < pd.Timestamp(start) + pd.Timedelta(weeks=n_w))
    x_cf = spend[c].values.copy()
    x_cf[m] = 0
    d_sales = (channel_contrib(c, spend[c].values) - channel_contrib(c, x_cf)).sum()  # incl. carry-over after window
    d_spend = spend[c].values[m].sum()
    true_iroi = d_sales / d_spend
    se = 0.15 * true_iroi
    meas = true_iroi * (1 + rng.normal(0, 0.10))
    lift_rows.append({"test_id": f"LT-{len(lift_rows)+1:02d}", "channel": c, "design": "geo holdout (spend paused in 25% of regions), scaled to national",
                      "start_week": start, "weeks": n_w, "spend_withheld_cr": round(d_spend, 3),
                      "measured_iroi": round(meas, 3), "ci90_low": round(meas - 1.645 * se, 3),
                      "ci90_high": round(meas + 1.645 * se, 3), "true_iroi_hidden": round(true_iroi, 3)})
lift = pd.DataFrame(lift_rows)

# ----------------------------------------------------------------------------------------------
# 8. Write
# ----------------------------------------------------------------------------------------------
(SYNTH / "answer_keys").mkdir(exist_ok=True)
df.to_csv(SYNTH / "brand_weekly.csv", index=False)
lift.drop(columns="true_iroi_hidden").to_csv(SYNTH / "lift_tests.csv", index=False)
lift[["test_id", "channel", "true_iroi_hidden"]].to_csv(SYNTH / "answer_keys" / "lift_tests_true_iroi.csv", index=False)
(SYNTH / "answer_keys" / "ground_truth.json").write_text(json.dumps(truth_out, indent=2, ensure_ascii=False))
decomp.round({c: 4 for c in decomp.columns if c != "week_start"}).to_csv(SYNTH / "answer_keys" / "truth_decomposition.csv", index=False)
pd.DataFrame({"week_start": weeks.date, "true_regular_price_inr": price.round(4), "true_promo_flag": promo_flag,
              "true_promo_depth_pct": (promo_depth * 100).round(3), "promo_type": promo_type}
             ).to_csv(SYNTH / "answer_keys" / "promo_calendar_truth.csv", index=False)

if __name__ == "__main__":
    print(f"brand_weekly.csv: {len(df)} weeks x {df.shape[1]} columns")
    print(f"Annual sales (₹ cr): {df.groupby(df.week_start.dt.year).sales_value_cr.sum().round(1).to_dict()}")
    print(f"Media share of sales: {truth_out['shares']['media_share_of_sales']:.1%}")
    for c in CHANNELS:
        g = truth_out["channels"][c]
        print(f"  {c:13s} spend {g['total_spend_cr']:7.1f}  contrib {g['total_contribution_cr']:7.1f}  ROI {g['roi']:.2f}  mROI {g['marginal_roi']:.2f}")
