"""Page - Recommendations: actions built from the plan saved on the Budget planner (or the recommended yearly plan),
then the checks that show why the model can be trusted."""
import numpy as np
import streamlit as st

from app import data, engine, ui
from app.data import LABELS

ui.setup("recs")
ui.header("Recommendations: what to do next, and why to trust it", "Built from your plan on the Budget planner. Change the plan there and these actions change too.")

plan = st.session_state.get("plan") or engine.saved_plans().get("last")
if plan is None:                                    # no plan yet: use the recommended split for the full year
    idx = tuple(int(i) for i in engine.weeks_for("Full year", "Whole year"))
    today = engine.today_split(list(idx))
    rec, anchor = engine.recommend(float(today.sum()), idx)
    base = engine.evaluate(tuple(anchor), idx).sum(0)
    g = engine.evaluate(rec, idx).sum(0) - base
    plan = {"period": "the year", "budget": float(today.sum()), "today_total": float(today.sum()), "today": dict(zip(engine.CH, anchor)),
            "plan": dict(zip(engine.CH, rec)), "new": None, "gain": float(g.mean()), "lo": float(np.percentile(g, 5)),
            "hi": float(np.percentile(g, 95)), "p_win": float((g > 0).mean() * 100), "sales_now": float(base.mean()),
            "sales_plan": float(base.mean() + g.mean()), "mode": "Recommend for me"}
    source = "the recommended plan for the full year (open the Budget planner to make your own)"
else:
    source = f"your plan for {plan['period']} ({plan['mode'].lower()})"

roi = {r["channel"]: r for r in data.roi()}
cards = []
for c in engine.CH:
    t, p = plan["today"][c], plan["plan"][c]
    chg = (p / t - 1) * 100 if t else 0
    if chg <= -3:
        cards.append(("#C2557A", f"Cut {LABELS[c]} {chg:.0f}%", f"₹{t:.1f} → ₹{p:.1f} cr. Its next ₹1 returns about ₹{roi[c]['marginal_roi']:.2f}; spread the remaining bursts out."))
    elif chg >= 3:
        cards.append(("#4FAE5C", f"Grow {LABELS[c]} {chg:+.0f}%", f"₹{t:.1f} → ₹{p:.1f} cr. Still ₹{roi[c]['roi']:.2f} back per ₹1; scale up in steps and watch weekly sales."))
    else:
        cards.append(("#F2C14E", f"Hold {LABELS[c]}", f"About ₹{p:.1f} cr, close to today. Keep it steady."))
if plan.get("new"):
    n = plan["new"]
    cards.append(("#5B8DB8", f"Test {n['name']}", f"₹{n['budget']:.1f} cr assumed at ₹{n['roas']:.1f} per ₹1. Start with a small regional test and measure before scaling."))
if plan["plan"]["tv"] < plan["today"]["tv"] * 0.9:
    cards.append(("#5B8DB8", "Run a TV test next", "TV is our biggest spend but has no lift test yet. A 6–8 week regional test would confirm how far to cut."))

level = "good" if plan["p_win"] >= 95 else "watch" if plan["p_win"] >= 80 else "act"
with st.container(key="pad-recs"):
    ui.html(f'<div style="font-size:14px;color:#4A5A4C;margin-bottom:12px">These actions come from <b>{source}</b>.</div>')
    ui.kpi_row([
        ui.kpi(ui.GREEN, f"Budget · {plan['period']}", f"₹{plan['budget']:.1f} cr", f"today’s spend ₹{plan['today_total']:.1f} cr"),
        ui.kpi(ui.GOLD, "Expected extra sales", f"{'+' if plan['gain'] >= 0 else '−'}₹{abs(plan['gain']):.1f} cr", f"vs today’s split at ₹{plan.get('base_budget', plan['budget']):.1f} cr", "model estimate"),
        ui.kpi(ui.ROSE, "Likely range", f"₹{plan['lo']:.1f} to ₹{plan['hi']:.1f} cr", "90% of model runs", "model estimate"),
        ui.kpi(ui.BLUE, "Chance it wins", f"{plan['p_win']:.0f}%", "of 4,000 model runs", "model estimate"),
    ])
    ui.html('<div style="height:14px"></div>')
    ui.title("What to do", sub="One card per channel, from your plan.")
    ui.html('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px">' + "".join(
        f'<div style="background:#FFFFFF;border-top:4px solid {col};border-radius:14px;padding:14px 16px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:6px">'
        f'<span style="{ui.BALOO};font-size:20px;font-weight:800;color:#1F4D2B;line-height:1.15">{t}</span><span style="font-size:13.5px;line-height:1.45;color:#3F4A41">{d}</span></div>'
        for col, t, d in cards) + '</div>')
    ui.html('<div style="height:12px"></div>')
    watch = [ui.alert(level, f"<b>{plan['p_win']:.0f}%</b> chance this plan beats today’s split; worst likely {plan['lo']:+.1f} cr."),
             ui.alert("watch", "Check weekly sales for the first 4 weeks after the change; move in two steps if sales dip."),
             ui.alert("watch", "Re-run the plan before the festive season: Diwali weeks sell about a third more than a normal week.")]
    if abs(plan["budget"] / plan["today_total"] - 1) > 0.30:
        watch.insert(0, ui.alert("act", "Budget is more than 30% away from today: outside what the model has seen. Change it in steps."))
    ui.title("What to watch")
    ui.html(f'<div style="display:flex;flex-direction:column;gap:8px">{"".join(watch)}</div>')

ui.mockup("recs_rest")
