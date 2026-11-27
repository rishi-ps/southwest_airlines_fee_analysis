"""Parse DOT Air Travel Consumer Reports (PDFs in data/raw/atcr/) into data/raw/complaints.csv.

Usage: python src/04_parse_complaints.py

DOT's site doesn't allow scripted downloads, so the PDFs are saved by hand from
https://www.transportation.gov/airconsumer/air-travel-consumer-reports
If the folder is empty, an empty complaints table is written so the rest of the pipeline runs.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ATCR = ROOT / "data" / "raw" / "atcr"
OUT = ROOT / "data" / "raw" / "complaints.csv"
COLUMNS = ["month", "carrier_code", "complaints", "enplanements", "complaints_per_100k", "source_file"]


def main() -> None:
    pdfs = sorted(ATCR.glob("*.pdf")) if ATCR.exists() else []
    rows: list[dict] = []
    if pdfs:
        raise NotImplementedError("parser to be written once the report PDFs are available")
    df = pd.DataFrame(rows, columns=COLUMNS)
    df.to_csv(OUT, index=False)
    print(f"{len(pdfs)} reports -> {len(df)} airline-months in {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
