"""Brightleaf MMM API: channel ROI, response curves and the budget optimiser as a web service.

Run locally:   uvicorn app.api:app --reload
Interactive docs: http://127.0.0.1:8000/docs
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import optimizer as opt  # noqa: E402

app = FastAPI(
    title="Brightleaf MMM API",
    version="1.0.0",
    description="Bayesian marketing mix model for Brightleaf Foods: channel ROI with 90% ranges, "
                "response curves, and the best media budget split for any total budget.",
)

# Load the posterior once at start-up (about 1 second), then reuse it for every request
MODEL = opt.load_model()
ROI = pd.read_csv(ROOT / "models" / "bayesian_roi_table.csv", index_col=0)
CURRENT = MODEL["spend"][-opt.PLAN_WEEKS:].sum(0)


class OptimiseRequest(BaseModel):
    total_budget: float | None = Field(None, gt=0, le=1000,
                                       description="Annual media budget in Rs crore, any amount. Empty = current (Rs 105.6 cr).",
                                       examples=[105.6])
    bound: float = Field(0.30, ge=0.05, le=0.60, description="Max change per channel vs the current mix scaled to this budget (0.30 = +/-30%).",
                         examples=[0.30])


@app.get("/", tags=["info"])
def root():
    return {"service": "Brightleaf MMM API", "docs": "/docs",
            "endpoints": ["/health", "/plan/current", "/channels/roi", "/channels/response-curves", "/optimise"]}


@app.get("/health", tags=["info"])
def health():
    return {"status": "ok", "posterior_draws": int(MODEL["alpha"].shape[1]), "channels": opt.CHANNELS}


@app.get("/plan/current", tags=["plan"])
def current_plan():
    """Current (2024) annual media spend by channel."""
    return {"total_budget_cr": round(float(CURRENT.sum()), 2),
            "channels": [{"channel": c, "spend_cr": round(float(s), 2), "share_pct": round(float(s / CURRENT.sum() * 100), 1)}
                         for c, s in zip(opt.CHANNELS, CURRENT)]}


@app.get("/channels/roi", tags=["model"])
def channel_roi():
    """ROI and marginal ROI per channel over 2022-24, with 90% ranges (Bayesian MMM)."""
    cols = {"ROI": "roi", "ROI 5%": "roi_5", "ROI 95%": "roi_95",
            "marginal ROI": "marginal_roi", "mROI 5%": "marginal_roi_5", "mROI 95%": "marginal_roi_95",
            "spend ₹ cr": "spend_cr_3yr", "sales created ₹ cr": "sales_created_cr_3yr"}
    t = ROI[list(cols)].rename(columns=cols).round(3)
    return [{"channel": c, **row} for c, row in t.to_dict(orient="index").items()]


@app.get("/channels/response-curves", tags=["model"])
def response_curves(points: int = 21, max_multiple: float = 2.0):
    """Annual sales each channel creates as its spend goes from 0 to `max_multiple` x current, with 90% bands."""
    if not (5 <= points <= 51) or not (1.0 <= max_multiple <= 3.0):
        raise HTTPException(422, "points must be 5-51 and max_multiple 1.0-3.0")
    mults = np.linspace(0, max_multiple, points)
    out = []
    for i, c in enumerate(opt.CHANNELS):
        curve = opt.response_curve(MODEL, i, mults)
        out.append({"channel": c, "current_spend_cr": round(float(CURRENT[i]), 2),
                    "spend_cr": (mults * CURRENT[i]).round(2).tolist(),
                    "sales_cr": curve.mean(1).round(2).tolist(),
                    "sales_cr_5": np.percentile(curve, 5, axis=1).round(2).tolist(),
                    "sales_cr_95": np.percentile(curve, 95, axis=1).round(2).tolist()})
    return out


@app.post("/optimise", tags=["optimiser"])
def optimise(req: OptimiseRequest):
    """Best split of the annual media budget, vs the current split scaled to the same budget, with uncertainty."""
    try:
        table, summary, draws = opt.optimise(MODEL, total_budget=req.total_budget, bound=req.bound)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except RuntimeError as e:
        raise HTTPException(500, str(e))

    return {
        "total_budget_cr": round(summary["total budget Rs cr"], 2),
        "bound": req.bound,
        "budget_vs_today": round(summary["budget vs today"], 3),
        "channels": [{"channel": c,
                      "current_mix_cr": round(float(r["current Rs cr"]), 2),
                      "recommended_cr": round(float(r["recommended Rs cr"]), 2),
                      "change_pct": round(float(r["change %"]), 1),
                      "marginal_roi_after": round(float(r["marginal ROI after"]), 2)}
                     for c, r in table.iterrows()],
        "media_sales_current_mix_cr": round(summary["media sales now Rs cr"], 2),
        "media_sales_recommended_cr": round(summary["media sales recommended Rs cr"], 2),
        "incremental_sales_cr": round(summary["gain Rs cr"], 2),
        "incremental_sales_cr_5": round(summary["gain 5%"], 2),
        "incremental_sales_cr_95": round(summary["gain 95%"], 2),
        "prob_gain": round(summary["P(gain > 0)"], 3),
        "extrapolated": summary["extrapolated"],
        "warning": summary["warning"],
        "note": "Current mix = 2024 split scaled to this budget. Ranges are 90% posterior intervals.",
    }
