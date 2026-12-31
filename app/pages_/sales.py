"""Page 2 - Sales story: what happened in 2022-24 (past data only, no model).

The filters drive the key numbers and the weekly chart; the rest of the page is the finished mockup.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import data, ui

FESTIVALS = {"All festivals": None, "Diwali": "fest_diwali", "Pre-Diwali": "fest_pre_diwali",
             "Dussehra / Navratri": "fest_dussehra_navratri", "Holi": "fest_holi", "Eid": "fest_eid",
             "Raksha Bandhan": "fest_raksha_bandhan", "Onam": "fest_onam", "Pongal": "fest_pongal",
             "Ganesh Chaturthi": "fest_ganesh", "Christmas / New Year": "fest_christmas_ny"}
SHOPS = {"All shops": "sales_value_cr", "Kirana": "sales_kirana_cr", "Modern trade": "sales_modern_trade_cr",
         "Quick commerce": "sales_quick_commerce_cr"}
WEEKS = ["All weeks", "Festival weeks", "IPL weeks", "E-com sale weeks", "Promo weeks", "Normal weeks"]
CHANNELS = {"All channels": None, **{v: f"{k}_spend_cr" for k, v in data.LABELS.items()}}


@st.cache_data(show_spinner=False)
def weekly():
    w = pd.read_csv(data.ROOT / "data/processed_data/brightleaf_mmm_weekly.csv", parse_dates=["week_start"])
    fest_cols = [c for c in w.columns if c.startswith("fest_")]
    w["festival"] = w[fest_cols].max(axis=1) > 0
    w["promo"] = w.instore_promo_spend_cr > 0
    w["normal"] = ~(w.festival | (w.ipl_season > 0) | (w.ecom_sale_event > 0) | w.promo)
    return w


ui.setup("sales")
ui.header("Sales story: what happened in 2022–24",
          "Weekly sales, shops, festivals and ad spend over three years. Past data only, no model.")

with st.container(key="pad-salesfilter"), st.container(key="card-filter"):
    f1, f2, f3, f4, f5 = st.columns(5)
    years = f1.selectbox("Year", ["All years", 2022, 2023, 2024])
    shop = f2.selectbox("Shop type", list(SHOPS))
    fest = f3.selectbox("Festival", list(FESTIVALS))
    wk = f4.selectbox("Week type", WEEKS)
    ch = f5.selectbox("Channel", list(CHANNELS))

# ---------- apply the filters ----------
w = weekly()
if years != "All years":
    w = w[w.week_start.dt.year == years]
col = SHOPS[shop]
pick = pd.Series(True, index=w.index)                 # weeks that match festival + week type
if FESTIVALS[fest]:
    pick &= w[FESTIVALS[fest]] > 0
pick &= {"All weeks": True, "Festival weeks": w.festival, "IPL weeks": w.ipl_season > 0,
         "E-com sale weeks": w.ecom_sale_event > 0, "Promo weeks": w.promo, "Normal weeks": w.normal}[wk]
sel = w[pick]
spend_cols = [c for c in w.columns if c.endswith("_spend_cr") and c != "instore_promo_spend_cr"]
spend = sel[CHANNELS[ch]] if CHANNELS[ch] else sel[spend_cols].sum(axis=1)


def kpi(colour, label, value, sub):
    return f"""<div style="background:#FFFFFF;border-top:4px solid {colour};border-radius:16px;padding:20px 22px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:4px;min-width:0">
<div style="font-size:14px;color:#4A5A4C">{label}</div>
<div style="font-family:'Baloo 2','Trebuchet MS',sans-serif;font-size:30px;font-weight:800;color:#1F4D2B">{value}</div>
<div style="font-size:13px;color:#4A5A4C">{sub}</div></div>"""


normal_avg = weekly().loc[lambda d: d.normal, col].mean()
lift = (sel[col].mean() / normal_avg - 1) * 100 if len(sel) else 0
period = "2022–24" if years == "All years" else str(years)
cards = (kpi("#4FAE5C", f"Sales, {period}", f"₹{sel[col].sum():,.0f} cr", f"{len(sel)} weeks · {shop.lower()}")
         + kpi("#F2C14E", "Average week", f"₹{sel[col].mean():.1f} cr" if len(sel) else "–", "in the weeks picked")
         + kpi("#F2A7B8", "vs a normal week", f"{lift:+.0f}%" if len(sel) else "–", f"normal week ₹{normal_avg:.1f} cr")
         + kpi("#5B8DB8", f"Ad spend · {ch.lower()}", f"₹{spend.sum():,.0f} cr", "in the weeks picked"))

with st.container(key="pad-sales"):
    ui.html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:22px">{cards}</div>')
    with st.container(key="card-rose"):
        title = "Sales grew every year, and festivals drive the peaks" if len(sel) == len(w) else \
            f"{len(sel)} weeks picked: average ₹{sel[col].mean():.1f} cr, {lift:+.0f}% vs a normal week" if len(sel) else "No weeks match these filters"
        ui.html(f"<h2 style=\"margin:0;padding:0;font-family:'Baloo 2',sans-serif;font-size:24px;color:#1F4D2B\">{title}</h2>")
        fig = go.Figure()
        for yr in sorted(w.week_start.dt.year.unique()):            # green bands = IPL seasons
            ipl = w[(w.week_start.dt.year == yr) & (w.ipl_season > 0)]
            if len(ipl):
                fig.add_vrect(x0=ipl.week_start.min(), x1=ipl.week_start.max(), fillcolor="#DDE8D8", opacity=0.6, line_width=0, layer="below")
        fig.add_trace(go.Scatter(x=w.week_start, y=w[col], mode="lines", line=dict(color="#1F4D2B", width=2),
                                 name="weekly sales", hovertemplate="%{x|%d %b %Y}<br>₹%{y:.1f} cr<extra></extra>"))
        marks = sel if len(sel) < len(w) else w[w.festival]
        fig.add_trace(go.Scatter(x=marks.week_start, y=marks[col], mode="markers",
                                 marker=dict(color="#E0A526", size=8, line=dict(color="#FFFFFF", width=1)),
                                 name="weeks picked" if len(sel) < len(w) else "festival weeks",
                                 hovertemplate="%{x|%d %b %Y}<br>₹%{y:.1f} cr<extra></extra>"))
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter", size=12, color="#3F4A41"),
                          legend=dict(orientation="h", y=1.08, x=0), yaxis=dict(title="₹ cr / week", gridcolor="#EEE8D8"))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        ui.html('<div style="font-size:13px;color:#4A5A4C">Gold dots are the weeks your filters pick (festival weeks when nothing is filtered); green bands are IPL seasons. Hover for each week.</div>')

ui.mockup("sales_rest")
