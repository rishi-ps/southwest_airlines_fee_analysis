"""Download BTS Marketing Carrier On-Time Performance files and keep a slim Parquet per month.

Usage: python src/01_download_ontime.py 202301 202609

One row per scheduled flight by the larger U.S. airlines. The marketing-carrier version
names the brand the ticket was sold under (e.g. a SkyWest flight sold as Delta Connection
counts as DL), which is what matters when comparing Southwest with rivals on a route.
Each month is ~35 MB zipped; the slim Parquet keeps only the columns this project uses.
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

URL = ("https://transtats.bts.gov/PREZIP/"
       "On_Time_Marketing_Carrier_On_Time_Performance_Beginning_January_2018_{y}_{m}.zip")
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "ontime"
COLS = {
    "FlightDate": "flight_date",
    "Marketing_Airline_Network": "marketing_carrier",
    "Operating_Airline ": "operating_carrier",  # trailing space is in the BTS header
    "Origin": "origin",
    "Dest": "dest",
    "OriginCityMarketID": "origin_city_market_id",
    "DestCityMarketID": "dest_city_market_id",
    "Cancelled": "cancelled",
    "Diverted": "diverted",
    "ArrDel15": "arr_del15",
    "Distance": "distance",
}


def months(start: str, end: str):
    y, m = int(start[:4]), int(start[4:])
    while (y, m) <= (int(end[:4]), int(end[4:])):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def fetch(y: int, m: int) -> None:
    out = OUT / f"ontime_{y}{m:02d}.parquet"
    if out.exists():
        print(f"{y}-{m:02d} already downloaded")
        return
    r = requests.get(URL.format(y=y, m=m), timeout=600)
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(name) as f:
            df = pd.read_csv(f, usecols=lambda c: c in COLS or c.strip() in COLS,
                             dtype={"Origin": str, "Dest": str}, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns={k.strip(): v for k, v in COLS.items()})
    df["flight_date"] = pd.to_datetime(df["flight_date"]).dt.date
    for c in ["cancelled", "diverted", "arr_del15"]:
        df[c] = df[c].fillna(0).astype("int8")
    df["distance"] = df["distance"].astype("float32")
    df.to_parquet(out, index=False)
    print(f"{y}-{m:02d}: {len(df):,} flights")


if __name__ == "__main__":
    start, end = (sys.argv[1], sys.argv[2]) if len(sys.argv) == 3 else ("202301", "202609")
    OUT.mkdir(parents=True, exist_ok=True)
    for y, m in months(start, end):
        fetch(y, m)
