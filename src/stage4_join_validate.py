"""
Stage 4 - Join, validate and clean (Objectives 1 & 3).

1. JOIN       real weekly calendar (Stage 2) + synthetic brand data (Stage 3) on week_start
              -> data/processed_data/brightleaf_mmm_weekly.csv  (156 weeks x 36 columns)
2. CANONICAL  split the joined data into the 12 clean ER tables (one per entity)
              -> data/processed_data/canonical/*.csv  +  brightleaf_mmm.db (SQLite, with keys)
3. VALIDATE   run the data-quality suite on the joined data
4. STRESS TEST inject 9 typical real-world errors into a copy, check the suite catches them,
              apply rule-based fixes, and measure how close the fixes get to the clean values
              -> reports/data_quality/dq_report.md, reports/data_quality/dq_checks.csv

Run:  python src/stage4_join_validate.py
"""
import json
import sqlite3

import numpy as np
import pandas as pd

from config import CANON, DQ_REPORTS, N_WEEKS, PROC, REAL, START, SYNTH

CHANNELS = ["tv", "youtube", "meta", "retail_media", "influencer"]
EXPOSURE = {"tv": ("tv_grp", "GRP"), "youtube": ("youtube_impr_mn", "impressions_mn"),
            "meta": ("meta_impr_mn", "impressions_mn"), "retail_media": ("retail_media_impr_mn", "impressions_mn"),
            "influencer": ("influencer_views_mn", "views_mn")}
ROUTES = {"kirana": "sales_kirana_cr", "modern_trade": "sales_modern_trade_cr", "quick_commerce": "sales_quick_commerce_cr"}
FLAG_COLS = ["fest_diwali", "fest_pre_diwali", "fest_dussehra_navratri", "fest_holi", "fest_eid", "fest_raksha_bandhan",
             "fest_onam", "fest_pongal", "fest_ganesh", "fest_christmas_ny", "ipl_season", "ecom_sale_event",
             "season_summer", "season_monsoon"]
SPINE = pd.date_range(START, periods=N_WEEKS, freq="W-MON")


# =============================================================================================
# 1. JOIN
# =============================================================================================
def join_sources() -> pd.DataFrame:
    brand = pd.read_csv(SYNTH / "brand_weekly.csv", parse_dates=["week_start"])
    cal = pd.read_csv(REAL / "calendar_weekly.csv", parse_dates=["week_start"])
    df = brand.merge(cal, on="week_start", how="inner", validate="one_to_one")
    assert len(df) == len(brand) == len(cal) == N_WEEKS, "join lost or duplicated weeks"
    return df


# =============================================================================================
# 2. CANONICAL ER TABLES
# =============================================================================================
def build_canonical(df: pd.DataFrame) -> dict:
    t = {}
    t["dim_week"] = pd.read_csv(REAL / "dim_week.csv")
    t["dim_event"] = pd.read_csv(REAL / "dim_event.csv")
    t["bridge_week_event"] = pd.read_csv(REAL / "bridge_week_event.csv")
    t["fact_macro_monthly"] = pd.read_csv(REAL / "fact_macro_monthly.csv")
    t["dim_channel"] = pd.DataFrame({
        "channel_id": CHANNELS,
        "channel_name": ["TV", "YouTube", "Meta (Facebook + Instagram)", "Retail media (marketplaces)", "Influencer"],
        "channel_type": ["ATL", "digital video", "digital social", "retail", "creator"],
        "buying_unit": [EXPOSURE[c][1] for c in CHANNELS]})
    t["dim_route_to_market"] = pd.DataFrame({"route_id": list(ROUTES),
                                             "route_name": ["Kirana (general trade)", "Modern trade (supermarkets)", "Quick commerce (apps)"]})
    wk = df.week_start.dt.strftime("%Y-%m-%d")
    # units by route: assumes the same average selling price in every route (only total units are recorded)
    t["fact_sales_weekly"] = pd.concat([pd.DataFrame({
        "week_start": wk, "route_id": r, "sales_value_cr": df[col],
        "units_sold_mn": (df.units_sold_mn * df[col] / df.sales_value_cr).round(4)}) for r, col in ROUTES.items()],
        ignore_index=True)
    t["fact_media_weekly"] = pd.concat([pd.DataFrame({
        "week_start": wk, "channel_id": c, "spend_cr": df[f"{c}_spend_cr"],
        "exposure_value": df[EXPOSURE[c][0]], "exposure_unit": EXPOSURE[c][1]}) for c in CHANNELS], ignore_index=True)
    t["fact_price_promo_weekly"] = pd.DataFrame({"week_start": wk, "avg_selling_price_inr": df.avg_selling_price_inr,
                                                 "instore_promo_spend_cr": df.instore_promo_spend_cr})
    t["fact_distribution_weekly"] = pd.DataFrame({"week_start": wk, "distribution_pct": df.distribution_pct})
    t["fact_competitor_weekly"] = pd.DataFrame({"week_start": wk, "competitor_index": df.competitor_index,
                                                "competitor_price_index": df.competitor_price_index})
    lt = pd.read_csv(SYNTH / "lift_tests.csv")
    t["lift_test"] = lt.rename(columns={"channel": "channel_id", "start_week": "start_week"})[
        ["test_id", "channel_id", "start_week", "weeks", "spend_withheld_cr", "measured_iroi", "ci90_low", "ci90_high", "design"]]
    return t


