"""Page 1 - Home: the big idea, where the money moves, why to trust it, ads' share of sales, and a what-if."""
from app import data, ui
from app.data import LABELS

ui.setup("home")

# ---------- numbers (all from the model) ----------
now = data.optimise()                      # today's budget, best split
low = data.optimise(95.0)                  # what-if: ₹95 cr
roi = {r["channel"]: r["roi"] for r in data.roi()}
mape, inside, weeks = data.holdout_check()
hits, tests = data.lift_tests_matched()
mix = data.sales_breakdown()
yrs = data.yearly_sales()

budget = now["total_budget_cr"]
cur, rec, gain = now["media_sales_current_mix_cr"], now["media_sales_recommended_cr"], now["incremental_sales_cr"]
lo, hi, prob = now["incremental_sales_cr_5"], now["incremental_sales_cr_95"], now["prob_gain"] * 100
moves = {c["channel"]: c["recommended_cr"] - c["current_mix_cr"] for c in now["channels"]}
shifted = sum(v for v in moves.values() if v > 0)

ui.header("From marketing data to budget decisions",
          f"How Brightleaf's ₹{budget:.1f} cr a year of media turns into sales, and how to spend it better.")

from app import home_top  # noqa: E402  (filters, KPIs, chart, alerts)
home_top.render(now, roi, mape, hits, tests)

CARD = "border-radius:18px;box-shadow:0 2px 10px rgba(31,77,43,0.07)"
BALOO = "font-family:'Baloo 2','Trebuchet MS',sans-serif"
ROSE_GLOW = "radial-gradient(ellipse 420px 240px at 22% 48%, rgba(242,167,184,0.32), rgba(242,167,184,0) 70%), #FFFFFF"

# ---------- 1. the big idea ----------
w_cur = cur / rec * 82                     # bar widths in % of the space
w_gain = gain / rec * 82
big_idea = f"""
<section style="{CARD};background:{ROSE_GLOW};padding:32px 36px;display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:28px;align-items:center">
<div style="display:flex;flex-direction:column;gap:10px">
<div style="font-size:13px;font-weight:700;letter-spacing:2px;color:#8A5A12">THE BIG IDEA · MODEL ESTIMATE</div>
<div style="{BALOO};font-size:72px;line-height:0.95;font-weight:800;color:#1F4D2B">+₹{gain:.1f} cr</div>
<div style="font-size:20px;line-height:1.4;color:#1A1A1A">more sales every year, with the <b>same ₹{budget:.1f} cr</b> ad budget, just split better.</div>
<div style="font-size:14px;color:#4A5A4C">90% range ₹{lo:.1f}–{hi:.1f} cr · the new split wins in {prob:.0f}% of 4,000 model runs</div>
</div>
<div style="display:flex;flex-direction:column;gap:10px">
<div style="font-size:14px;font-weight:700;color:#1F4D2B">Sales created by ads, per year</div>
<div style="font-size:14px;color:#3F4A41;margin-top:8px">Today's split</div>
<div style="display:flex;align-items:center;gap:10px"><div style="width:{w_cur:.1f}%;height:34px;border-radius:6px;background:#A9B9A6"></div><div style="font-size:16px;font-weight:700;color:#3F4A41">₹{cur:.1f} cr</div></div>
<div style="font-size:14px;font-weight:600;color:#1F4D2B;margin-top:8px">New split, same budget</div>
<div style="display:flex;align-items:center;gap:10px"><div style="display:flex;width:{w_cur + w_gain:.1f}%"><div style="flex:{cur} 1 0;height:34px;background:#1F4D2B;border-radius:6px 0 0 6px"></div><div style="flex:{gain} 1 0;height:34px;background:#E0A526;border-radius:0 6px 6px 0"></div></div><div style="font-size:16px;font-weight:800;color:#1F4D2B">₹{rec:.1f} cr</div></div>
<div style="padding-left:{w_cur - 4:.1f}%;font-size:12px;font-weight:700;color:#9A6B00;white-space:nowrap">extra from the better split</div>
</div>
</section>"""

