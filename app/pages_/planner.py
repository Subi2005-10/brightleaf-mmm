"""Page 5 - Budget planner: type any budget, get the best split, the extra sales and how sure we are.

Every number comes from a live optimiser run for the typed budget (about 1 second, then cached).
"""
import pandas as pd
import streamlit as st

from app import data, ui
from app.data import COLORS, LABELS

ui.setup("planner")
ui.header("Budget planner: the best split for any budget",
          "Pick any budget and see the best split, how much more it sells, and how sure we are.")

TODAY = data.optimise()["total_budget_cr"]
BALOO = "font-family:'Baloo 2','Trebuchet MS',sans-serif"
H2 = f"margin:0;padding:0;{BALOO};font-size:24px;line-height:1.2"
QUICK = [80.0, 95.0, TODAY, 120.0, 150.0, 200.0]

if "budget" not in st.session_state:
    st.session_state.budget = TODAY

# ---------- 1. budget box ----------
with st.container(key="pad-budget"):
    with st.container(key="card-budget"):
        ui.html(f'<div style="display:flex;justify-content:space-between;align-items:baseline;padding-bottom:6px">'
                f'<h2 style="{H2};color:#1F4D2B">Your yearly ad budget</h2><span style="font-size:14px;color:#4A5A4C">Today: ₹{TODAY:.1f} cr</span></div>')
        c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
        budget = c1.number_input("Type any budget (₹ cr a year)", min_value=1.0, max_value=10000.0, step=5.0, format="%.1f", key="budget")
        def use_quick():                      # runs before the widgets, so it may set the budget box
            if st.session_state.quick:
                st.session_state.budget = st.session_state.quick
        c2.segmented_control("Quick picks", QUICK, format_func=lambda v: f"₹{v:g} cr", key="quick", on_change=use_quick)
        far = abs(budget / TODAY - 1) > 0.30
        note = (f"More than 30% away from today’s ₹{TODAY:.1f} cr: outside what the model has seen, so treat it as a rough guide."
                if far else "Close to today’s budget: the model has seen spending like this.")
        ui.html(f'<div style="font-size:14px;color:{"#B0435F" if far else "#4A5A4C"};padding-top:4px">{note}</div>')

with st.spinner("Finding the best split…"):
    r = data.optimise(round(budget, 1))

now, rec, gain = r["media_sales_current_mix_cr"], r["media_sales_recommended_cr"], r["incremental_sales_cr"]
lo, hi, prob = r["incremental_sales_cr_5"], r["incremental_sales_cr_95"], r["prob_gain"] * 100
chans = r["channels"]
moved = sum(c["current_mix_cr"] - c["recommended_cr"] for c in chans if c["recommended_cr"] < c["current_mix_cr"])


def kpi(colour, label, value, sub):
    return f"""<div style="background:#FFFFFF;border-top:4px solid {colour};border-radius:14px;padding:14px 16px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:4px">
<span style="font-size:13px;color:#4A5A4C">{label}</span><span style="{BALOO};font-size:28px;font-weight:800;color:#1F4D2B;line-height:1.1">{value}</span>
<span style="font-size:13px;color:#4A5A4C">{sub}</span></div>"""


# ---------- 2. KPI cards + 3. plan table ----------
rows = ""
for c in chans:
    ch, cur, new, chg = c["channel"], c["current_mix_cr"], c["recommended_cr"], c["change_pct"]
    col = "#2E7D46" if chg >= 0 else "#C2546E"
    rows += f"""<div style="display:grid;grid-template-columns:1.3fr 1fr 1fr 1.6fr;gap:10px;align-items:center;padding:10px 4px;border-top:1px solid rgba(31,77,43,0.12);font-size:16px">
<span style="display:flex;align-items:center;gap:8px;font-weight:600;color:#1A1A1A"><span style="width:12px;height:12px;border-radius:3px;background:{COLORS[ch]};display:inline-block"></span>{LABELS[ch]}</span>
<span style="color:#4A5A4C">₹{cur:.1f} cr</span><span style="font-weight:700;color:#1F4D2B">₹{new:.1f} cr</span>
<span style="display:flex;align-items:center;gap:8px"><span style="height:14px;width:{abs(chg) * 2.4:.0f}px;border-radius:4px;background:{col};display:inline-block"></span><b style="color:{col}">{chg:+.0f}%</b></span></div>"""
losers = " and ".join(LABELS[c["channel"]] for c in chans if c["change_pct"] < 0) or "no channel"
winners = ", ".join(LABELS[c["channel"]] for c in chans if c["change_pct"] > 0)

