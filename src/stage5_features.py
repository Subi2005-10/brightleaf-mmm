"""
Stage 5 - Feature engineering (Objective 4).

Input : data/processed_data/brightleaf_mmm_weekly.csv               (156 weeks x 36 columns, from Stage 4)
Output: data/processed_data/features/brightleaf_mmm_full_dataset.csv (36 raw + 34 engineered = 70 columns)
        data/processed_data/features/brightleaf_mmm_training.csv     (37 model-input columns)
        data/processed_data/features/brightleaf_mmm_supplementary_columns.csv  (week_start + the other 33 columns)
        data/processed_data/features/brightleaf_mmm_engineered_features.csv    (week_start + only the 34 engineered features)

Leakage rule: anything learned from the data (saturation half-points, scaling) is computed
on the TRAINING weeks only (first 143), then applied to the 13 holdout weeks.

Run:  python src/stage5_features.py
"""
import numpy as np
import pandas as pd

from config import FEAT, HOLDOUT_WEEKS, PROC
L_MAX = 8                      # max carry-over length (weeks)
WEEKS_PER_YEAR = 52.1775       # average weeks in a year (365.25 / 7)

CHANNELS = ["tv", "youtube", "meta", "retail_media", "influencer"]
# Fixed adstock decay rates for the BASELINE model (assumptions, not the hidden ground truth).
# The Bayesian model will learn these instead.
BASELINE_DECAY = {"tv": 0.6, "youtube": 0.4, "meta": 0.3, "retail_media": 0.1, "influencer": 0.4}
BASE_PRICE_WINDOW = 8          # weeks, trailing (past only), for the regular-price estimate
PROMO_THRESHOLD_PCT = 4.0      # a week is a promo week if selling price is >= 4% below regular price


def geometric_adstock(x: np.ndarray, decay: float, l_max: int = L_MAX) -> np.ndarray:
    """adstock_t = sum_{l=0}^{L-1} w_l * x_{t-l},  w_l = decay^l / sum_j decay^j  (weights sum to 1)."""
    w = decay ** np.arange(l_max)
    w = w / w.sum()
    # Warm start: assume the weeks before the data began looked like the first 8 weeks (avoids a cold-start dip)
    padded = np.concatenate([np.full(l_max - 1, x[:l_max].mean()), x])
    return np.array([np.dot(w, padded[i:i + l_max][::-1]) for i in range(len(x))])