DDL = """
CREATE TABLE dim_week (week_start TEXT PRIMARY KEY, week_end TEXT, month_key TEXT REFERENCES fact_macro_monthly(month_key),
  year INTEGER, iso_week INTEGER, season_summer INTEGER, season_monsoon INTEGER);
CREATE TABLE dim_event (event_id TEXT PRIMARY KEY, event_key TEXT, event_name TEXT, event_type TEXT,
  start_date TEXT, end_date TEXT, source TEXT);
CREATE TABLE dim_channel (channel_id TEXT PRIMARY KEY, channel_name TEXT, channel_type TEXT, buying_unit TEXT);
CREATE TABLE dim_route_to_market (route_id TEXT PRIMARY KEY, route_name TEXT);
CREATE TABLE fact_macro_monthly (month_key TEXT PRIMARY KEY, cpi_yoy_pct REAL, source TEXT, verified TEXT);
CREATE TABLE bridge_week_event (week_start TEXT REFERENCES dim_week(week_start), event_id TEXT REFERENCES dim_event(event_id),
  is_lead_week INTEGER, PRIMARY KEY (week_start, event_id));
CREATE TABLE fact_sales_weekly (week_start TEXT REFERENCES dim_week(week_start), route_id TEXT REFERENCES dim_route_to_market(route_id),
  sales_value_cr REAL, units_sold_mn REAL, PRIMARY KEY (week_start, route_id));
CREATE TABLE fact_media_weekly (week_start TEXT REFERENCES dim_week(week_start), channel_id TEXT REFERENCES dim_channel(channel_id),
  spend_cr REAL, exposure_value REAL, exposure_unit TEXT, PRIMARY KEY (week_start, channel_id));
CREATE TABLE fact_price_promo_weekly (week_start TEXT PRIMARY KEY REFERENCES dim_week(week_start),
  avg_selling_price_inr REAL, instore_promo_spend_cr REAL);
CREATE TABLE fact_distribution_weekly (week_start TEXT PRIMARY KEY REFERENCES dim_week(week_start), distribution_pct REAL);
CREATE TABLE fact_competitor_weekly (week_start TEXT PRIMARY KEY REFERENCES dim_week(week_start),
  competitor_index REAL, competitor_price_index REAL);
CREATE TABLE lift_test (test_id TEXT PRIMARY KEY, channel_id TEXT REFERENCES dim_channel(channel_id),
  start_week TEXT REFERENCES dim_week(week_start), weeks INTEGER, spend_withheld_cr REAL, measured_iroi REAL,
  ci90_low REAL, ci90_high REAL, design TEXT);
"""