with st.container(key="pad-plan"):
    ui.html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:22px">'
            + kpi("#4FAE5C", "Sales from ads, today’s split", f"₹{now:.1f} cr", "same budget, old way")
            + kpi("#F2C14E", "Sales from ads, better split", f"₹{rec:.1f} cr", f"+₹{gain:.1f} cr more")
            + kpi("#F2A7B8", "Likely extra sales", (f"₹{lo:.1f}–{hi:.1f} cr" if lo >= 0 else f"−₹{-lo:.1f} to ₹{hi:.1f} cr"), "90% range")
            + kpi("#5B8DB8", "₹ back per ₹1", f"₹{rec / budget:.2f}", f"vs ₹{now / budget:.2f} with today’s split")
            + kpi("#1F4D2B", "Chance it wins", f"{prob:.0f}%", "of 4,000 model runs") + "</div>")
    with st.container(key="card-green"):
        t1, t2 = st.columns([4, 1], vertical_alignment="center")
        t1.markdown(f'<h2 style="{H2};color:#1F4D2B">Move ₹{moved:.1f} cr from {losers} to {winners}</h2>', unsafe_allow_html=True)
        plan = pd.DataFrame([{"channel": LABELS[c["channel"]], "today_split_cr": c["current_mix_cr"],
                              "recommended_cr": c["recommended_cr"], "change_pct": c["change_pct"]} for c in chans])
        t2.download_button("Download this plan ↓", plan.to_csv(index=False), f"brightleaf_plan_{budget:g}cr.csv", "text/csv", type="primary")
        ui.html(f"""<p style="margin:0 0 6px;font-size:15px;color:#3F4A41">The plan to hand to the media agency. Each channel moves at most 30% from today’s mix.</p>
<div style="display:grid;grid-template-columns:1.3fr 1fr 1fr 1.6fr;gap:10px;padding:0 4px;font-size:13px;font-weight:700;color:#4A5A4C"><span>Channel</span><span>Today’s split</span><span>Recommended</span><span>Change</span></div>{rows}""")

# ---------- 4. why + extra sales at different budgets ----------
BARS = [60.0, 80.0, 95.0, TODAY, 120.0, 150.0, 200.0]
gains = [data.optimise(b)["incremental_sales_cr"] for b in BARS]
near = min(range(len(BARS)), key=lambda i: abs(BARS[i] - budget))
bars = "".join(f"""<div style="flex:1 1 0;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:4px;min-width:0">
<span style="font-size:13px;font-weight:700;color:#1F4D2B">+₹{g:.1f}</span><div style="width:70%;height:{g / 14 * 150:.0f}px;border-radius:6px 6px 0 0;background:{'#F2C14E' if i == near else '#1F4D2B'}"></div>
<span style="font-size:12px;color:#4A5A4C;white-space:nowrap">₹{b:g} cr</span></div>""" for i, (b, g) in enumerate(zip(BARS, gains)))

ui.html(f"""<div style="padding:22px 48px 48px;display:flex;flex-direction:column;gap:22px;max-width:1180px">
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:20px">
<section style="background:#FBF3DC;border:1px solid #EBD9A6;border-radius:16px;padding:20px 22px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:10px">
<h2 style="{H2};color:#1F4D2B">Why this plan works</h2>
<ul style="margin:0;padding-left:20px;display:flex;flex-direction:column;gap:10px;font-size:16px;line-height:1.45;color:#3F4A41">
<li><b>TV is already full:</b> its next ₹1 brings back less than it costs.</li>
<li><b>Retail media, YouTube and Meta still have room:</b> their next ₹1 still brings back more than ₹1 after the move.</li>
<li><b>Small, safe steps:</b> no channel moves more than 30%, so we stay close to what the data has seen.</li>
<li><b>Same money, more sales:</b> nothing extra to spend.</li></ul></section>
<section style="background:radial-gradient(ellipse 420px 200px at 88% 12%, rgba(242,167,184,0.30), rgba(242,167,184,0) 70%), #FFFFFF;border:1px solid #F2C4D1;border-radius:16px;padding:20px 22px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:10px">
<h2 style="{H2};color:#9E3A5C">Whatever the budget, the better split adds about ₹12–13 cr</h2>
<p style="margin:0;font-size:15px;color:#3F4A41">Extra sales a year from splitting the same budget better. Gold = closest to your budget.</p>
<div style="display:flex;gap:8px;align-items:flex-end;height:200px;padding-top:10px;border-bottom:1px solid #E7E2D3">{bars}</div>
<p style="margin:0;font-size:15px;color:#1F4D2B">At <b>₹{budget:.1f} cr</b>, the better split adds <b>₹{gain:.1f} cr</b> a year, with no extra spend.</p></section></div>
<section style="background:#1F4D2B;border-radius:16px;padding:22px 24px;box-shadow:0 2px 10px rgba(31,77,43,0.07);display:flex;flex-direction:column;gap:12px">
<h2 style="{H2};color:#F2C14E">What this page tells us</h2>
<ol style="margin:0;padding-left:22px;display:flex;flex-direction:column;gap:10px;font-size:16px;line-height:1.45;color:#FBFAF4">
<li><b>Same budget, more sales:</b> at ₹{budget:.1f} cr, the better split brings ₹{gain:.1f} cr more sales a year.</li>
<li><b>The move is simple:</b> less {losers}, more {winners}.</li>
<li><b>We are fairly sure:</b> the new split wins in {prob:.0f}% of model runs.</li>
<li><b>Saving is possible too:</b> ₹95 cr with the better split sells almost as much as today’s ₹{TODAY:.1f} cr.</li></ol>
<p style="margin:0;font-size:15px;color:#E9E4CF">So what should we do first, and what should we watch out for? The next page sums it up.</p></section>
<a href="/recommendations" target="_self" style="align-self:flex-start;display:flex;align-items:center;min-height:48px;padding:0 22px;border-radius:12px;background:#1F4D2B;color:#FBFAF4;font-weight:600;text-decoration:none">Next: Recommendations →</a>
</div>""")
