"""Page - Budget planner: plan any period (year, half, quarter, month, festival season), let the model recommend
a split or set each channel yourself, add a new channel, and see the risk before you commit.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import data, engine, ui
from app.data import COLORS, LABELS

ui.setup("planner")
ui.header("Budget planner: the best split for any budget and any period",
          "Pick a period and a budget, let the model recommend a split or set each channel yourself, and see the risk before you commit.")

H2 = f"margin:0;padding:0;{ui.BALOO};font-size:20px;line-height:1.25"
CH = engine.CH

# ---------- 1. period and budget ----------
with st.container(key="pad-budget"), st.container(key="card-budget"):
    ui.title("1 · What are you planning?", sub="Choose the period, then the budget for it. Today’s figures are what we spent in the same weeks of 2024.")
    a, b = st.columns([1.6, 1], vertical_alignment="bottom")
    ptype = a.segmented_control("Plan for", engine.PERIOD_TYPES, default="Full year", key="pl_ptype") or "Full year"
    choice = b.selectbox("Which one", engine.CHOICES[ptype], key=f"pl_choice_{ptype}")
    idx = tuple(int(i) for i in engine.weeks_for(ptype, choice))
    today = engine.today_split(list(idx))
    today_total = float(today.sum())
    period_name = "the year" if ptype == "Full year" else choice
    key = f"pl_budget_{ptype}_{choice}"
    if key not in st.session_state:
        st.session_state[key] = round(today_total, 1)

    def use_quick():
        q = st.session_state.get("pl_quick")
        if q is not None:
            st.session_state[key] = round(today_total * (1 + q / 100), 1)

    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    budget = c1.number_input(f"Budget for {period_name} (₹ cr)", min_value=0.1, max_value=10000.0, step=1.0, format="%.1f", key=key)
    c2.segmented_control("Quick picks vs today", [-20, -10, 0, 10, 20, 50], key="pl_quick", on_change=use_quick,
                         format_func=lambda v: "Today" if v == 0 else f"{v:+d}%")
    vs_today = budget / today_total - 1
    ui.html(f'<div style="font-size:13.5px;color:#4A5A4C">{len(idx)} weeks · today’s spend in these weeks: <b>₹{today_total:.1f} cr</b> · your budget is '
            f'<b>{vs_today * 100:+.0f}%</b> vs today.</div>'.replace('-0%', '0%').replace('+0%', '0%'))

# ---------- 2. how to split it ----------
rec, anchor = engine.recommend(float(budget), idx)
rec = np.array(rec)
anchor = np.array(anchor)                      # today's mix scaled to this budget

with st.container(key="pad-split"), st.container(key="card-green-split"):
    ui.title("2 · How should it be split across channels?")
    mode = st.segmented_control("Mode", ["Recommend for me", "I’ll set it myself"], default="Recommend for me",
                                key="pl_mode", label_visibility="collapsed") or "Recommend for me"
    if mode == "Recommend for me":
        plan = rec
        ui.html('<div style="font-size:14px;color:#3F4A41">The model finds the split that sells most, moving each channel at most 30% from today’s mix.</div>')
    else:
        ui.html('<div style="font-size:14px;color:#3F4A41">Type how much each channel gets. The boxes start at the recommended split; the total can differ from the budget above.</div>')
        cols = st.columns(len(CH))
        plan = np.array([cols[i].number_input(f"{LABELS[c]} (₹ cr)", min_value=0.0, step=0.5, format="%.1f",
                                              value=float(round(rec[i], 1)), key=f"pl_own_{c}_{ptype}_{choice}_{budget}")
                         for i, c in enumerate(CH)])

    with st.expander("➕ Add a new channel (for example OTT / CTV, radio, outdoor, print)"):
        n1, n2, n3 = st.columns([1.4, 1, 1])
        new_name = n1.text_input("Channel name", value="OTT / Connected TV", key="pl_new_name")
        new_budget = n2.number_input("Budget (₹ cr)", min_value=0.0, step=0.5, format="%.1f", value=0.0, key="pl_new_budget")
        new_roas = n3.number_input("Assumed ₹ back per ₹1", min_value=0.0, max_value=10.0, step=0.1, value=1.5, key="pl_new_roas")
        ui.html('<div style="font-size:12.5px;color:#8E2E4D">The model has never seen this channel, so its result is your assumption, not from our data. '
                'For a guide: our digital channels return ₹2.0–3.6 per ₹1 and TV about ₹1.1. Run a small test before spending big.</div>')

# ---------- 3. numbers for the plan (full model, 4,000 runs) ----------
base = engine.evaluate(tuple(float(v) for v in anchor), idx)          # today's mix at this budget
mine = engine.evaluate(tuple(float(v) for v in plan), idx)
best = engine.evaluate(tuple(float(v) for v in rec), idx)
new_sales = new_budget * new_roas
rng = np.random.default_rng(0)
new_draws = new_sales * rng.uniform(0.5, 1.5, size=mine.shape[1]) if new_budget > 0 else np.zeros(mine.shape[1])
gain = mine.sum(0) + new_draws - base.sum(0)
total_spend = plan.sum() + new_budget
sales_mine = mine.sum(0).mean() + new_sales
lo, hi, p_win = np.percentile(gain, 5), np.percentile(gain, 95), (gain > 0).mean() * 100
st.session_state["plan"] = engine.saved_plans()["last"] = {"period": period_name, "ptype": ptype, "budget": float(total_spend), "base_budget": float(budget), "today_total": today_total,
                            "today": dict(zip(CH, anchor.round(2))), "plan": dict(zip(CH, plan.round(2))),
                            "new": {"name": new_name, "budget": new_budget, "roas": new_roas} if new_budget > 0 else None,
                            "gain": float(gain.mean()), "lo": float(lo), "hi": float(hi), "p_win": float(p_win),
                            "sales_now": float(base.sum(0).mean()), "sales_plan": float(sales_mine), "mode": mode}

# ---------- 4. risk alerts ----------
alerts = []
if abs(budget / today_total - 1) > 0.30:
    alerts.append(ui.alert("act", f"Budget is <b>{vs_today * 100:+.0f}%</b> vs today: outside what the model has seen, so treat results as a rough guide and change in steps."))
if p_win < 80:
    alerts.append(ui.alert("act", f"Only <b>{p_win:.0f}%</b> chance this plan beats today’s split. Check the split before you commit."))
elif p_win < 95:
    alerts.append(ui.alert("watch", f"<b>{p_win:.0f}%</b> chance this plan beats today’s split: good, but not certain."))
else:
    alerts.append(ui.alert("good", f"<b>{p_win:.0f}%</b> chance this plan beats today’s split."))
if plan[0] < anchor[0] * 0.85:
    alerts.append(ui.alert("watch", "TV is cut, but TV has no lift test yet. Run a regional TV test before cutting further."))
if new_budget > 0:
    alerts.append(ui.alert("watch", f"{new_name} is an assumption (₹{new_roas:.1f} back per ₹1), not from our data. Test it small first."))
far = [LABELS[c] for i, c in enumerate(CH) if anchor[i] > 0 and abs(plan[i] / anchor[i] - 1) > 0.5]
if far:
    alerts.append(ui.alert("watch", f"{', '.join(far)} moved more than 50% from today’s mix: the model is less sure that far out."))

# ---------- 5. KPI cards ----------
with st.container(key="pad-plankpi"):
    ui.html(f'<div style="display:flex;flex-direction:column;gap:8px;margin-bottom:14px">{"".join(alerts)}</div>')
    ui.kpi_row([
        ui.kpi(ui.GREEN, "Sales from ads, today’s split", f"₹{base.sum(0).mean():.1f} cr", f"same ₹{budget:.1f} cr, old mix", "model estimate"),
        ui.kpi(ui.GOLD, "Sales from ads, your plan", f"₹{sales_mine:.1f} cr", f"{gain.mean():+.1f} cr vs today’s split at ₹{budget:.1f} cr", "model estimate"),
        ui.kpi(ui.ROSE, "Likely extra sales", f"₹{lo:.1f} to ₹{hi:.1f} cr", "90% range", "model estimate"),
        ui.kpi(ui.BLUE, "₹ back per ₹1", f"₹{sales_mine / total_spend:.2f}" if total_spend else "–",
               f"vs ₹{base.sum(0).mean() / budget:.2f} with today’s split", "model estimate"),
        ui.kpi(ui.GREEN, "Chance it wins", f"{p_win:.0f}%", "of 4,000 model runs", "model estimate"),
    ], min_width=180)

    # ---------- 6. risk chart: what could happen ----------
    ui.html('<div style="height:16px"></div>')
    r1, r2 = st.columns([1.5, 1], gap="medium")
    with r1, st.container(key="card-rose-risk"):
        ui.title("What could happen with this plan", "#9E3A5C",
                 f"Extra sales vs today’s split across 4,000 model runs. Green = the plan wins, rose = it loses.")
        bins = np.linspace(gain.min(), gain.max(), 45)
        counts, edges = np.histogram(gain, bins=bins)
        mids = (edges[:-1] + edges[1:]) / 2
        fig = go.Figure(go.Bar(x=mids, y=counts / len(gain) * 100, marker_color=np.where(mids >= 0, "#4FAE5C", "#E8A3B5"),
                               hovertemplate="+₹%{x:.1f} cr: %{y:.1f}% of runs<extra></extra>", showlegend=False))
        for v, nm, colr in [(lo, "worst likely", "#C2557A"), (gain.mean(), "most likely", "#1F4D2B"), (hi, "best likely", "#E0A526")]:
            fig.add_vline(x=v, line=dict(color=colr, width=2, dash="dot"), annotation_text=f"{nm} ₹{v:.1f} cr", annotation_position="top")
        fig.update_xaxes(title="extra sales vs today’s split (₹ cr)")
        fig.update_yaxes(title="% of runs")
        st.plotly_chart(ui.plotly_style(fig, 300, legend_top=False), use_container_width=True, config={"displayModeBar": False})
        ui.html(f'<div style="font-size:14.5px;color:#1F4D2B"><b>{p_win:.0f}%</b> chance this plan beats today’s split. Worst likely: <b>₹{lo:+.1f} cr</b>; '
                f'most likely: <b>₹{gain.mean():+.1f} cr</b>; best likely: <b>₹{hi:+.1f} cr</b>.</div>')
    with r2, st.container(key="card-cream-sure"):
        ui.title("How sure is each channel?", sub="Sales each channel brings in your plan, with its 90% range. Wide = less sure.")
        rows = [(LABELS[c], mine[i].mean(), np.percentile(mine[i], 5), np.percentile(mine[i], 95), COLORS[c]) for i, c in enumerate(CH)]
        if new_budget > 0:
            rows.append((f"{new_name} (assumed)", new_sales, new_sales * 0.5, new_sales * 1.5, "#B9AFA0"))
        fig = go.Figure()
        for nm, mu, l5, h95, colr in rows[::-1]:
            fig.add_trace(go.Scatter(x=[l5, h95], y=[nm, nm], mode="lines", line=dict(color=colr, width=10), opacity=0.35, showlegend=False, hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=[mu], y=[nm], mode="markers", marker=dict(color=colr, size=12, line=dict(color="#FFFFFF", width=2)),
                                     showlegend=False, hovertemplate=f"{nm}: ₹%{{x:.1f}} cr (range ₹{l5:.1f}–{h95:.1f})<extra></extra>"))
        fig.update_xaxes(title="sales from the channel (₹ cr)")
        st.plotly_chart(ui.plotly_style(fig, 300, legend_top=False), use_container_width=True, config={"displayModeBar": False})

# ---------- 7. the plan table (kept from before) ----------
moved = float(sum(anchor[i] - plan[i] for i in range(len(CH)) if plan[i] < anchor[i]))
losers = " and ".join(LABELS[c] for i, c in enumerate(CH) if plan[i] < anchor[i] * 0.995) or "no channel"
winners = ", ".join(LABELS[c] for i, c in enumerate(CH) if plan[i] > anchor[i] * 1.005) or "no channel"
rows = ""
for i, c in enumerate(CH):
    chg = (plan[i] / anchor[i] - 1) * 100 if anchor[i] else 0
    colr = "#2E7D46" if chg >= 0 else "#C2546E"
    rows += f"""<div style="display:grid;grid-template-columns:1.3fr 1fr 1fr 1.6fr;gap:10px;align-items:center;padding:9px 4px;border-top:1px solid rgba(31,77,43,0.12);font-size:15px">