def write_sqlite(tables: dict, path) -> list:
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(DDL)
    order = ["fact_macro_monthly", "dim_week", "dim_event", "dim_channel", "dim_route_to_market", "bridge_week_event",
             "fact_sales_weekly", "fact_media_weekly", "fact_price_promo_weekly", "fact_distribution_weekly",
             "fact_competitor_weekly", "lift_test"]
    for name in order:
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({name})")]
        tables[name][cols].to_sql(name, con, if_exists="append", index=False)
    fk_errors = con.execute("PRAGMA foreign_key_check").fetchall()
    con.commit()
    con.close()
    return fk_errors


def rebuild_from_canonical(t: dict) -> pd.DataFrame:
    """Prove the ER design works: rebuild the wide modelling columns from the canonical tables."""
    w = t["dim_week"][["week_start"]].copy()
    media = t["fact_media_weekly"].pivot(index="week_start", columns="channel_id", values="spend_cr")
    media.columns = [f"{c}_spend_cr" for c in media.columns]
    sales = t["fact_sales_weekly"].pivot(index="week_start", columns="route_id", values="sales_value_cr")
    sales.columns = [ROUTES[c] for c in sales.columns]
    out = w.merge(media, left_on="week_start", right_index=True).merge(sales, left_on="week_start", right_index=True)
    for k in ["fact_price_promo_weekly", "fact_distribution_weekly", "fact_competitor_weekly"]:
        out = out.merge(t[k], on="week_start")
    return out


# =============================================================================================
# 3. DATA-QUALITY SUITE
# =============================================================================================
def validate(df: pd.DataFrame) -> list:
    """Return a list of issues found. Works on raw (string dates) or clean data."""
    issues = []
    d = df.copy()
    ws = d.week_start.astype(str).str[:10]
    bad_fmt = ~ws.str.match(r"^\d{4}-\d{2}-\d{2}$")
    for v in ws[bad_fmt]:
        iso = pd.to_datetime(v, dayfirst=True).strftime("%Y-%m-%d")
        issues.append(dict(check="date_format", week=iso, column="week_start", detail=f"written as '{v}', not ISO YYYY-MM-DD"))
    d["week_start"] = pd.to_datetime(ws.where(~bad_fmt, pd.to_datetime(ws[bad_fmt], dayfirst=True).dt.strftime("%Y-%m-%d")))
    for w in d.week_start[d.week_start.duplicated()].dt.strftime("%Y-%m-%d").unique():
        issues.append(dict(check="duplicate_row", week=w, column="(all)", detail="same week appears more than once"))
    for w in SPINE.difference(d.week_start):
        issues.append(dict(check="missing_week", week=w.strftime("%Y-%m-%d"), column="(all)", detail="week absent from the data"))
    d = d.drop_duplicates("week_start").set_index("week_start").sort_index()
    for c in d.columns:
        for w in d.index[d[c].isna()]:
            issues.append(dict(check="missing_value", week=w.strftime("%Y-%m-%d"), column=c, detail="empty cell"))
    money = [c for c in d.columns if c.endswith(("_cr", "_mn", "_grp", "_inr"))] + ["tv_grp"]
    for c in dict.fromkeys(money):
        for w in d.index[d[c] < 0]:
            issues.append(dict(check="negative_value", week=w.strftime("%Y-%m-%d"), column=c, detail=f"value {d.at[w, c]}"))
    for c in [f"{ch}_spend_cr" for ch in CHANNELS]:
        p95 = d[c].abs().quantile(0.95)
        for w in d.index[d[c].abs() > 10 * p95]:
            issues.append(dict(check="unit_error", week=w.strftime("%Y-%m-%d"), column=c,
                               detail=f"value {d.at[w, c]} is >10x the 95th percentile ({p95:.3f}); likely ₹ lakh entered as ₹ crore"))
    s = d.sales_value_cr
    neigh = pd.concat([s.shift(k) for k in (-2, -1, 1, 2)], axis=1).median(axis=1)
    ratio = s / neigh
    for w in d.index[(ratio > 1.8) | (ratio < 0.55)]:
        issues.append(dict(check="outlier", week=w.strftime("%Y-%m-%d"), column="sales_value_cr",
                           detail=f"{s[w]:.2f} vs neighbouring-weeks median {neigh[w]:.2f} (ratio {ratio[w]:.2f})"))
    for ch in CHANNELS:
        col = EXPOSURE[ch][0]
        for w in d.index[(d[f"{ch}_spend_cr"] > 0.5) & (d[col] == 0)]:
            issues.append(dict(check="inconsistency", week=w.strftime("%Y-%m-%d"), column=col,
                               detail=f"exposure is 0 while {ch} spend is {d.at[w, f'{ch}_spend_cr']}"))
    for c in FLAG_COLS:
        for w in d.index[~d[c].isin([0, 1]) & d[c].notna()]:
            issues.append(dict(check="range", week=w.strftime("%Y-%m-%d"), column=c, detail="flag not 0/1"))
    for c, lo, hi in [("distribution_pct", 0, 100), ("competitor_index", 0, 100), ("cpi_yoy_pct", 0, 15)]:
        for w in d.index[d[c].notna() & ~d[c].between(lo, hi)]:
            issues.append(dict(check="range", week=w.strftime("%Y-%m-%d"), column=c, detail=f"outside {lo}-{hi}"))
    gap = (d[list(ROUTES.values())].sum(axis=1) - d.sales_value_cr).abs() / d.sales_value_cr
    for w in d.index[gap > 0.005]:
        issues.append(dict(check="reconciliation", week=w.strftime("%Y-%m-%d"), column="sales_value_cr",
                           detail=f"route sales differ from total by {gap[w]:.1%}"))
    return issues


