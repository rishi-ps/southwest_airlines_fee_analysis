"""Download the T-100 segment summary by carrier and month (domestic passengers, seats,
departures) from BTS's open-data portal (data.bts.gov, Socrata API).

It is a cross-check on the route-level T-100 totals and is available a few weeks sooner.

Usage: python src/02_download_reference.py
"""
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

# Carrier names as they appear in the BTS summary -> IATA codes used in the flight data
CARRIERS = {
    "Southwest Airlines Co.": "WN",
    "American Airlines Inc.": "AA",
    "Delta Air Lines Inc.": "DL",
    "United Air Lines Inc.": "UA",
    "Alaska Airlines Inc.": "AS",
    "JetBlue Airways": "B6",
    "Spirit Air Lines": "NK",
    "Frontier Airlines Inc.": "F9",
    "Allegiant Air": "G4",
    "Hawaiian Airlines Inc.": "HA",
    "Sun Country Airlines d/b/a MN Airlines": "SY",
    "Breeze Aviation Group DBA  Breeze": "MX",
    "TEM Enterprises dba  Avelo Airlines": "XP",
}


def socrata(url: str, params: dict, page: int = 50000) -> pd.DataFrame:
    frames, offset = [], 0
    while True:
        r = requests.get(url, params={**params, "$limit": page, "$offset": offset}, timeout=300)
        r.raise_for_status()
        rows = r.json()
        if not rows:
            break
        frames.append(pd.DataFrame(rows))
        offset += page
        if len(rows) < page:
            break
    return pd.concat(frames, ignore_index=True)


def t100_carrier_month() -> None:
    names = ", ".join(f"'{n}'" for n in CARRIERS)
    df = socrata(
        "https://data.bts.gov/resource/q4tb-tbff.json",
        {
            "$select": "carrier, reporting_month, domestic_departures, domestic_passengers, "
                       "domestic_seats, domestic_distance_flight",
            "$where": f"reporting_month >= '2019-01-01' AND carrier in ({names})",
        },
    )
    df["carrier_code"] = df["carrier"].map(CARRIERS)
    df["month"] = pd.to_datetime(df["reporting_month"]).dt.date
    num = ["domestic_departures", "domestic_passengers", "domestic_seats", "domestic_distance_flight"]
    df[num] = df[num].astype(float)
    df = df[["carrier_code", "carrier", "month", *num]].sort_values(["carrier_code", "month"])
    out = RAW / "t100_carrier_month.csv"
    df.to_csv(out, index=False)
    print(f"T-100 carrier-month: {len(df):,} rows, through {df['month'].max()} -> {out.name}")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    t100_carrier_month()