# ---------- 2. where the money moves + trust cards ----------
biggest = max(abs(v) for v in moves.values())
rows = ""
for ch in sorted(moves, key=lambda c: -roi[c]):
    v = moves[ch]
    w = abs(v) / biggest * 190
    label = f'<div style="text-align:right;padding-right:12px"><div style="font-size:15px;font-weight:700;color:#1A1A1A">{LABELS[ch]}</div><div style="font-size:13px;color:#4A5A4C">₹{roi[ch]:.2f} back per ₹1</div></div>'
    if v >= 0:
        left = '<div style="height:44px"></div>'
        right = f'<div style="display:flex;align-items:center;gap:8px;height:44px;border-left:2px solid #1F4D2B"><div style="width:{w:.0f}px;height:26px;border-radius:5px;background:#2E7D46"></div><div style="font-size:14px;font-weight:700;color:#2E7D46">+₹{v:.1f} cr</div></div>'
    else:
        inside_txt = w > 90
        text = f'−₹{abs(v):.1f} cr'
        bar_txt = f'<div style="font-size:14px;font-weight:700;color:#FFFFFF">{text}</div>' if inside_txt else ""
        out_txt = "" if inside_txt else f'<div style="font-size:14px;font-weight:700;color:#C2546E">{text}</div>'
        left = f'<div style="display:flex;justify-content:flex-end;align-items:center;gap:8px;height:44px">{out_txt}<div style="width:{w:.0f}px;height:26px;border-radius:5px;background:#C2546E;display:flex;align-items:center;padding-left:10px;box-sizing:border-box">{bar_txt}</div></div>'
        right = '<div style="height:44px;border-left:2px solid #1F4D2B"></div>'
    rows += f'<div style="display:grid;grid-template-columns:150px 210px 200px;align-items:center">{label}{left}{right}</div>'


def trust(colour, big, small):
    return f"""<div style="background:#FFFFFF;border-radius:16px;padding:18px 20px;box-shadow:0 2px 10px rgba(31,77,43,0.07);border-top:4px solid {colour};display:flex;align-items:center;gap:14px;flex:1 1 0">
<span style="flex:none;width:32px;height:32px;border-radius:50%;background:#1F4D2B;color:#FBFAF4;display:flex;align-items:center;justify-content:center;font-weight:800">✓</span>
<div style="display:flex;flex-direction:column;gap:2px"><div style="{BALOO};font-size:26px;font-weight:800;color:#1F4D2B;line-height:1.1">{big}</div><div style="font-size:14px;color:#4A5A4C">{small}</div></div></div>"""


money = f"""
<div style="display:flex;flex-wrap:wrap;gap:20px;align-items:stretch">
<section style="{CARD};background:#DDE8D8;padding:26px 32px;display:flex;flex-direction:column;gap:10px;flex:1 1 560px;min-width:0">
<h2 style="margin:0;padding:0;{BALOO};font-size:26px;font-weight:700;color:#1F4D2B">Where the money moves</h2>
<div style="font-size:15px;color:#3F4A41">₹{shifted:.1f} cr shifts from the channels that pay back least to the ones that pay back most.</div>
<div style="display:flex;flex-direction:column;gap:4px">
<div style="display:grid;grid-template-columns:150px 210px 200px;align-items:end;font-size:13px;font-weight:700"><div style="font-size:12px;font-weight:400;color:#4A5A4C">Channel · sales back per ₹1</div><div style="text-align:right;padding-right:10px;color:#B0435F">← spend less</div><div style="padding-left:10px;color:#2E7D46">spend more →</div></div>
{rows}
</div>
</section>
<aside style="flex:1 1 260px;max-width:320px;display:flex;flex-direction:column;gap:14px">
{trust("#4FAE5C", f"{prob:.0f}% chance", "the new split beats today's")}
{trust("#F2C14E", f"{mape:.1f}% error", f"on {weeks} weeks the model never saw")}
{trust("#F2A7B8", f"{hits} of {tests}", "real-world lift tests matched")}
</aside>
</div>"""

# ---------- 3. ads made X% of all sales ----------
total = sum(mix.values())
ads = sum(mix[c] for c in LABELS)
parts = [("Base demand", mix["base"], "#C9BFA3"), ("Events & promos", mix["events"], "#E3C77E")] + \
        [(LABELS[c], mix[c], data.COLORS[c]) for c in LABELS]