SUITE = ["date_format", "duplicate_row", "missing_week", "missing_value", "negative_value", "unit_error",
         "outlier", "inconsistency", "range", "reconciliation"]


# =============================================================================================
# 4. STRESS TEST - inject typical real-world errors, detect, fix, measure
# =============================================================================================
def make_stress_copy(clean: pd.DataFrame):
    raw = clean.copy()
    raw["week_start"] = raw.week_start.dt.strftime("%Y-%m-%d")
    key = []
    r = lambda w: raw.index[raw.week_start == w][0]  # noqa: E731
    raw.loc[r("2022-11-28"), "sales_value_cr"] *= 3
    key.append(dict(type="outlier", week="2022-11-28", column="sales_value_cr", detail="value x3 (keying error)"))
    raw.loc[r("2023-09-04"), "meta_spend_cr"] *= -1
    key.append(dict(type="negative_value", week="2023-09-04", column="meta_spend_cr", detail="sign flipped"))
    raw.loc[r("2024-04-08"), "youtube_spend_cr"] *= 100
    key.append(dict(type="unit_error", week="2024-04-08", column="youtube_spend_cr", detail="₹ lakh entered as ₹ crore"))
    for w in ["2023-05-15", "2023-05-22", "2023-05-29"]:
        raw.loc[r(w), "competitor_index"] = np.nan
    key.append(dict(type="missing_value", week="2023-05-15|2023-05-22|2023-05-29", column="competitor_index", detail="3 empty cells"))
    raw.loc[r("2024-10-14"), "distribution_pct"] = np.nan
    key.append(dict(type="missing_value", week="2024-10-14", column="distribution_pct", detail="empty cell"))
    tv_week = raw.week_start[raw.tv_spend_cr > 1].iloc[5]
    raw.loc[r(tv_week), "tv_grp"] = 0
    key.append(dict(type="inconsistency", week=tv_week, column="tv_grp", detail="0 GRPs while TV spend > 0"))
    raw.loc[r("2022-02-14"), "week_start"] = "14/02/2022"
    key.append(dict(type="date_format", week="2022-02-14", column="week_start", detail="DD/MM/YYYY"))
    raw = pd.concat([raw, raw[raw.week_start == "2022-08-15"]]).sort_index(kind="stable")
    key.append(dict(type="duplicate_row", week="2022-08-15", column="(all)", detail="row repeated"))
    raw = raw[raw.week_start != "2023-03-13"]
    key.append(dict(type="missing_week", week="2023-03-13", column="(all)", detail="row deleted"))
    return raw.reset_index(drop=True), key


