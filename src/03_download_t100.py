"""Download BTS T-100 Domestic Segment (U.S. Carriers) data, one year per request.

Usage: python src/03_download_t100.py 2023 2026

T-100 has one row per carrier, route (origin -> destination airport), aircraft type and month,
with passengers, seats and departures. It is only offered through TranStats' download form,
so this script fills in that form: it reads the page, ticks the fields below and submits.
TranStats is sometimes down for database maintenance; rerun later if a year fails.
"""
import io
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

FORM = ("https://www.transtats.bts.gov/DL_SelectFields.aspx"
        "?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4%20Pn44vr45")
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "t100"
FIELDS = [
    "YEAR", "MONTH", "UNIQUE_CARRIER", "CARRIER_NAME", "CLASS",
    "ORIGIN", "ORIGIN_CITY_MARKET_ID", "ORIGIN_CITY_NAME",
    "DEST", "DEST_CITY_MARKET_ID", "DEST_CITY_NAME",
    "AIRCRAFT_CONFIG", "DEPARTURES_SCHEDULED", "DEPARTURES_PERFORMED",
    "SEATS", "PASSENGERS", "DISTANCE",
]


def hidden_fields(page: str) -> dict:
    return {
        name: value
        for name, value in re.findall(
            r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', page)
        if name.startswith("__")
    }


def fetch(year: int, session: requests.Session) -> None:
    out = OUT / f"t100_segment_{year}.parquet"
    page = session.get(FORM, timeout=120)
    if "Maintenance" in page.url:
        raise RuntimeError("TranStats is down for maintenance; try again later")
    data = {
        **hidden_fields(page.text),
        "cboGeography": "All",
        "cboYear": str(year),
        "cboPeriod": "All",
        "chkDownloadZip": "on",
        "btnDownload": "Download",
        **{f: "on" for f in FIELDS},
    }
    r = session.post(FORM, data=data, timeout=1200)
    r.raise_for_status()
    if not r.content.startswith(b"PK"):
        raise RuntimeError(f"{year}: expected a zip file, got {r.headers.get('content-type')}")
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        # The zip also holds a small field-definitions CSV; the data file is the largest one
        name = max((i for i in z.infolist() if i.filename.lower().endswith(".csv")),
                   key=lambda i: i.file_size).filename
        with z.open(name) as f:
            df = pd.read_csv(f, low_memory=False)
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.loc[:, ~df.columns.str.startswith("unnamed")]
    for c in ["origin", "dest", "unique_carrier", "class", "carrier_name",
              "origin_city_name", "dest_city_name"]:
        df[c] = df[c].astype(str)
    df.to_parquet(out, index=False)
    print(f"{year}: {len(df):,} rows, months {df['month'].min()}-{df['month'].max()}")


if __name__ == "__main__":
    first, last = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (2023, 2026)
    OUT.mkdir(parents=True, exist_ok=True)
    with requests.Session() as s:
        s.headers["User-Agent"] = "southwest-fee-analysis (research script)"
        for y in range(first, last + 1):
            fetch(y, s)
