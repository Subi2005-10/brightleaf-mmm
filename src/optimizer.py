"""Budget optimiser for the Brightleaf Bayesian MMM.

Uses the saved posterior (models/bayesian_media_params.nc) to answer:
"For the same annual media budget, which channel split creates the most sales?"

Method
- Plan year = the last 52 weeks (2024). Each channel keeps its weekly flighting
  pattern; the optimiser only scales it up or down (a multiplier per channel).
- Response = the model's own maths: normalised geometric adstock (8 weeks)
  -> logistic saturation -> channel strength, for every posterior draw.
- Objective = expected (posterior-mean) media-driven sales in the plan year.
- Constraints = same total budget; each channel within +/- `bound` of current.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
PARAMS = ROOT / "models" / "bayesian_media_params.nc"
DATA = ROOT / "data" / "processed_data" / "features" / "brightleaf_mmm_full_dataset.csv"
CHANNELS = ["tv", "youtube", "meta", "retail_media", "influencer"]
PLAN_WEEKS = 52


def load_model(params_path=PARAMS, data_path=DATA):
    """Posterior draws (channel, sample), scales and the weekly spend history."""
    p = xr.open_dataset(params_path)
    stack = lambda v: p[v].stack(s=("chain", "draw")).values
    spend = pd.read_csv(data_path, parse_dates=["week_start"])[[f"{c}_spend_cr" for c in CHANNELS]].values
    return {"alpha": stack("adstock_alpha"), "lam": stack("saturation_lam"), "beta": stack("saturation_beta"),
            "ch_scale": np.array(p.attrs["channel_scale"], dtype=float), "y_scale": float(p.attrs["target_scale"]),
            "l_max": int(p.attrs["l_max"]), "spend": spend}


def channel_sales(m, i, spend, draws=slice(None)):
    """Weekly sales (Rs cr) created by channel i for a spend series: array (weeks, samples)."""
    a, lam, beta = m["alpha"][i, draws], m["lam"][i, draws], m["beta"][i, draws]
    x = spend / m["ch_scale"][i]
    w = a[None, :] ** np.arange(m["l_max"])[:, None]
    w = w / w.sum(0)
    ad = np.zeros((len(x), len(a)))
    for l in range(m["l_max"]):
        ad[l:] += w[l][None, :] * x[: len(x) - l, None]
    sat = (1 - np.exp(-lam * ad)) / (1 + np.exp(-lam * ad))
    return beta * sat * m["y_scale"]


def plan_sales(m, mult, draws=slice(None)):
    """Plan-year sales per channel (channel, samples) when channel i's plan-year spend is scaled by mult[i].
    Earlier weeks stay as they were, so carry-over into the plan year is realistic."""
    out = []
    for i in range(len(CHANNELS)):
        s = m["spend"][:, i].copy()
        s[-PLAN_WEEKS:] *= mult[i]
        out.append(channel_sales(m, i, s, draws)[-PLAN_WEEKS:].sum(0))
    return np.array(out)


def marginal_roi(m, mult, bump=0.01):
    """Sales from the next Rs 1 on each channel at split `mult`: array (channel, samples)."""
    current = m["spend"][-PLAN_WEEKS:].sum(0)
    now = plan_sales(m, mult)
    out = []
    for i in range(len(CHANNELS)):
        up = np.array(mult, dtype=float).copy(); up[i] *= 1 + bump
        out.append((plan_sales(m, up)[i] - now[i]) / (current[i] * mult[i] * bump))
    return np.array(out)


def response_curve(m, i, multipliers):
    """Plan-year sales from channel i when its plan-year spend is scaled by each multiplier: (points, samples)."""
    out = []
    for k in multipliers:
        s = m["spend"][:, i].copy()
        s[-PLAN_WEEKS:] *= k
        out.append(channel_sales(m, i, s)[-PLAN_WEEKS:].sum(0))
    return np.array(out)


EXTRAPOLATION_LIMIT = 0.30   # budgets more than 30% away from what the data saw get a warning


def optimise(m=None, total_budget=None, bound=0.30, n_opt_draws=800, seed=42):
    """Best channel split for ANY `total_budget` (Rs cr/yr; default = current).

    The current mix is first scaled to the new total ("current mix at this budget"); each channel may then move
    +/- `bound` around that amount. The gain is measured against the scaled current mix, i.e. at the SAME budget.
    Returns (table, summary, draws dict)."""
    m = m or load_model()
    current = m["spend"][-PLAN_WEEKS:].sum(0)                       # Rs cr per channel in the plan year
    total = current.sum() if total_budget is None else float(total_budget)
    if total <= 0:
        raise ValueError("Budget must be greater than zero.")
    k = total / current.sum()                                       # budget scale vs today
    anchor = current * k                                            # current mix at this budget
    rng = np.random.default_rng(seed)
    sub = rng.choice(m["alpha"].shape[1], size=min(n_opt_draws, m["alpha"].shape[1]), replace=False)

    ref = plan_sales(m, np.full(len(CHANNELS), k), sub).sum(0).mean()   # keeps the objective near 1 for SLSQP

    def neg_sales(r):
        return -plan_sales(m, k * r, sub).sum(0).mean() / ref

    lo, hi = 1 - bound, 1 + bound
    cons = {"type": "eq", "fun": lambda r: (r * anchor).sum() / total - 1}
    res = minimize(neg_sales, np.ones(len(CHANNELS)), method="SLSQP", bounds=[(lo, hi)] * len(CHANNELS),
                   constraints=cons, options={"ftol": 1e-10, "eps": 1e-6, "maxiter": 300})
    if not res.success and abs(cons["fun"](res.x)) > 1e-6:
        raise RuntimeError(f"Optimiser did not converge: {res.message}")
    r = res.x
    mult = k * r                                                     # spend multiplier vs today

    # Full posterior: current mix vs recommended at the same budget, and marginal ROI after
    base = plan_sales(m, np.full(len(CHANNELS), k))
    best = plan_sales(m, mult)
    mroi = marginal_roi(m, mult)

    table = pd.DataFrame({
        "today Rs cr": current, "current Rs cr": anchor, "recommended Rs cr": anchor * r, "change %": (r - 1) * 100,
        "current share %": current / current.sum() * 100, "recommended share %": anchor * r / total * 100,
        "sales now Rs cr": base.mean(1), "sales recommended Rs cr": best.mean(1),
        "marginal ROI after": mroi.mean(1),
        "marginal ROI 5%": np.percentile(mroi, 5, axis=1), "marginal ROI 95%": np.percentile(mroi, 95, axis=1),
    }, index=CHANNELS)
    gain = best.sum(0) - base.sum(0)
    beyond = abs(k - 1) > EXTRAPOLATION_LIMIT
    summary = {"total budget Rs cr": total, "bound": bound, "budget vs today": k,
               "media sales now Rs cr": base.sum(0).mean(), "media sales recommended Rs cr": best.sum(0).mean(),
               "gain Rs cr": gain.mean(), "gain 5%": np.percentile(gain, 5), "gain 95%": np.percentile(gain, 95),
               "P(gain > 0)": (gain > 0).mean(),
               "extrapolated": bool(beyond),
               "warning": (f"This budget is {k:.2f}x the annual spend in the data (2022-24 were all Rs "
                           f"{current.sum():.1f} cr). Results are extrapolated: treat as directional and scale in steps."
                           if beyond else "")}
    return table, summary, {"gain": gain, "base": base, "best": best, "mult": mult}


if __name__ == "__main__":
    t, s, _ = optimise()
    print(t.round(2).to_string()); print(pd.Series(s).round(3).to_string())
