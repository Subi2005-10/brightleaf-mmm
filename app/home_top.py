"""Top of the Home page: filters, KPI cards that follow them, the weekly chart, and 'What needs your attention'."""
import plotly.graph_objects as go
import streamlit as st

from app import data, ui
from app.data import COLORS, LABELS


def render(now, roi, mape, hits, tests):
    w = data.weekly()
    roi_rows = {r["channel"]: r for r in data.roi()}

    with st.container(key="pad-hometop"):
        # ---------- filters ----------
        with st.container(key="card-filter"):
            c1, c2, c3 = st.columns([1.15, 1, 1], vertical_alignment="bottom")
            year = c1.segmented_control("Year", data.YEARS, default="2024", key="home_year") or "2024"
            shop = c2.selectbox("Shop type", list(data.SHOPS), key="home_shop")
            ch = c3.selectbox("Ad channel", ["All channels"] + list(LABELS), format_func=lambda c: LABELS.get(c, c), key="home_ch")
            part = st.segmented_control("Part of year", data.PARTS, default="Whole year", key="home_part") or "Whole year"
            ui.html('<div style="font-size:12.5px;color:#6B6B5E">156 weeks of national data (Jan 2022 – Dec 2024), 3 shop types, 5 ad channels. '
                    'Sales are semi-synthetic, built on real Indian festival calendars, prices and media costs. Model figures cover all shops.</div>')

        m, period = data.period_mask(w, year, part)
        sel = w[m]
        col = data.SHOPS[shop]
        pm = data.same_part_year_before(w, year, part)          # same part of the year before
        sales = sel[col].sum()
        growth = (sales / w.loc[pm, col].sum() - 1) * 100 if pm is not None and pm.any() else None
        spend = sel[data.SPEND[ch]].sum() if ch in LABELS else sel.ad_spend_cr.sum()
        ad_sales = sel[f"{ch}_sales_cr"].sum() if ch in LABELS else sel.ad_sales_cr.sum()
        price = sel.sales_value_cr.sum() * 1e7 / (sel.units_sold_mn.sum() * 1e6)      # ₹ per pack
        inc_units = ad_sales * 1e7 / price
        cost_unit = spend * 1e7 / inc_units if inc_units else 0
        if ch in LABELS:
            mroi = roi_rows[ch]["marginal_roi"]
        else:
            tot = sum(r["spend_cr_3yr"] for r in roi_rows.values())
            mroi = sum(r["marginal_roi"] * r["spend_cr_3yr"] for r in roi_rows.values()) / tot
        ch_name = LABELS.get(ch, "all channels")

        ui.html('<div style="height:14px"></div>')
        ui.kpi_row([
            ui.kpi(ui.GREEN, f"Sales · {shop.lower()}", f"₹{sales:,.0f} cr", f"{len(sel)} weeks · {period}", "from our data"),
            ui.kpi(ui.GOLD, "Growth vs a year earlier", f"{growth:+.1f}%" if growth is not None else "–",
                   f"vs the same part of {int(year) - 1}" if growth is not None else "pick 2023 or 2024 to compare", "from our data"),
            ui.kpi(ui.ROSE, f"Ad spend · {ch_name}", f"₹{spend:,.1f} cr", "in these weeks", "from our data"),
            ui.kpi(ui.BLUE, "Packs sold", f"{sel.units_sold_mn.sum():,.0f} mn", f"average ₹{price:.1f} a pack", "from our data"),
            ui.kpi(ui.GREEN, f"Sales created by ads · {ch_name}", f"₹{ad_sales:,.1f} cr",
                   f"{ad_sales / sel.sales_value_cr.sum() * 100:.1f}% of all sales", "model estimate"),
            ui.kpi(ui.GOLD, "₹ back per ₹1 (ROAS)", f"₹{ad_sales / spend:.2f}" if spend else "–", "sales created ÷ ad spend", "model estimate"),
            ui.kpi(ui.ROSE, "Next ₹1 brings back", f"₹{mroi:.2f}", "at today’s spend (marginal ROAS)", "model estimate"),
            ui.kpi(ui.BLUE, "Cost per extra pack", f"₹{cost_unit:.1f}", "ad spend ÷ packs the ads added", "model estimate"),
        ], min_width=215)

        # ---------- analyst note (written from the numbers above) ----------
        g_txt = f", {growth:+.1f}% on the same part of {int(year) - 1}" if growth is not None else ""
        verdict = "every ₹1 comes back with profit to spare" if spend and ad_sales / spend >= 1.5 else \
            "ads only just pay back" if spend and ad_sales / spend >= 1 else "ads do not pay back here"
        ui.html(f'<div style="margin-top:12px;padding:12px 16px;border-radius:12px;background:#FBF3DC;border:1px solid #EBD9A6;font-size:14.5px;line-height:1.5;color:#3F4A41">'
                f'<b style="color:#1F4D2B">Analyst note · </b>In {period}, {shop.lower()} sold ₹{sales:,.0f} cr{g_txt}. '
                f'Ads ({ch_name}) created ₹{ad_sales:,.1f} cr from ₹{spend:,.1f} cr of spend, so {verdict} (₹{ad_sales / spend if spend else 0:.2f} per ₹1).</div>')

        ui.html('<div style="height:16px"></div>')
        left, right = st.columns([2.1, 1], gap="medium")

        # ---------- weekly chart ----------
        with left, st.container(key="card-white-chart"):
            ui.title("Where each week’s sales came from", sub="Base demand vs sales created by ads; bars are ad spend. Gold dots are festival weeks. Hover any week.")
            fig = go.Figure()
            if shop == "All shops":
                adcol = f"{ch}_sales_cr" if ch in LABELS else "ad_sales_cr"
                fig.add_trace(go.Scatter(x=sel.week_start, y=sel.sales_value_cr - sel[adcol], stackgroup="s", name="base demand + other",
                                         line=dict(width=0), fillcolor="rgba(201,191,163,0.75)", hovertemplate="₹%{y:.1f} cr<extra>base</extra>"))
                fig.add_trace(go.Scatter(x=sel.week_start, y=sel[adcol], stackgroup="s", name=f"created by ads ({ch_name})",
                                         line=dict(width=0), fillcolor="rgba(31,77,43,0.85)", hovertemplate="₹%{y:.2f} cr<extra>ads</extra>"))
            else:
                fig.add_trace(go.Scatter(x=sel.week_start, y=sel[col], name=f"{shop} sales", line=dict(color=ui.GREEN, width=2.5),
                                         hovertemplate="₹%{y:.1f} cr<extra></extra>"))
            fest = sel[sel.festival]
            fig.add_trace(go.Scatter(x=fest.week_start, y=fest[col], mode="markers", name="festival week",
                                     marker=dict(color="#E0A526", size=8, line=dict(color="#FFFFFF", width=1)), hovertemplate="%{x|%d %b %Y}<extra>festival</extra>"))
            sp = sel[data.SPEND[ch]] if ch in LABELS else sel.ad_spend_cr
            fig.add_trace(go.Bar(x=sel.week_start, y=sp, name="ad spend", yaxis="y2", marker_color=COLORS.get(ch, "#C2557A"), opacity=0.35,
                                 hovertemplate="₹%{y:.2f} cr<extra>spend</extra>"))
            fig.update_layout(yaxis=dict(title="sales, ₹ cr / week"), yaxis2=dict(title="", overlaying="y", side="right", showgrid=False, showticklabels=False,
                                                                                     range=[0, sp.max() * 3 if len(sp) else 1]))
            st.plotly_chart(ui.plotly_style(fig, 320), use_container_width=True, config={"displayModeBar": False})

        # ---------- what needs your attention ----------
        with right, st.container(key="card-cream-alerts"):
            ui.title("What needs your attention")
            tv = roi_rows["tv"]
            share_tv = tv["spend_cr_3yr"] / sum(r["spend_cr_3yr"] for r in roi_rows.values()) * 100
            alerts = [ui.alert("good", f"A better split adds <b>+₹{now['incremental_sales_cr']:.1f} cr</b> a year from the same budget "
                                       f"({now['prob_gain'] * 100:.0f}% chance it wins)."),
                      ui.alert("act" if tv["marginal_roi"] < 1 else "watch",
                               f"TV’s next ₹1 brings back only <b>₹{tv['marginal_roi']:.2f}</b>: it is already saturated."),
                      ui.alert("watch", f"TV takes <b>{share_tv:.0f}%</b> of ad money but has no lift test yet. Test before cutting it further.")]
            if sel.festival.any() and sel.normal.any():
                lift = (sel.loc[sel.festival, col].mean() / sel.loc[sel.normal, col].mean() - 1) * 100
                alerts.append(ui.alert("good", f"In {period}, festival weeks sold <b>{lift:+.0f}%</b> vs normal weeks ({shop.lower()})."))
            lv, stt, tg = data.tracker_status(data.tracker_demo())
            alerts.append(ui.alert(lv, f"Plan tracker: <b>{stt}</b>, actual sales {tg:+.1f}% vs forecast on the latest 13 weeks."))
            alerts.append(ui.alert("good" if mape <= 10 else "act", f"Model error on 13 unseen weeks: <b>{mape:.1f}%</b> (target ≤ 10%); lift tests matched {hits} of {tests}."))
            ui.html(f'<div style="display:flex;flex-direction:column;gap:8px">{"".join(alerts)}</div>')
