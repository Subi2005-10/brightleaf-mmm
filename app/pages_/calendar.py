"""Page - Festival calendar: the same yearly budget, spent in different weeks. Which timing sells most?

Each style keeps every channel's yearly total and only moves money between weeks. Sales come from the model
(carry-over + saturation) for every one of the 4,000 runs.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import engine, ui
from app.data import COLORS, LABELS

ui.setup("calendar")
ui.header("Festival calendar: when should we spend?", "The same yearly budget, spent in different weeks. See which timing sells most around Diwali, Holi, IPL and the other festivals.")

opt, CH = engine.opt, engine.CH
m, w = engine.model(), engine.plan_weeks()
P = opt.PLAN_WEEKS
start = len(m["spend"]) - P
cur = m["spend"][-P:]
MAJOR = {"Diwali": "fest_diwali", "Pre-Diwali": "fest_pre_diwali", "Dussehra": "fest_dussehra_navratri", "Holi": "fest_holi",
         "Raksha Bandhan": "fest_raksha_bandhan", "Eid": "fest_eid", "Christmas / NY": "fest_christmas_ny"}
fest_weeks = np.flatnonzero(w[list(MAJOR.values())].max(axis=1).values > 0)


def burst(lead, k, length=3):
    wt = np.ones(P)
    for f in fest_weeks:
        for j in range(length):
            x = f - lead - j
            if 0 <= x < P:
                wt[x] += k
    return np.tile(wt[:, None], (1, len(CH)))


STYLES = {"Like today": cur + 1e-9, "Always-on (steady)": np.ones((P, len(CH))),
          "Mild burst 3 weeks before": burst(3, 1), "Big festival burst": burst(0, 3)}


@st.cache_data(show_spinner=False)
def run(budget):
    """Weekly spend and full-posterior plan-year sales for each style at this yearly budget (today's channel mix)."""
    totals = cur.sum(0) / cur.sum() * budget
    out = {}
    for name, wt in STYLES.items():
        weekly = totals[None, :] * wt / wt.sum(0)
        sales = 0
        for i in range(len(CH)):
            s = m["spend"][:, i].copy()
            s[start:] = weekly[:, i]
            sales = sales + opt.channel_sales(m, i, s)[start:].sum(0)
        out[name] = (weekly, sales)
    return out


with st.container(key="pad-cal"), st.container(key="card-filter"):
    a, b, c = st.columns([0.8, 3, 0.9], vertical_alignment="bottom")
    budget = a.number_input("Yearly ad budget (₹ cr)", min_value=10.0, max_value=1000.0, value=float(round(cur.sum(), 1)), step=5.0, format="%.1f", key="cal_budget")
    style = b.segmented_control("Spending style to show", list(STYLES), default="Always-on (steady)", key="cal_style") or "Always-on (steady)"
    chs = c.selectbox("Channel on the chart", ["All channels"] + CH, format_func=lambda x: LABELS.get(x, x), key="cal_ch")

res = run(float(budget))
base = res["Like today"][1]
scores = {k: v[1].mean() for k, v in res.items()}
best = max(scores, key=scores.get)
weekly, sales = res[style]
g = sales - base

with st.container(key="pad-calbody"):
    # ---------- festival ribbon + weekly spend ----------
    with st.container(key="card-white-ribbon"):
        ui.title(f"52-week plan: {style.lower()}", sub="Bars = ₹ spend per week (2024 calendar). Gold = festivals, green band = IPL, rose band = e-com sale weeks. Hover any week.")
        fig = go.Figure()
        for flag, colr in [("ipl_season", "rgba(79,174,92,0.13)"), ("ecom_sale_event", "rgba(242,167,184,0.25)")]:
            for d in w.loc[w[flag] > 0, "week_start"]:
                fig.add_vrect(x0=d - pd.Timedelta(days=3), x1=d + pd.Timedelta(days=4), fillcolor=colr, line_width=0, layer="below")
        show = CH if chs == "All channels" else [chs]
        for c_ in show:
            i = CH.index(c_)
            fig.add_trace(go.Bar(x=w.week_start, y=weekly[:, i], name=LABELS[c_], marker_color=COLORS[c_],
                                 hovertemplate=f"{LABELS[c_]}: ₹%{{y:.2f}} cr<extra>%{{x|%d %b}}</extra>"))
        top = weekly[:, [CH.index(x) for x in show]].sum(1).max()
        for name, col_ in MAJOR.items():
            for d in w.loc[w[col_] > 0, "week_start"]:
                fig.add_annotation(x=d, y=top * 1.12, text=name, showarrow=False, font=dict(size=10, color="#9A6B00"), textangle=-30)
                fig.add_shape(type="line", x0=d, x1=d, y0=0, y1=top * 1.05, line=dict(color="#E0A526", width=1, dash="dot"))
        fig.update_layout(barmode="stack", yaxis=dict(title="₹ cr / week", range=[0, top * 1.25]))
        st.plotly_chart(ui.plotly_style(fig, 360), use_container_width=True, config={"displayModeBar": False})

    ui.html('<div style="height:14px"></div>')
    gain_best = scores[best] - scores["Like today"]
    gb = res[best][1] - base
    ui.kpi_row([
        ui.kpi(ui.GREEN, "Same budget, better timing", f"{'+' if gain_best >= 0 else '−'}₹{abs(gain_best):.1f} cr", f"best style: {best.lower()}", "model estimate"),
        ui.kpi(ui.GOLD, f"This style vs today", f"{'+' if g.mean() >= 0 else '−'}₹{abs(g.mean()):.1f} cr", f"90% range ₹{np.percentile(g, 5):.1f} to ₹{np.percentile(g, 95):.1f} cr", "model estimate"),
        ui.kpi(ui.ROSE, "Chance it beats today’s timing", f"{(g > 0).mean() * 100:.0f}%", "of 4,000 model runs", "model estimate"),
        ui.kpi(ui.BLUE, "Sales from ads, this style", f"₹{sales.mean():.1f} cr", f"from ₹{budget:.1f} cr", "model estimate"),
    ])

    ui.html('<div style="height:14px"></div>')
    l, r = st.columns([1.2, 1], gap="medium")
    with l, st.container(key="card-rose-styles"):
        ui.title("Burst vs always-on: which sells most?", "#9E3A5C", "Sales from ads for each spending style, same yearly budget and channel mix.")
        names = list(scores)
        fig = go.Figure(go.Bar(x=[scores[n] for n in names], y=names, orientation="h",
                               marker_color=["#F2C14E" if n == best else ("#1F4D2B" if n == style else "#C9BFA3") for n in names],
                               text=[f"₹{scores[n]:.1f} cr" for n in names], textposition="outside"))
        fig.update_xaxes(range=[min(scores.values()) * 0.9, max(scores.values()) * 1.06], title="sales from ads (₹ cr)")
        fig.update_traces(cliponaxis=False)
        st.plotly_chart(ui.plotly_style(fig, 260, legend_top=False), use_container_width=True, config={"displayModeBar": False})
    with r, st.container(key="card-cream-when"):
        ui.title("What the timing tells us")
        mild, big = scores["Mild burst 3 weeks before"], scores["Big festival burst"]
        ui.html('<div style="display:flex;flex-direction:column;gap:8px">' + "".join([
            ui.alert("good", f"<b>Steady spend sells most:</b> spreading the same budget evenly adds about ₹{scores['Always-on (steady)'] - scores['Like today']:.1f} cr, "
                             "because each week’s ads stay on the steep part of the curve."),
            ui.alert("watch" if big < scores["Like today"] else "good",
                     f"<b>Big festival bursts waste money:</b> {big - scores['Like today']:+.1f} cr vs today, because very heavy weeks saturate."),
            ui.alert("good", f"<b>If you do burst, start early and keep it mild:</b> a mild burst 3 weeks before festivals gives {mild - scores['Like today']:+.1f} cr vs today. "
                             "For Diwali 2025 (20 Oct), that means starting around 29 Sep."),
            ui.alert("watch", "Festivals lift sales on their own. The model treats that lift separately from ads, so this page is about using ad money efficiently, "
                              "not about whether ads work better during festivals."),
        ]) + "</div>")

    ui.html('<div style="height:14px"></div>')
    ui.summary([("Same budget, better timing:", f"the best tested style ({best.lower()}) adds about ₹{gain_best:.1f} cr of sales a year."),
                ("Avoid very heavy bursts:", "they push channels into saturation, so the extra money brings back little."),
                ("Festival plans:", "start 2–3 weeks before the festival and keep weekly spend moderate."),
                ("Next:", "use the Budget planner’s festival-season option to set the budget for those weeks.")])
ui.next_link("/recommendations", "Next: Recommendations")
