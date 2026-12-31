"""Data explorer (EDA): what the dataset shows about trends, festivals, promotions, shop types, ad spend, price and distribution.

Past data only. Every chart follows the filters at the top; each tab ends with a note written from the numbers shown.
"""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app import data, ui
from app.data import COLORS, LABELS

ui.setup("explorer")
ui.header("Data explorer: what our data shows", "Three years of weekly sales, festivals, promotions, shops, ad spend and prices. Past data only, no model.")

w = data.weekly()
SHOP_COLS = {k: v for k, v in data.SHOPS.items() if k != "All shops"}
SHOP_COLORS = {"Kirana": "#C9BFA3", "Modern trade": "#9FB49A", "Quick commerce": "#D7638A"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def note(text):
    ui.html(f'<div style="margin-top:6px;padding:11px 14px;border-radius:10px;background:#FBF3DC;border:1px solid #EBD9A6;font-size:14px;line-height:1.5;color:#3F4A41">'
            f'<b style="color:#1F4D2B">Analyst note · </b>{text}</div>')


def chart(fig, h=320):
    st.plotly_chart(ui.plotly_style(fig, h), use_container_width=True, config={"displayModeBar": False})


with st.container(key="pad-explorer"):
    with st.container(key="card-filter"):
        c1, c2, c3 = st.columns([1.15, 1, 1], vertical_alignment="bottom")
        year = c1.segmented_control("Year", data.YEARS, default="All 3 years", key="ex_year") or "All 3 years"
        shop = c2.selectbox("Shop type", list(data.SHOPS), key="ex_shop")
        ch = c3.selectbox("Ad channel", ["All channels"] + list(LABELS), format_func=lambda c: LABELS.get(c, c), key="ex_ch")
        part = st.segmented_control("Part of year", data.PARTS, default="Whole year", key="ex_part") or "Whole year"

    _m, period = data.period_mask(w, year, part)
    sel = w[_m].copy()
    col = data.SHOPS[shop]
    normal_avg = sel.loc[sel.normal, col].mean() if sel.normal.any() else sel[col].mean()
    ui.html('<div style="height:14px"></div>')

    tabs = st.tabs(["Trends & seasons", "Festivals", "Promotions", "Shop types", "Ad spend", "Price, distribution & competition"])

    # ---------- 1. trends and seasons ----------
    with tabs[0]:
        a, b = st.columns([1.5, 1], gap="medium")
        with a, st.container(key="card-white-trend"):
            ui.title(f"Weekly sales · {shop.lower()}", sub="Gold dots are festival weeks, pink dots are promotion weeks.")
            fig = go.Figure(go.Scatter(x=sel.week_start, y=sel[col], line=dict(color=ui.GREEN, width=2), name="weekly sales",
                                       hovertemplate="%{x|%d %b %Y}<br>₹%{y:.1f} cr<extra></extra>"))
            for flag, colr, nm in [("festival", "#E0A526", "festival week"), ("promo", "#D7638A", "promotion week")]:
                p = sel[sel[flag]]
                fig.add_trace(go.Scatter(x=p.week_start, y=p[col], mode="markers", name=nm, marker=dict(color=colr, size=7)))
            fig.update_yaxes(title="₹ cr / week")
            chart(fig)
        with b, st.container(key="card-cream-season"):
            heat = w.pivot_table(index="year", columns="month", values=col, aggfunc="sum").reindex(columns=range(1, 13))
            ui.title("Sales by month and year", sub="Darker = higher sales (₹ cr in the month).")
            fig = px.imshow(heat.values, x=MONTHS, y=[str(y) for y in heat.index], color_continuous_scale=["#FBE6EC", "#F2C14E", "#1F4D2B"],
                            aspect="auto", text_auto=".0f")
            fig.update_layout(coloraxis_showscale=False)
            chart(fig, 260)
        best = heat.mean().idxmax()
        yoy = heat.sum(axis=1)
        note(f"{MONTHS[best - 1]} is the strongest month on average (₹{heat.mean().max():,.0f} cr). "
             f"Yearly sales went {' → '.join(f'₹{v:,.0f} cr' for v in yoy.values)} ({shop.lower()}).")

    # ---------- 2. festivals ----------
    with tabs[1]:
        rows = []
        for name, f in data.FESTIVALS.items():
            weeks = sel[sel[f] > 0]
            if len(weeks):
                rows.append({"festival": name, "weeks": len(weeks), "avg": weeks[col].mean(), "lift": (weeks[col].mean() / normal_avg - 1) * 100})
        fest = pd.DataFrame(rows).sort_values("lift")
        a, b = st.columns([1.2, 1], gap="medium")
        with a, st.container(key="card-cream-fest"):
            ui.title("How much more each festival sells", sub=f"Average week vs a normal week (₹{normal_avg:.1f} cr) · {shop.lower()} · {period}")
            if len(fest):
                fig = go.Figure(go.Bar(x=fest.lift, y=fest.festival, orientation="h", marker_color=np.where(fest.lift >= 0, "#E0A526", "#E8A3B5"),
                                       text=[f"{v:+.0f}%" for v in fest.lift], textposition="outside",
                                       customdata=np.c_[fest.avg, fest.weeks], hovertemplate="%{y}: ₹%{customdata[0]:.1f} cr a week · %{customdata[1]} weeks<extra></extra>"))
                fig.update_xaxes(title="% vs a normal week", range=[min(fest.lift.min() * 1.4, -5), fest.lift.max() * 1.25])
                fig.update_traces(cliponaxis=False)
                chart(fig, 360)
        with b, st.container(key="card-white-festshop"):
            pick = st.selectbox("Festival", list(data.FESTIVALS), key="ex_fest")
            f = data.FESTIVALS[pick]
            shop_lift = {s: (sel.loc[sel[f] > 0, c].mean() / sel.loc[sel.normal, c].mean() - 1) * 100 for s, c in SHOP_COLS.items()} if (sel[f] > 0).any() else {}
            ui.title(f"{pick}: which shop type gains most")
            if shop_lift:
                fig = go.Figure(go.Bar(x=list(shop_lift), y=list(shop_lift.values()), marker_color=[SHOP_COLORS[s] for s in shop_lift],
                                       text=[f"{v:+.0f}%" for v in shop_lift.values()], textposition="outside"))
                fig.update_yaxes(title="% vs a normal week")
                chart(fig, 260)
                by_year = w[w[f] > 0].groupby("year")[col].mean()
                ui.html("<div style='font-size:13.5px;color:#3F4A41'>Average " + pick + " week by year: " +
                        " · ".join(f"<b>{y}</b> ₹{v:.1f} cr" for y, v in by_year.items()) + "</div>")
            else:
                ui.html("<div style='font-size:14px;color:#6B6B5E'>This festival has no weeks in the chosen period.</div>")
        if len(fest):
            top, low_ = fest.iloc[-1], fest.iloc[0]
            best_shop = max(shop_lift, key=shop_lift.get) if shop_lift else None
            note(f"{top.festival} is the biggest moment ({top.lift:+.0f}% vs a normal week); {low_.festival} moves sales least ({low_.lift:+.0f}%)."
                 + (f" In {pick} weeks, {best_shop.lower()} gains most ({shop_lift[best_shop]:+.0f}%)." if best_shop else ""))

    # ---------- 3. promotions ----------
    with tabs[2]:
        grid = sel.groupby([sel.promo.map({True: "Promotion", False: "No promotion"}), sel.festival.map({True: "Festival week", False: "Other week"})])[col].mean().unstack()
        a, b = st.columns([1, 1], gap="medium")
        with a, st.container(key="card-white-promo"):
            ui.title("Promotions and festivals together", sub="Average weekly sales (₹ cr). Do promotions add more in festival weeks?")
            fig = px.imshow(grid.values, x=list(grid.columns), y=list(grid.index), text_auto=".1f", aspect="auto",
                            color_continuous_scale=["#FBE6EC", "#F2C14E", "#1F4D2B"])
            fig.update_layout(coloraxis_showscale=False)
            chart(fig, 240)
        with b, st.container(key="card-rose-promoshop"):
            ui.title("Promotion lift by shop type", sub="Promotion weeks vs normal weeks.")
            pl = {s: (sel.loc[sel.promo, c].mean() / sel.loc[sel.normal, c].mean() - 1) * 100 for s, c in SHOP_COLS.items()} if sel.promo.any() else {}
            if pl:
                fig = go.Figure(go.Bar(x=list(pl), y=list(pl.values()), marker_color=[SHOP_COLORS[s] for s in pl],
                                       text=[f"{v:+.0f}%" for v in pl.values()], textposition="outside"))
                fig.update_yaxes(title="% vs a normal week")
                chart(fig, 240)
        promo_spend = sel.instore_promo_spend_cr.sum()
        extra = (sel.loc[sel.promo, col].mean() - normal_avg) * sel.promo.sum() if sel.promo.any() else 0
        note(f"{int(sel.promo.sum())} promotion weeks in {period}, with ₹{promo_spend:.1f} cr of in-store promotion spend. "
             f"Those weeks sold about ₹{extra:,.0f} cr more than normal weeks would have; this is a simple comparison, and festivals often overlap, "
             f"so the model on the next page separates the true promotion effect.")

    # ---------- 4. shop types ----------
    with tabs[3]:
        a, b = st.columns([1.3, 1], gap="medium")
        mon = w.groupby(w.week_start.dt.to_period("Q"))[list(SHOP_COLS.values())].sum()
        share = mon.div(mon.sum(axis=1), axis=0) * 100
        with a, st.container(key="card-green-shops"):
            ui.title("Where our sales are sold, quarter by quarter", sub="Share of sales by shop type.")
            fig = go.Figure()
            for s, c in SHOP_COLS.items():
                fig.add_trace(go.Scatter(x=share.index.astype(str), y=share[c], stackgroup="s", name=s, line=dict(width=0), fillcolor=SHOP_COLORS[s],
                                         hovertemplate=f"{s}: %{{y:.1f}}%<extra></extra>"))
            fig.update_yaxes(title="% of sales", range=[0, 100])
            chart(fig)
        with b, st.container(key="card-white-react"):
            ui.title("Which shop type reacts most", sub="Average week vs a normal week.")
            kinds = {"Festival": sel.festival, "Promotion": sel.promo, "IPL": sel.ipl_season > 0, "E-com sale": sel.ecom_sale_event > 0}
            tbl = pd.DataFrame({k: {s: (sel.loc[m_, c].mean() / sel.loc[sel.normal, c].mean() - 1) * 100 for s, c in SHOP_COLS.items()}
                                for k, m_ in kinds.items() if m_.any()}).T
            fig = px.imshow(tbl.values, x=list(tbl.columns), y=list(tbl.index), text_auto="+.0f", aspect="auto",
                            color_continuous_scale=["#FBE6EC", "#FBFAF4", "#E0A526", "#1F4D2B"], color_continuous_midpoint=0)
            fig.update_layout(coloraxis_showscale=False)
            chart(fig, 260)
        yr = w.groupby("year")[list(SHOP_COLS.values())].sum()
        g = (yr.iloc[-1] / yr.iloc[0] - 1) * 100
        fastest = max(SHOP_COLS, key=lambda s: g[SHOP_COLS[s]])
        note(f"From 2022 to 2024, kirana grew {g['sales_kirana_cr']:+.0f}%, modern trade {g['sales_modern_trade_cr']:+.0f}% and "
             f"quick commerce {g['sales_quick_commerce_cr']:+.0f}%. {fastest} is the fastest-growing shop type, so plans for festivals and "
             f"retail media should look at it separately.")

    # ---------- 5. ad spend ----------
    with tabs[4]:
        a, b = st.columns([1.3, 1], gap="medium")
        mspend = sel.groupby(sel.week_start.dt.to_period("M"))[list(data.SPEND.values())].sum()
        with a, st.container(key="card-white-spend"):
            ui.title("Ad spend by month and channel", sub="₹ cr a month.")
            fig = go.Figure()
            for c in LABELS:
                if ch in ("All channels", c):
                    fig.add_trace(go.Bar(x=mspend.index.astype(str), y=mspend[data.SPEND[c]], name=LABELS[c], marker_color=COLORS[c]))
            fig.update_layout(barmode="stack")
            chart(fig)
        with b, st.container(key="card-cream-cost"):
            ui.title("What a unit of reach costs", sub="Cost per 1,000 impressions (CPM) or per TV rating point (GRP).")
            reach = {"youtube": "youtube_impr_mn", "meta": "meta_impr_mn", "retail_media": "retail_media_impr_mn", "influencer": "influencer_views_mn"}
            rows = [{"Channel": "TV", "Measure": "Cost per GRP", "Value": f"₹{sel.tv_spend_cr.sum() * 1e7 / sel.tv_grp.sum() / 1e5:.2f} lakh"}]
            for c, rcol in reach.items():
                v = sel[data.SPEND[c]].sum() * 1e7 / (sel[rcol].sum() * 1e6) * 1000 if sel[rcol].sum() else np.nan
                rows.append({"Channel": LABELS[c], "Measure": "Cost per 1,000 views" if c == "influencer" else "CPM",
                             "Value": f"₹{v:,.0f}" if v == v else "–"})
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        tv_share = sel.tv_spend_cr.sum() / sel.ad_spend_cr.sum() * 100
        busiest = mspend.sum(axis=1).idxmax()
        note(f"₹{sel.ad_spend_cr.sum():,.1f} cr of ad spend in {period}; TV is {tv_share:.0f}% of it. The busiest month was {busiest.strftime('%b %Y')} "
             f"(₹{mspend.sum(axis=1).max():.1f} cr). Cheap reach is not the same as sales: the next page shows what each channel actually adds.")

    # ---------- 6. price, distribution and competition ----------
    with tabs[5]:
        drivers = {"Average price (₹ a pack)": "avg_selling_price_inr", "Distribution (% of shops stocking us)": "distribution_pct",
                   "Competitor activity (index)": "competitor_index", "Competitor price (index)": "competitor_price_index",
                   "Inflation (CPI, % a year)": "cpi_yoy_pct"}
        a, b = st.columns([1.5, 1], gap="medium")
        with a, st.container(key="card-white-drv"):
            pickd = st.selectbox("Compare sales with", list(drivers), key="ex_drv")
            dcol = drivers[pickd]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=sel.week_start, y=sel[col], name=f"sales · {shop.lower()}", line=dict(color=ui.GREEN, width=2)))
            fig.add_trace(go.Scatter(x=sel.week_start, y=sel[dcol], name=pickd, yaxis="y2", line=dict(color="#C2557A", width=2, dash="dot")))
            fig.update_layout(yaxis=dict(title="₹ cr / week"), yaxis2=dict(title=pickd.split(" (")[0], overlaying="y", side="right", showgrid=False))
            chart(fig)
        with b, st.container(key="card-cream-corr"):
            ui.title("How sales move with each factor", sub="Simple links in the data (not proof of cause).")
            rows = []
            for nm, dc in drivers.items():
                r = sel[[col, dc]].corr().iloc[0, 1]
                slope = np.polyfit(sel[dc], sel[col], 1)[0] if sel[dc].std() > 0 else 0
                rows.append({"Factor": nm.split(" (")[0], "Link": f"{r:+.2f}", "Sales per +1 unit": f"₹{slope:+.2f} cr"})
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        r = sel[[col, dcol]].corr().iloc[0, 1]
        strength = "strong" if abs(r) >= 0.5 else "moderate" if abs(r) >= 0.3 else "weak"
        note(f"Sales and {pickd.split(' (')[0].lower()} have a {strength} {'positive' if r > 0 else 'negative'} link ({r:+.2f}). "
             "Many things move at once (festivals, ads, prices), so the model on the next page separates each effect fairly.")