<span style="display:flex;align-items:center;gap:8px;font-weight:600;color:#1A1A1A"><span style="width:12px;height:12px;border-radius:3px;background:{COLORS[c]};display:inline-block"></span>{LABELS[c]}</span>
<span style="color:#4A5A4C">₹{anchor[i]:.1f} cr</span><span style="font-weight:700;color:#1F4D2B">₹{plan[i]:.1f} cr</span>
<span style="display:flex;align-items:center;gap:8px"><span style="height:13px;width:{min(abs(chg), 80) * 2.4:.0f}px;border-radius:4px;background:{colr};display:inline-block"></span><b style="color:{colr}">{chg:+.0f}%</b></span></div>"""
if new_budget > 0:
    rows += f"""<div style="display:grid;grid-template-columns:1.3fr 1fr 1fr 1.6fr;gap:10px;align-items:center;padding:9px 4px;border-top:1px solid rgba(31,77,43,0.12);font-size:15px">
<span style="font-weight:600;color:#1A1A1A">➕ {new_name}</span><span style="color:#4A5A4C">–</span><span style="font-weight:700;color:#1F4D2B">₹{new_budget:.1f} cr</span>
<span style="color:#8E2E4D;font-size:13px">new · assumed ₹{new_roas:.1f} per ₹1</span></div>"""
with st.container(key="pad-plantable"), st.container(key="card-green-table"):
    t1, t2 = st.columns([4, 1], vertical_alignment="center")
    with t1:
        ui.title(f"Move ₹{moved:.1f} cr from {losers} to {winners}" if moved > 0.05 else "Your split for " + period_name)
    out = pd.DataFrame({"period": period_name, "channel": [LABELS[c] for c in CH], "today_split_cr": anchor.round(2), "plan_cr": plan.round(2)})
    if new_budget > 0:
        out.loc[len(out)] = [period_name, f"{new_name} (new, assumed)", 0.0, round(new_budget, 2)]
    t2.download_button("Download this plan ↓", out.to_csv(index=False), f"brightleaf_plan_{period_name.replace(' ', '_')}.csv", "text/csv", type="primary")
    ui.html(f"""<p style="margin:0 0 6px;font-size:14px;color:#3F4A41">The plan to hand to the media agency for {period_name} (₹{total_spend:.1f} cr in total).</p>
