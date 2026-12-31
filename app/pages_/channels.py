"""Page 4 - Channel performance: which ads earn their money.

Static parts come from the mockup; the two middle cards are live:
- each channel's real saturation curve (pick a channel, move its spend),
- share of ad money vs share of ad-driven sales (tap a channel).
"""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from app import data, ui
from app.data import COLORS, LABELS

ui.setup("channels")
ui.header("Channel performance: which ads earn their money", "Return per ₹1 with 90% ranges, checked against lift tests.")
ui.mockup("channels_top")

curves = {c["channel"]: c for c in data.curves()}
roi = {r["channel"]: r for r in data.roi()}
H2 = "margin:0;padding:0;font-family:'Baloo 2',sans-serif;font-size:24px;line-height:1.2"

with st.container(key="pad-ch"):
    left, right = st.columns(2, gap="medium")

    # ---------- card 1: real saturation curve per channel ----------
    with left, st.container(key="card-cream"):
        ui.html(f'<div style="display:flex;flex-direction:column;gap:6px;padding-bottom:14px"><h2 style="{H2};color:#1F4D2B">Every channel fills up at its own point; TV is already full</h2>'
                '<div style="font-size:15px;line-height:1.45;color:#3F4A41">Like watering a plant: the first glass helps a lot, later glasses spill. '
                'Pick a channel and move its spend to see what the next ₹1 earns.</div></div>')
        a, b = st.columns([1, 2])
        ch = a.selectbox("Channel", list(LABELS), format_func=LABELS.get)
        c = curves[ch]
        x, y = np.array(c["spend_cr"]), np.array(c["sales_cr"])
        spend = b.slider("Yearly spend (₹ cr)", 0.0, float(x[-1]), float(c["current_spend_cr"]), 0.5)
        sales_now = float(np.interp(spend, x, y))
        step = x[1] - x[0]
        next_roi = float((np.interp(spend + step / 2, x, y) - np.interp(max(spend - step / 2, 0), x, y)) / step)
        rec = {r["channel"]: r["recommended_cr"] for r in data.optimise()["channels"]}[ch]

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=np.r_[x, x[::-1]], y=np.r_[c["sales_cr_95"], c["sales_cr_5"][::-1]], fill="toself",
                                 fillcolor="rgba(120,120,100,0.15)", line=dict(width=0), hoverinfo="skip", name="90% range"))
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color=COLORS[ch], width=3), name="sales from this channel",
                                 hovertemplate="spend ₹%{x:.1f} cr<br>sales ₹%{y:.1f} cr<extra></extra>"))
        for sx, name, fill in [(c["current_spend_cr"], "today", "#FFFFFF"), (rec, "recommended", "#F2C14E")]:
            fig.add_trace(go.Scatter(x=[sx], y=[np.interp(sx, x, y)], mode="markers", name=f"{name} ₹{sx:.1f} cr",
                                     marker=dict(size=11, color=fill, line=dict(color="#1F4D2B", width=2))))
        fig.add_trace(go.Scatter(x=[spend], y=[sales_now], mode="markers", name="your spend",
                                 marker=dict(size=14, color=COLORS[ch], line=dict(color="#FFFFFF", width=2))))
        fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font=dict(family="Inter", size=12, color="#3F4A41"), legend=dict(orientation="h", y=-0.15),
                          xaxis=dict(ticksuffix=" cr", tickprefix="₹"), yaxis=dict(title="sales, ₹ cr a year", gridcolor="#EEE2BE"))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        verdict = ("Still on the steep part: room to spend more." if next_roi >= 1.5 else
                   "Flattening: each extra ₹1 barely pays back." if next_roi >= 1 else
                   "Flat part: the next ₹1 earns back less than it costs.")
        ui.html(f'<p style="margin:0;font-size:16px;line-height:1.45;color:#1F4D2B">At ₹{spend:.1f} cr, {LABELS[ch]} brings in about '
                f'<b>₹{sales_now:.1f} cr</b> of sales, and the next ₹1 brings back <b>₹{next_roi:.2f}</b>. {verdict}</p>')

    # ---------- card 2: share of money vs share of sales ----------
    with right, st.container(key="card-rose"):
        spend3 = {k: v["spend_cr_3yr"] for k, v in roi.items()}
        made3 = {k: v["sales_created_cr_3yr"] for k, v in roi.items()}
        m_share = {k: v / sum(spend3.values()) * 100 for k, v in spend3.items()}
        s_share = {k: v / sum(made3.values()) * 100 for k, v in made3.items()}
        ui.html(f'<div style="display:flex;flex-direction:column;gap:6px;padding-bottom:14px"><h2 style="{H2};color:#9E3A5C">TV takes {m_share["tv"]:.0f}% of the money but brings only {s_share["tv"]:.0f}% of ad sales</h2>'
                '<div style="font-size:15px;line-height:1.45;color:#3F4A41">Where our ad money goes vs where ad-driven sales come from. Tap a channel.</div></div>')
        pick = st.segmented_control("Channel", list(LABELS), format_func=LABELS.get, default="tv", label_visibility="collapsed") or "tv"
        rows = ""
        for k in LABELS:
            on = k == pick
            rows += f"""<div style="display:grid;grid-template-columns:96px 1fr;gap:10px;align-items:center;padding:6px 8px;border-radius:10px;background:{'#FBEFF3' if on else 'transparent'};opacity:{1 if on else 0.75}">
<span style="font-size:14px;font-weight:600;color:#1F4D2B">{LABELS[k]}</span>
<div style="display:flex;flex-direction:column;gap:4px">
<div style="display:flex;align-items:center;gap:6px"><div style="height:12px;width:{m_share[k] * 1.9:.0f}%;background:#CFC6A8;border-radius:4px"></div><span style="font-size:12px;color:#6B6B5E">{m_share[k]:.0f}%</span></div>
<div style="display:flex;align-items:center;gap:6px"><div style="height:12px;width:{s_share[k] * 1.9:.0f}%;background:{COLORS[k]};border-radius:4px"></div><span style="font-size:12px;font-weight:600;color:#1F4D2B">{s_share[k]:.0f}%</span></div>
</div></div>"""
        diff = s_share[pick] - m_share[pick]
        verdict = ("It earns more than its share: worth giving it more." if diff >= 3 else
                   "It earns less than its share: a place to save money." if diff <= -3 else "It earns about its share.")
        ui.html(f"""<div style="display:flex;gap:16px;font-size:12px;color:#3F4A41;margin:4px 0"><span>▮ <span style="color:#A89F80">share of ad money</span></span><span>▮ share of ad-driven sales</span></div>
<div style="display:flex;flex-direction:column;gap:4px">{rows}</div>
<p style="margin:8px 0 0;padding:12px 14px;border-radius:10px;background:#FBEFF3;font-size:16px;line-height:1.45;color:#1F4D2B">
{LABELS[pick]} gets {m_share[pick]:.0f}% of our ad money and brings {s_share[pick]:.0f}% of ad-driven sales. {verdict}</p>
<p style="margin:6px 0 0;font-size:12px;color:#6B6B5E">Money and sales over 2022–24 (₹{sum(spend3.values()):.0f} cr spent, ₹{sum(made3.values()):.0f} cr of sales created by ads).</p>""")

ui.mockup("channels_bottom")