bar = "".join(f'<div title="{n}: ₹{v:,.0f} cr" style="flex:{v:.1f} 1 0;height:30px;background:{col}"></div>' for n, v, col in parts)
legend = "".join(f'<div style="display:flex;align-items:center;gap:6px;font-size:13px;color:#3F4A41"><span style="width:12px;height:12px;border-radius:3px;background:{col};display:inline-block"></span>{n} <b style="color:#1A1A1A">{v / total * 100:.1f}%</b></div>' for n, v, col in parts)
share = f"""
<section style="{CARD};background:radial-gradient(ellipse 460px 200px at 12% 20%, rgba(242,167,184,0.30), rgba(242,167,184,0) 70%), #FFFFFF;border:1px solid #F2C4D1;padding:24px 32px;display:flex;flex-direction:column;gap:14px">
<div style="display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:8px 20px">
<h2 style="margin:0;padding:0;{BALOO};font-size:26px;font-weight:700;color:#9C2F52">Ads made {ads / total * 100:.1f}% of all sales</h2>
<div style="font-size:15px;color:#3F4A41">₹{ads:,.0f} cr of ₹{total:,.0f} cr in 2022–24 came from the five ad channels; most sales would happen anyway.</div>
</div>
<div style="display:flex;gap:2px;border-radius:8px;overflow:hidden">{bar}</div>
<div style="display:flex;flex-wrap:wrap;gap:8px 20px">{legend}</div>
</section>"""

# ---------- 4. what if + sales growth ----------
saved = budget - low["total_budget_cr"]
low_sales = low["media_sales_recommended_cr"]
below = (cur - low_sales) / cur * 100
top = yrs.sales_value_cr.max()
bars, prev = "", None
for i, (yr, r) in enumerate(yrs.iterrows()):
    growth = f"+{(r.sales_value_cr / prev - 1) * 100:.1f}%" if prev else ""
    colour = "#F2C14E" if i == len(yrs) - 1 else "#F1E6C8"
    bars += f"""<div style="flex:1 1 0;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:6px;min-width:0">
<div style="font-size:13px;font-weight:700;color:#8FD19E;min-height:18px">{growth}</div>
<div style="font-size:15px;font-weight:700;color:#FBFAF4">₹{r.sales_value_cr:,.0f} cr</div>
<div style="width:70%;max-width:90px;height:{r.sales_value_cr / top * 130:.0f}px;border-radius:8px 8px 0 0;background:{colour}"></div>
<div style="font-size:14px;color:#E9E4CF">{yr}</div></div>"""
    prev = r.sales_value_cr
two_yr = (yrs.sales_value_cr.iloc[-1] / yrs.sales_value_cr.iloc[0] - 1) * 100
qc0, qc1 = yrs.qc_share.iloc[0], yrs.qc_share.iloc[-1]

what_if = f"""
<section style="background:#1F4D2B;border-radius:18px;padding:30px 34px;box-shadow:0 4px 16px rgba(31,77,43,0.18);display:flex;flex-wrap:wrap;gap:28px;align-items:center;color:#FBFAF4">
<div style="flex:1 1 340px;display:flex;flex-direction:column;gap:10px;min-width:0">
<div style="font-size:13px;font-weight:700;letter-spacing:2px;color:#F2C14E">WHAT IF?</div>
<h2 style="margin:0;padding:0;{BALOO};font-size:30px;line-height:1.1;font-weight:800;color:#FBFAF4">Spend ₹{saved:.1f} cr less, sell almost as much.</h2>
<div style="font-size:16px;line-height:1.45;color:#E9E4CF">With the better split, ₹{low['total_budget_cr']:.0f} cr of ads brings in ₹{low_sales:.1f} cr of sales, only about {below:.0f}% below today's ₹{cur:.1f} cr from ₹{budget:.1f} cr.</div>
<a href="/budget-planner" target="_self" style="align-self:flex-start;display:inline-flex;align-items:center;min-height:48px;padding:0 22px;margin-top:8px;border-radius:12px;background:#F2C14E;color:#1F4D2B;font-weight:700;font-size:16px;text-decoration:none">Find the best split for any budget →</a>
</div>
<div style="flex:1 1 360px;display:flex;flex-direction:column;gap:12px;min-width:0;background:rgba(251,250,244,0.08);border:1px solid rgba(251,250,244,0.3);border-radius:16px;padding:20px 22px">
<div style="{BALOO};font-size:22px;font-weight:800;line-height:1.2;color:#FBFAF4">Sales grew {two_yr:.0f}% in two years, while ad spend stayed flat at ₹{budget:.1f} cr.</div>
<div style="display:flex;gap:10px;align-items:flex-end;min-height:200px">{bars}</div>
<div style="font-size:13px;color:#E9E4CF">Quick commerce grew from {qc0:.0f}% to {qc1:.0f}% of sales. A smarter split keeps the growth going.</div>
</div>
</section>"""

ui.html(f"""<div style="padding:26px 40px 44px;display:flex;flex-direction:column;gap:24px;max-width:1240px">
{big_idea}{money}{share}{what_if}</div>""")
