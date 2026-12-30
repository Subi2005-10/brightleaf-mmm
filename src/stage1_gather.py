"""
Stage 1 - Data gathering (Objective 2).

Writes every REAL public source to data/raw_data/, one file per source, exactly as gathered
(daily dates, date ranges, monthly values - no weekly conversion yet).

Run:  python src/stage1_gather.py
"""
import shutil
import urllib.request

import holidays
import pandas as pd

from config import RAW
from real_sources import (CPI_YOY, ECOM_SALES, FESTIVAL_NAMES, HOLIDAYS_PACKAGE_FESTIVALS, IPL_SEASONS,
                          MANUAL_FESTIVALS, ROBYN_URL)

HOLIDAYS_URL = "https://pypi.org/project/holidays/"


def gather_festivals() -> pd.DataFrame:
    rows = []
    for d, name in sorted(holidays.India(years=[2022, 2023, 2024]).items()):
        for key_text, key in HOLIDAYS_PACKAGE_FESTIVALS.items():
            if key_text.lower() in name.lower():
                rows.append(dict(event_key=key, event_name=name, event_date=d,
                                 source="Python holidays package (India calendar)",
                                 source_url=HOLIDAYS_URL, licence="MIT"))
    for key, dates in MANUAL_FESTIVALS.items():
        for d in dates:
            rows.append(dict(event_key=key, event_name=FESTIVAL_NAMES[key], event_date=pd.Timestamp(d).date(),
                             source="Public festival calendar (manually recorded)", source_url="",
                             licence="Public facts (dates are not copyrightable)"))
    fest = pd.DataFrame(rows).sort_values("event_date").reset_index(drop=True)
    fest.insert(0, "event_id", [f"EV{i + 1:03d}" for i in range(len(fest))])
    fest["event_type"] = "festival"
    return fest


def gather_ipl() -> pd.DataFrame:
    return pd.DataFrame([dict(season=f"IPL {s[:4]}", start_date=s, end_date=e,
                              days=(pd.Timestamp(e) - pd.Timestamp(s)).days + 1,
                              source=f"Wikipedia: {s[:4]} Indian Premier League",
                              source_url=f"https://en.wikipedia.org/wiki/{s[:4]}_Indian_Premier_League",
                              licence="CC BY-SA 4.0") for s, e in IPL_SEASONS])


def gather_ecom() -> pd.DataFrame:
    def name(start):
        m = pd.Timestamp(start).month
        return "Republic Day sale" if m == 1 else ("Prime Day" if m == 7 else "Great Indian Festival / Big Billion Days")
    return pd.DataFrame([dict(event_name=name(s), start_date=s,
                              end_date=str((pd.Timestamp(s) + pd.Timedelta(days=d - 1)).date()),
                              duration_days=d, platform="Amazon / Flipkart", accuracy="approximate (±3 days)",
                              source="Public sale announcements (news / platform pages)") for s, d in ECOM_SALES])


def gather_cpi() -> pd.DataFrame:
    return pd.DataFrame([dict(month=m, cpi_yoy_pct=v,
                              source="OECD series INDCPALTT02GYM via FRED" if m <= "2023-10" else "MOSPI CPI monthly press release",
                              source_url="https://fred.stlouisfed.org/series/INDCPALTT02GYM" if m <= "2023-10" else "https://www.mospi.gov.in",
                              verified="yes - checked against FRED table" if m <= "2023-10" else "to verify against MOSPI release")
                         for m, v in CPI_YOY.items()])


def gather_robyn_benchmark() -> str:
    """Benchmark dataset (Meta Robyn). Downloaded if the network allows; otherwise keep the committed copy."""
    target = RAW / "benchmarks" / "robyn_dt_simulated_weekly.csv"
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        return "already present"
    try:
        with urllib.request.urlopen(ROBYN_URL, timeout=20) as r, open(target, "wb") as f:
            shutil.copyfileobj(r, f)
        return "downloaded"
    except Exception as e:  # noqa: BLE001
        return f"not downloaded ({e.__class__.__name__}) - download manually from {ROBYN_URL}"


if __name__ == "__main__":
    outputs = {"festival_dates.csv": gather_festivals(), "ipl_seasons.csv": gather_ipl(),
               "ecom_sale_events.csv": gather_ecom(), "cpi_monthly.csv": gather_cpi()}
    for fname, d in outputs.items():
        d.to_csv(RAW / fname, index=False)
        print(f"raw_data/{fname:24s} {len(d):3d} rows")
    print("benchmark (Robyn):", gather_robyn_benchmark())
