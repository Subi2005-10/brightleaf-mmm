"""Page - Plan tracker: once a plan is live, compare actual sales with what the model forecast, and flag drift early."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import data, ui

ui.setup("tracker")
ui.header("Plan tracker: are we on track?", "Compare actual sales with the forecast each week or month, and catch drift early.")

with st.container(key="pad-tracker"), st.container(key="card-filter"):
    a, b = st.columns([1.4, 1], vertical_alignment="bottom")
    src = a.segmented_control("Actuals", ["Demo: Oct–Dec 2024 test weeks", "Upload my monthly actuals"], default="Demo: Oct–Dec 2024 test weeks",
                              key="tr_src") or "Demo: Oct–Dec 2024 test weeks"
    view = b.segmented_control("Show", ["Weekly", "Monthly"], default="Weekly", key="tr_view") or "Weekly"
    if src.startswith("Demo"):
        t = data.tracker_demo()
        ui.html('<div style="font-size:12.5px;color:#6B6B5E">Demo: the model never saw these 13 weeks, so its forecast against the real sales is a fair test of how tracking will work.</div>')
    else:
        up = st.file_uploader("CSV with columns: week_start (or month), forecast_sales_cr, actual_sales_cr; optional lo90, hi90, ad_spend_cr", type="csv")
        if up is None:
            st.stop()
        u = pd.read_csv(up)
        date_col = "week_start" if "week_start" in u else "month"
        t = pd.DataFrame({"week_start": pd.to_datetime(u[date_col]), "actual": u.actual_sales_cr, "predicted": u.forecast_sales_cr})
        t["lo90"] = u.lo90 if "lo90" in u else t.predicted * 0.92
        t["hi90"] = u.hi90 if "hi90" in u else t.predicted * 1.08
        t["ad_spend_cr"] = u.ad_spend_cr if "ad_spend_cr" in u else float("nan")

level, status, total_gap = data.tracker_status(t)
gap = (t.actual / t.predicted - 1) * 100
inside = ((t.actual >= t.lo90) & (t.actual <= t.hi90)).sum()
colr = {"good": ("#E3EFE0", "#1F4D2B"), "watch": ("#FBF0D2", "#6B5520"), "act": ("#FBE6EC", "#8E2E4D")}[level]

with st.container(key="pad-trackbody"):
    ui.html(f'<div style="display:inline-flex;align-items:center;gap:10px;padding:10px 16px;border-radius:999px;background:{colr[0]};color:{colr[1]};font-weight:700;font-size:16px;margin-bottom:14px">'
            f'● {status}<span style="font-weight:500;font-size:14px">Actual sales are {total_gap:+.1f}% vs forecast over {len(t)} {"weeks" if src.startswith("Demo") else "periods"}</span></div>')
    ui.kpi_row([
        ui.kpi(ui.GREEN, "Actual sales", f"₹{t.actual.sum():,.1f} cr", f"{len(t)} periods"),
        ui.kpi(ui.GOLD, "Forecast sales", f"₹{t.predicted.sum():,.1f} cr", "what the plan expected", "model estimate"),
        ui.kpi(ui.ROSE, "Gap", f"{total_gap:+.1f}%", "actual vs forecast"),
        ui.kpi(ui.BLUE, "Inside the forecast range", f"{inside} of {len(t)}", "periods within the 90% band"),
    ])
    ui.html('<div style="height:16px"></div>')
    left, right = st.columns([1.7, 1], gap="medium")
    tv = t.copy()
    if view == "Monthly":
        tv = t.groupby(t.week_start.dt.to_period("M")).agg(actual=("actual", "sum"), predicted=("predicted", "sum"), lo90=("lo90", "sum"),
                                                            hi90=("hi90", "sum"), ad_spend_cr=("ad_spend_cr", "sum")).reset_index()
        tv["week_start"] = tv.week_start.dt.to_timestamp()
    with left, st.container(key="card-white-track"):
        ui.title("Forecast vs actual", sub="Shaded band = the forecast’s 90% range. Dots outside the band turn rose.")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(tv.week_start) + list(tv.week_start[::-1]), y=list(tv.hi90) + list(tv.lo90[::-1]), fill="toself",
                                 fillcolor="rgba(242,193,78,0.22)", line=dict(width=0), name="forecast range", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=tv.week_start, y=tv.predicted, name="forecast", line=dict(color="#E0A526", width=2, dash="dash")))
        out = (tv.actual < tv.lo90) | (tv.actual > tv.hi90)
        fig.add_trace(go.Scatter(x=tv.week_start, y=tv.actual, name="actual", mode="lines+markers", line=dict(color=ui.GREEN, width=2),
                                 marker=dict(size=9, color=["#C2557A" if o else "#1F4D2B" for o in out]),
                                 hovertemplate="%{x|%d %b %Y}<br>₹%{y:.1f} cr<extra></extra>"))
        fig.update_yaxes(title="₹ cr")
        st.plotly_chart(ui.plotly_style(fig, 320), use_container_width=True, config={"displayModeBar": False})
    with right, st.container(key="card-cream-drift"):
        ui.title("Drift alerts")
        alerts = []
        worst = gap.idxmin()
        best = gap.idxmax()
        run = (gap < -5).astype(int).groupby((gap >= -5).cumsum()).cumsum().max()
        if run >= 3:
            alerts.append(ui.alert("act", f"Actuals more than 5% below forecast for <b>{run} periods in a row</b>: check distribution, prices and competitor activity."))
        if gap[worst] < -5:
            alerts.append(ui.alert("watch", f"Week of {t.week_start[worst]:%d %b}: sales <b>{gap[worst]:.1f}%</b> below forecast."))
        if gap[best] > 5:
            alerts.append(ui.alert("good", f"Week of {t.week_start[best]:%d %b}: sales <b>{gap[best]:+.1f}%</b> above forecast."))
        alerts.append(ui.alert(level, f"Overall: {status.lower()}, {total_gap:+.1f}% vs forecast; {inside} of {len(t)} periods inside the 90% range."))
        ui.html(f'<div style="display:flex;flex-direction:column;gap:8px">{"".join(alerts)}</div>')

    ui.html('<div style="height:16px"></div>')
    with st.container(key="card-green-tracktable"):
        ui.title(f"{view} detail")
        tbl = pd.DataFrame({"Period": tv.week_start.dt.strftime("%d %b %Y" if view == "Weekly" else "%b %Y"),
                            "Ad spend (₹ cr)": tv.ad_spend_cr.round(2), "Forecast (₹ cr)": tv.predicted.round(1), "Actual (₹ cr)": tv.actual.round(1),
                            "Gap": ((tv.actual / tv.predicted - 1) * 100).map(lambda v: f"{v:+.1f}%"),
                            "Status": [("🌹 outside range" if o else "🟢 inside range") for o in out]})
        st.dataframe(tbl, hide_index=True, use_container_width=True)

    ui.html('<div style="height:16px"></div>')
    ui.summary([("Status:", f"{status} ({total_gap:+.1f}% vs forecast)."),
                ("Range:", f"{inside} of {len(t)} periods fell inside the forecast’s 90% range."),
                ("How to use it:", "upload actuals each month; act when the chip turns gold or rose, before a whole quarter is lost.")])
ui.next_link("/model-checks", "Next: Model checks")