def hill(x: np.ndarray, K: float, s: float = 1.0) -> np.ndarray:
    """Hill saturation: x^s / (x^s + K^s). Output between 0 and 1; equals 0.5 when x = K."""
    return x ** s / (x ** s + K ** s)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["week_start"] = pd.to_datetime(df["week_start"])
    n = len(df)
    t = np.arange(n)
    train = np.arange(n) < n - HOLDOUT_WEEKS

    # 1. Split flag
    df["is_holdout"] = (~train).astype(int)

    # 2. Target transforms
    df["log_sales"] = np.log(df["sales_value_cr"])

    # 3. Trend
    df["trend"] = t / (n - 1)                       # 0 → 1 across the 3 years

    # 4. Fourier seasonality (yearly cycle, 2 harmonics)
    for k in (1, 2):
        df[f"sin_{k}"] = np.sin(2 * np.pi * k * t / WEEKS_PER_YEAR)
        df[f"cos_{k}"] = np.cos(2 * np.pi * k * t / WEEKS_PER_YEAR)

    # 5. Media: total, adstock, saturation, share
    spend_cols = [f"{c}_spend_cr" for c in CHANNELS]
    df["total_media_spend_cr"] = df[spend_cols].sum(axis=1)
    for c in CHANNELS:
        x = df[f"{c}_spend_cr"].to_numpy()
        ad = geometric_adstock(x, BASELINE_DECAY[c])
        df[f"{c}_adstock"] = ad
        K = ad[train].mean()                          # half-saturation point, training weeks only
        df[f"{c}_sat"] = hill(ad, K)
        df[f"{c}_spend_share"] = np.where(df["total_media_spend_cr"] > 0,
                                          x / df["total_media_spend_cr"], 0.0)

    # 6. Price & promotion - DERIVED from the observed average selling price
    #    base (regular) price = highest selling price in the current and previous 7 weeks.
    #    Uses past weeks only (no look-ahead), so it is valid for forecasting the holdout.
    #    Promotions only push the price down, so the recent maximum is the regular price,
    #    and it steps up immediately at each list-price increase.
    sp = df["avg_selling_price_inr"]
    df["base_price_inr"] = sp.rolling(BASE_PRICE_WINDOW, min_periods=1).max()
    depth = (1 - sp / df["base_price_inr"]).clip(lower=0) * 100
    df["promo_flag"] = (depth >= PROMO_THRESHOLD_PCT).astype(int)
    df["promo_depth_pct"] = np.where(df["promo_flag"] == 1, depth, 0.0)
    df["promo_depth_lag1"] = df["promo_depth_pct"].shift(1).fillna(0)   # post-promo dip
    p0 = df["base_price_inr"].iloc[0]
    df["price_index"] = df["base_price_inr"] / p0 * 100                  # regular-price index (100 = Jan-22)
    df["log_base_price"] = np.log(df["base_price_inr"])                  # coefficient = price elasticity

    # 7. Distribution & competitor
    df["log_distribution"] = np.log(df["distribution_pct"])
    df["relative_price_index"] = df["price_index"] / df["competitor_price_index"] * 100

    # 8. Calendar summaries
    fest_cols = [c for c in df.columns if c.startswith("fest_")]
    df["festival_any"] = (df[fest_cols].sum(axis=1) > 0).astype(int)
    df["festival_count"] = df[fest_cols].sum(axis=1)

    # 9. Macro
    df["cpi_yoy_lag4"] = df["cpi_yoy_pct"].shift(4).bfill()   # ~1-month publication lag

    return df


TRAINING_COLUMNS = (["week_start", "is_holdout", "sales_value_cr", "log_sales"]
                    + [f"{c}_spend_cr" for c in CHANNELS] + [f"{c}_sat" for c in CHANNELS]
                    + ["trend", "sin_1", "cos_1", "sin_2", "cos_2", "log_base_price", "promo_depth_pct", "promo_depth_lag1",
                       "log_distribution", "competitor_index", "relative_price_index",
                       "fest_diwali", "fest_pre_diwali", "fest_dussehra_navratri", "fest_holi", "fest_eid",
                       "fest_raksha_bandhan", "fest_onam", "fest_pongal", "fest_ganesh", "fest_christmas_ny",
                       "ipl_season", "cpi_yoy_pct"])


if __name__ == "__main__":
    raw = pd.read_csv(PROC / "brightleaf_mmm_weekly.csv")
    feat = build_features(raw)
    num = feat.select_dtypes("float").columns
    feat[num] = feat[num].round(6)
    feat["week_start"] = feat.week_start.dt.strftime("%Y-%m-%d")
    train = feat[TRAINING_COLUMNS]
    assert train.isna().sum().sum() == 0, "training data has blanks"
    supplementary = feat[["week_start"] + [c for c in feat.columns if c not in TRAINING_COLUMNS]]
    engineered = feat[["week_start"] + [c for c in feat.columns if c not in raw.columns]]
    assert train.merge(supplementary, on="week_start").shape == feat.shape   # training + supplementary = full
    for name, d in {"brightleaf_mmm_full_dataset": feat, "brightleaf_mmm_training": train,
                    "brightleaf_mmm_supplementary_columns": supplementary,
                    "brightleaf_mmm_engineered_features": engineered}.items():
        d.to_csv(FEAT / f"{name}.csv", index=False)
        try:
            d.to_parquet(FEAT / f"{name}.parquet", index=False)
        except Exception:  # noqa: BLE001  (pyarrow not installed)
            pass
    new_cols = [c for c in feat.columns if c not in raw.columns]
    print(f"full dataset: {feat.shape}  ({raw.shape[1]} raw + {len(new_cols)} engineered)")
    print(f"training dataset: {train.shape}  (train weeks {(train.is_holdout == 0).sum()}, holdout {train.is_holdout.sum()})")