def fix(raw: pd.DataFrame, issues: list, cal: pd.DataFrame) -> tuple:
    d = raw.copy()
    log = []
    ws = d.week_start.astype(str)
    iso = ws.str.match(r"^\d{4}-\d{2}-\d{2}$")
    d.loc[~iso, "week_start"] = pd.to_datetime(ws[~iso], dayfirst=True).dt.strftime("%Y-%m-%d")
    log.append(("date_format", "parsed DD/MM/YYYY and rewrote as ISO"))
    d["week_start"] = pd.to_datetime(d.week_start)
    n0 = len(d)
    d = d.drop_duplicates()
    log.append(("duplicate_row", f"dropped {n0 - len(d)} exact duplicate row(s)"))
    d = d.set_index("week_start").reindex(SPINE)
    d.index.name = "week_start"
    cal_i = cal.set_index("week_start")
    for c in cal_i.columns:                                   # calendar values come from the calendar table
        d[c] = d[c].fillna(cal_i[c])
    for i in issues:
        w, c = pd.Timestamp(i["week"]), i["column"]
        if i["check"] == "negative_value":
            d.at[w, c] = abs(d.at[w, c]); log.append(("negative_value", f"{c} {i['week']}: sign reversed"))
        elif i["check"] == "unit_error":
            d.at[w, c] = d.at[w, c] / 100; log.append(("unit_error", f"{c} {i['week']}: divided by 100 (lakh -> crore)"))
        elif i["check"] == "outlier":
            routes = d.loc[w, list(ROUTES.values())]
            if routes.notna().all():   # total sales must equal the sum of the three routes
                d.at[w, c] = routes.sum(); log.append(("outlier", f"{c} {i['week']}: rebuilt as the sum of route-level sales"))
            else:
                d.at[w, c] = np.nan; log.append(("outlier", f"{c} {i['week']}: set to missing, then interpolated"))
        elif i["check"] == "inconsistency":
            ch = c.replace("_grp", "").replace("_impr_mn", "").replace("_views_mn", "")
            on = d[f"{ch}_spend_cr"] > 0.5
            rate = (d.loc[on, c] / d.loc[on, f"{ch}_spend_cr"]).replace(0, np.nan).median()
            d.at[w, c] = d.at[w, f"{ch}_spend_cr"] * rate
            log.append(("inconsistency", f"{c} {i['week']}: rebuilt from spend x median exposure-per-crore ({rate:.1f})"))
    num = d.select_dtypes("number").columns
    missing_before = int(d[num].isna().sum().sum())
    d[num] = d[num].interpolate(limit_direction="both")
    log.append(("missing_value / missing_week", f"{missing_before} empty numeric cells filled by linear interpolation"))
    return d.reset_index(), log