<div style="display:grid;grid-template-columns:1.3fr 1fr 1fr 1.6fr;gap:10px;padding:0 4px;font-size:13px;font-weight:700;color:#4A5A4C"><span>Channel</span><span>Today’s split</span><span>Your plan</span><span>Change</span></div>{rows}""")

# ---------- 8. why + extra sales at different yearly budgets (kept from before) ----------
TODAY = data.optimise()["total_budget_cr"]
BARS = [60.0, 80.0, 95.0, TODAY, 120.0, 150.0, 200.0]
gains = [data.optimise(bb)["incremental_sales_cr"] for bb in BARS]
yearly_budget = budget if ptype == "Full year" else TODAY
near = min(range(len(BARS)), key=lambda i: abs(BARS[i] - yearly_budget))
bars = "".join(f"""<div style="flex:1 1 0;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:4px;min-width:0">
<span style="font-size:13px;font-weight:700;color:#1F4D2B">+₹{g:.1f}</span><div style="width:70%;height:{g / 14 * 150:.0f}px;border-radius:6px 6px 0 0;background:{'#F2C14E' if i == near else '#1F4D2B'}"></div>
<span style="font-size:12px;color:#4A5A4C;white-space:nowrap">₹{bb:g} cr</span></div>""" for i, (bb, g) in enumerate(zip(BARS, gains)))

ui.html(f"""<div style="padding:22px 40px 0;display:flex;flex-direction:column;gap:22px;max-width:1240px">
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:20px">
<section style="background:#FBF3DC;border:1px solid #EBD9A6;border-radius:16px;padding:18px 20px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:10px">
<h2 style="{H2};color:#1F4D2B">Why the recommended split works</h2>
<ul style="margin:0;padding-left:20px;display:flex;flex-direction:column;gap:8px;font-size:15px;line-height:1.45;color:#3F4A41">
<li><b>TV is already full:</b> its next ₹1 brings back less than it costs.</li>
<li><b>Retail media, YouTube and Meta still have room:</b> their next ₹1 still brings back more than ₹1 after the move.</li>
<li><b>Small, safe steps:</b> no channel moves more than 30%, so we stay close to what the data has seen.</li>
<li><b>Timing is kept:</b> each channel keeps its usual weekly pattern inside the period, so festival bursts stay where they were.</li></ul></section>
<section style="background:radial-gradient(ellipse 420px 200px at 88% 12%, rgba(242,167,184,0.30), rgba(242,167,184,0) 70%), #FFFFFF;border:1px solid #F2C4D1;border-radius:16px;padding:18px 20px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:10px">
<h2 style="{H2};color:#9E3A5C">Whatever the yearly budget, the better split adds about ₹12–13 cr</h2>
<p style="margin:0;font-size:14px;color:#3F4A41">Extra sales a year from splitting the same yearly budget better. Gold = closest to your budget.</p>
<div style="display:flex;gap:8px;align-items:flex-end;height:200px;padding-top:10px;border-bottom:1px solid #E7E2D3">{bars}</div></section></div></div>""")

with st.container(key="pad-plansum"):
    ui.summary([
        (f"For {period_name}, with ₹{total_spend:.1f} cr:", f"your plan brings about ₹{sales_mine:.1f} cr of sales from ads, {gain.mean():+.1f} cr vs today’s split."),
        ("The move:", f"less {losers}, more {winners}." if moved > 0.05 else "close to today’s mix."),
        ("Risk:", f"{p_win:.0f}% chance it wins; worst likely {lo:+.1f} cr, best likely {hi:+.1f} cr."),
        ("Next step:", "the Recommendations page turns this plan into actions."),
    ])
ui.next_link("/recommendations", "Next: Recommendations for this plan")
