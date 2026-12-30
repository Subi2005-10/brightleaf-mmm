"""
Stage 2 - Clean and process the REAL data (data/raw_data/ -> data/processed_data/real/).

Converts every real source to one weekly grain (weeks start Monday):
  festival dates (daily)        -> weekly 0/1 flags (+ 2 pre-Diwali lead weeks)
  IPL / sale events (ranges)    -> weekly 0/1 flags for every week the range touches
  CPI (monthly)                 -> repeated for each week of its month
and builds the canonical calendar tables of the ER diagram:
  dim_week, dim_event, bridge_week_event, fact_macro_monthly

Run:  python src/stage2_process_real.py
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

from config import N_WEEKS, RAW, REAL, START
checks = []


def check(name, ok, detail=""):
    checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


# ---------------------------------------------------------------- load raw
fest = pd.read_csv(RAW / "festival_dates.csv", parse_dates=["event_date"])
ipl = pd.read_csv(RAW / "ipl_seasons.csv", parse_dates=["start_date", "end_date"])
eco = pd.read_csv(RAW / "ecom_sale_events.csv", parse_dates=["start_date", "end_date"])
cpi = pd.read_csv(RAW / "cpi_monthly.csv")

# ---------------------------------------------------------------- 1. raw-file cleaning checks
check("Festival file: no missing dates", fest.event_date.notna().all())
check("Festival file: no duplicate (festival, date)", not fest.duplicated(["event_key", "event_date"]).any())
check("Festival file: every festival has one date per year (2022-24)",
      (fest.groupby(["event_key", fest.event_date.dt.year]).size() == 1).all() and fest.event_date.dt.year.nunique() == 3)
check("IPL / sale events: end date on or after start date",
      (ipl.end_date >= ipl.start_date).all() and (eco.end_date >= eco.start_date).all())
check("CPI: 36 consecutive months, no gaps or duplicates",
      len(cpi) == 36 and cpi.month.is_unique and
      list(cpi.month) == [p.strftime("%Y-%m") for p in pd.period_range("2022-01", "2024-12", freq="M")])
check("CPI: values in a plausible range (0-15%)", cpi.cpi_yoy_pct.between(0, 15).all(),
      f"min {cpi.cpi_yoy_pct.min()}, max {cpi.cpi_yoy_pct.max()}")

# ---------------------------------------------------------------- 2. dim_week
weeks = pd.date_range(START, periods=N_WEEKS, freq="W-MON")
dim_week = pd.DataFrame({"week_start": weeks, "week_end": weeks + pd.Timedelta(days=6)})
dim_week["month_key"] = dim_week.week_start.dt.strftime("%Y-%m")
dim_week["year"] = dim_week.week_start.dt.year
dim_week["iso_week"] = dim_week.week_start.dt.isocalendar().week.astype(int)
dim_week["season_summer"] = dim_week.week_start.dt.month.isin([4, 5, 6]).astype(int)
dim_week["season_monsoon"] = dim_week.week_start.dt.month.isin([7, 8, 9]).astype(int)
check("Weeks: 156 consecutive Mondays, no gaps", (dim_week.week_start.diff().dropna() == pd.Timedelta(days=7)).all()
      and (dim_week.week_start.dt.dayofweek == 0).all())
check("Weeks: no duplicates", dim_week.week_start.is_unique)


def week_of(date):
    """Monday of the week that contains `date`."""
    d = pd.Timestamp(date)
    return d - pd.Timedelta(days=d.dayofweek)


# ---------------------------------------------------------------- 3. dim_event (all events, one table)
ev_rows = [dict(event_id=r.event_id, event_key=r.event_key, event_name=r.event_name, event_type="festival",
                start_date=r.event_date.date(), end_date=r.event_date.date(), source=r.source) for r in fest.itertuples()]
for i, r in enumerate(ipl.itertuples(), 1):
    ev_rows.append(dict(event_id=f"IPL{i:02d}", event_key="ipl", event_name=r.season, event_type="sport",
                        start_date=r.start_date.date(), end_date=r.end_date.date(), source=r.source))
for i, r in enumerate(eco.itertuples(), 1):
    ev_rows.append(dict(event_id=f"ECO{i:02d}", event_key="ecom_sale", event_name=r.event_name, event_type="ecom",
                        start_date=r.start_date.date(), end_date=r.end_date.date(), source=r.source))
dim_event = pd.DataFrame(ev_rows)
check("Events: unique event_id", dim_event.event_id.is_unique, f"{len(dim_event)} events")

# ---------------------------------------------------------------- 4. bridge_week_event (which events fall in which week)
br = []
for r in dim_event.itertuples():
    s, e = pd.Timestamp(r.start_date), pd.Timestamp(r.end_date)
    for w in weeks[(weeks + pd.Timedelta(days=6) >= s) & (weeks <= e)]:
        br.append(dict(week_start=w, event_id=r.event_id, is_lead_week=0))
    if r.event_key == "diwali":                      # 2 pre-festival buying weeks before Diwali week
        dw = week_of(s)
        for k in (1, 2):
            br.append(dict(week_start=dw - pd.Timedelta(weeks=k), event_id=r.event_id, is_lead_week=1))
bridge = pd.DataFrame(br).sort_values(["week_start", "event_id"]).reset_index(drop=True)
last_day = weeks[-1] + pd.Timedelta(days=6)
in_window = dim_event[(pd.to_datetime(dim_event.start_date) <= last_day) & (pd.to_datetime(dim_event.end_date) >= weeks[0])]
outside = dim_event[~dim_event.event_id.isin(in_window.event_id)]
check("Bridge: every event inside the modelling window mapped to at least one week",
      set(in_window.event_id) <= set(bridge.event_id),
      "outside window (kept in dim_event, no week): " + ", ".join(f"{r.event_name} {r.start_date}" for r in outside.itertuples())
      if len(outside) else "")
check("Bridge: no duplicate (week, event)", not bridge.duplicated(["week_start", "event_id"]).any())

# ---------------------------------------------------------------- 5. weekly calendar flags (what the model uses)
b = bridge.merge(dim_event[["event_id", "event_key"]], on="event_id")
def flag(keys, lead=0):
    hit = b[b.event_key.isin(keys) & (b.is_lead_week == lead)].week_start
    return weeks.isin(hit).astype(int)

cal = dim_week[["week_start"]].copy()
cal["fest_diwali"] = flag(["diwali"])
cal["fest_pre_diwali"] = flag(["diwali"], lead=1)
cal["fest_dussehra_navratri"] = flag(["dussehra", "navratri_start"])
cal["fest_holi"] = flag(["holi"])
cal["fest_eid"] = flag(["eid"])
cal["fest_raksha_bandhan"] = flag(["raksha_bandhan"])
cal["fest_onam"] = flag(["onam"])
cal["fest_pongal"] = flag(["pongal"])
cal["fest_ganesh"] = flag(["ganesh"])
cal["fest_christmas_ny"] = flag(["christmas", "new_year"])
cal["ipl_season"] = flag(["ipl"])
cal["ecom_sale_event"] = flag(["ecom_sale"])
cal = cal.merge(dim_week[["week_start", "season_summer", "season_monsoon"]], on="week_start")

# ---------------------------------------------------------------- 6. CPI: monthly -> weekly
fact_macro_monthly = cpi.rename(columns={"month": "month_key"})[["month_key", "cpi_yoy_pct", "source", "verified"]]
cpi_weekly = dim_week[["week_start", "month_key"]].merge(fact_macro_monthly[["month_key", "cpi_yoy_pct"]], on="month_key", how="left")
check("CPI weekly: every week has a CPI value", cpi_weekly.cpi_yoy_pct.notna().all())
cal = cal.merge(cpi_weekly[["week_start", "cpi_yoy_pct"]], on="week_start")

# ---------------------------------------------------------------- write
for name, d in {"dim_week": dim_week, "dim_event": dim_event, "bridge_week_event": bridge,
                "fact_macro_monthly": fact_macro_monthly, "calendar_weekly": cal}.items():
    d.to_csv(REAL / f"{name}.csv", index=False)
pd.DataFrame(checks).to_csv(REAL / "stage2_checks.csv", index=False)

if __name__ == "__main__":
    for c in checks:
        print(f"[{c['result']}] {c['check']}  {c['detail']}")
    print({n: len(d) for n, d in {"dim_week": dim_week, "dim_event": dim_event, "bridge": bridge,
                                  "fact_macro_monthly": fact_macro_monthly, "calendar_weekly": cal}.items()})
    print("flag counts:", cal.drop(columns=["week_start", "cpi_yoy_pct"]).sum().to_dict())
    print("weeks with 2+ events:", int((b[b.is_lead_week == 0].groupby("week_start").size() > 1).sum()))