def main():
    clean = join_sources()
    clean_out = clean.copy()
    clean_out["week_start"] = clean_out.week_start.dt.strftime("%Y-%m-%d")
    clean_out.to_csv(PROC / "brightleaf_mmm_weekly.csv", index=False)

    tables = build_canonical(clean)
    for name, t in tables.items():
        t.to_csv(CANON / f"{name}.csv", index=False)
    fk_errors = write_sqlite(tables, PROC / "brightleaf_mmm.db")
    rebuilt = rebuild_from_canonical(tables)
    cols = [c for c in rebuilt.columns if c != "week_start"]
    max_gap = float((rebuilt[cols].values - clean_out.set_index("week_start").loc[rebuilt.week_start, cols].values).__abs__().max())

    clean_issues = validate(clean)
    cal = pd.read_csv(REAL / "calendar_weekly.csv", parse_dates=["week_start"])
    raw, key = make_stress_copy(clean)
    (DQ_REPORTS / "dq_stress_test").mkdir(exist_ok=True)
    raw.to_csv(DQ_REPORTS / "dq_stress_test" / "brightleaf_raw_with_errors.csv", index=False)
    (DQ_REPORTS / "dq_stress_test" / "injected_errors.json").write_text(json.dumps(key, indent=2, ensure_ascii=False))
    found = validate(raw)
    fixed, log = fix(raw, found, cal)
    after = validate(fixed)

    # detection score: each injected error matched by check type + week + column
    def caught(k):
        weeks = k["week"].split("|")
        return all(any(f["check"] == k["type"] and f["week"] == w and (k["column"] in ("(all)", "week_start") or f["column"] == k["column"])
                       for f in found) for w in weeks)
    detected = [caught(k) for k in key]
    injected_weeks = {w for k in key for w in k["week"].split("|")}
    false_alarms = [f for f in found if f["week"] not in injected_weeks]   # issues raised on weeks with no injected error

    # fix accuracy vs the clean values
    acc = []
    ref = clean.set_index("week_start")
    fx = fixed.set_index("week_start")
    cells = [("2022-11-28", "sales_value_cr", "outlier"), ("2023-09-04", "meta_spend_cr", "negative_value"),
             ("2024-04-08", "youtube_spend_cr", "unit_error"), ("2023-05-15", "competitor_index", "missing_value"),
             ("2023-05-22", "competitor_index", "missing_value"), ("2023-05-29", "competitor_index", "missing_value"),
             ("2024-10-14", "distribution_pct", "missing_value"), (key[5]["week"], "tv_grp", "inconsistency"),
             ("2023-03-13", "sales_value_cr", "missing_week")]
    for w, c, typ in cells:
        tv, fv = ref.at[pd.Timestamp(w), c], fx.at[pd.Timestamp(w), c]
        acc.append(dict(error_type=typ, week=w, column=c, true_value=round(tv, 4), fixed_value=round(fv, 4),
                        error_pct=round(abs(fv - tv) / abs(tv) * 100, 2)))

    checks = pd.DataFrame(found).assign(stage="stress_test_before_fix")
    checks = pd.concat([checks, pd.DataFrame(after).assign(stage="stress_test_after_fix"),
                        pd.DataFrame(clean_issues).assign(stage="final_dataset")], ignore_index=True)
    checks.to_csv(DQ_REPORTS / "dq_checks.csv", index=False)
    write_report(clean, tables, fk_errors, max_gap, clean_issues, key, found, detected, false_alarms, log, after, acc)
    print(f"joined: {clean.shape} | canonical tables: {len(tables)} | FK errors: {len(fk_errors)} | rebuild gap: {max_gap:.5f}")
    print(f"final dataset issues: {len(clean_issues)} | stress test: {sum(detected)}/{len(key)} errors caught, "
          f"{len(false_alarms)} false alarms, {len(after)} issues after fixing")
    print(pd.DataFrame(acc).to_string(index=False))