ui.html('<div style="height:20px"></div>')
with st.container(key="pad-exsum"):
    fest_all = {n: (w.loc[w[f] > 0, col].mean() / w.loc[w.normal, col].mean() - 1) * 100 for n, f in data.FESTIVALS.items()}
    top_f = max(fest_all, key=fest_all.get)
    yr = w.groupby("year")[col].sum()
    ui.summary([
        ("We are growing:", f"{shop.lower()} sales went ₹{yr.iloc[0]:,.0f} → ₹{yr.iloc[-1]:,.0f} cr from 2022 to 2024."),
        ("Festivals drive the peaks:", f"{top_f} weeks sell {fest_all[top_f]:+.0f}% vs a normal week."),
        ("Shopping is moving online:", f"quick commerce went from {w[w.year == 2022].sales_quick_commerce_cr.sum() / w[w.year == 2022].sales_value_cr.sum() * 100:.0f}% "
                                       f"to {w[w.year == 2024].sales_quick_commerce_cr.sum() / w[w.year == 2024].sales_value_cr.sum() * 100:.0f}% of sales."),
        ("Ads, promotions and festivals overlap:", "so simple comparisons can mislead. The next page separates what each one really adds."),
    ])
ui.next_link("/what-drives-sales", "Next: What drives sales")