def write_report(clean, tables, fk_errors, max_gap, clean_issues, key, found, detected, false_alarms, log, after, acc):
    by_type = pd.Series([f["check"] for f in found]).value_counts().to_dict()
    lines = [
        "# Data-quality report (Stage 4)",
        "",
        "**Script:** `src/stage4_join_validate.py`. This report is generated automatically each time the script runs.",
        "",
        "## 1. Summary",
        "",
        "| Item | Result |",
        "| --- | --- |",
        f"| Joined dataset | {clean.shape[0]} weeks × {clean.shape[1]} columns (`data/processed_data/brightleaf_mmm_weekly.csv`) |",
        f"| Join | real calendar (Stage 2) + synthetic brand data (Stage 3) on `week_start`, one-to-one, no weeks lost |",
        f"| Canonical ER tables | {len(tables)} tables in `data/processed_data/canonical/` and `brightleaf_mmm.db` |",
        f"| Foreign-key violations in the database | {len(fk_errors)} |",
        f"| Rebuild check (canonical tables → modelling columns) | largest difference {max_gap:.4f} (rounding only) |",
        f"| Issues found in the final dataset | **{len(clean_issues)}** across {len(SUITE)} check types |",
        f"| Stress test: injected errors caught | **{sum(detected)} of {len(key)}** |",
        f"| Stress test: false alarms (issues on weeks with no injected error) | {len(false_alarms)} |",
        f"| Stress test: issues left after fixing | {len(after)} |",
        "",
        "## 2. The data-quality checks",
        "",
        "| Check | What it looks for | Rule |",
        "| --- | --- | --- |",
        "| date_format | Dates not written as YYYY-MM-DD | Text pattern |",
        "| duplicate_row | The same week appearing twice | Duplicate `week_start` |",
        "| missing_week | A week absent from the 156-week calendar | Compare with the Monday calendar spine |",
        "| missing_value | Empty cells | Any blank in any column |",
        "| negative_value | Negative sales, spend, exposure or price | Value < 0 |",
        "| unit_error | Spend typed in ₹ lakh instead of ₹ crore | Value > 10 × the column's 95th percentile |",
        "| outlier | Sales spike or drop not seen in nearby weeks | Sales ÷ median of the 4 neighbouring weeks > 1.8 or < 0.55 |",
        "| inconsistency | Spend without any exposure | Spend > ₹0.5 cr while GRPs / impressions = 0 |",
        "| range | Values outside their possible range | Flags must be 0/1; distribution and competitor 0–100; CPI 0–15% |",
        "| reconciliation | Route sales not adding up to total sales | Gap > 0.5% |",
        "",
        "## 3. Result on the final dataset",
        "",
        f"All {len(SUITE)} checks were run on the joined 156-week dataset. **{len(clean_issues)} issues were found.** "
        "Festival-week sales peaks (e.g. Diwali) stay within the outlier rule because neighbouring pre-festival weeks are also high.",
        "",
        "## 4. Stress test: does the suite catch real-world errors?",
        "",
        "Real data deliveries usually contain errors. To prove the checks work, a copy of the dataset was deliberately "
        "corrupted with 9 typical errors (`reports/data_quality/dq_stress_test/`), then run through the same suite.",
        "",
        "| # | Injected error | Week | Column | Caught? |",
        "| --- | --- | --- | --- | --- |",
    ]
    for n, (k, ok) in enumerate(zip(key, detected), 1):
        lines.append(f"| {n} | {k['type']}: {k['detail']} | {k['week'].replace('|', ', ')} | `{k['column']}` | {'✅' if ok else '❌'} |")
    lines += ["", f"Issues raised by type: " + ", ".join(f"{k} {v}" for k, v in by_type.items()) + ". "
              "The outlier week is also flagged by the reconciliation check (route sales no longer add up to the inflated "
              "total): two independent checks agreeing on the same error.", "",
              "### Fixes applied", "", "| Error type | Fix |", "| --- | --- |"]
    lines += [f"| {a} | {b} |" for a, b in log]
    lines += ["", "### How close the fixes got to the true values", "",
              "| Error | Week | Column | True value | After fix | Error % |", "| --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {a['error_type']} | {a['week']} | `{a['column']}` | {a['true_value']} | {a['fixed_value']} | {a['error_pct']}% |" for a in acc]
    lines += ["",
              "- **Exact fixes** (≈0% error): sign errors, unit errors, date formats, duplicates, and the sales outlier "
              "(rebuilt from route-level sales, which must add up to the total) can be corrected with certainty.",
              "- **Estimated fixes**: missing values, the deleted week and the missing GRPs are estimated by "
              "interpolation or typical ratios. They land close, but not exactly on the true value.",
              "- **Rule for real projects:** estimated cells are flagged and the values are re-requested from the source system. "
              "Estimates are used only if the source can't supply them.",
              "",
              "## 5. Outputs",
              "",
              "| File | Purpose |", "| --- | --- |",
              "| `data/processed_data/brightleaf_mmm_weekly.csv` | Clean joined dataset (input to Stage 5) |",
              "| `data/processed_data/canonical/*.csv` | 12 clean ER tables |",
              "| `data/processed_data/brightleaf_mmm.db` | Same 12 tables in SQLite with primary and foreign keys |",
              "| `reports/data_quality/dq_checks.csv` | Every issue raised (stress test before/after fix, final dataset) |",
              "| `reports/data_quality/dq_stress_test/` | The corrupted copy and the list of injected errors |",
              ""]
    (DQ_REPORTS / "dq_report.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
