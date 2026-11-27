"""Build the interactive dashboard (dashboard/southwest_fee_dashboard.html).

Reads the result tables written by src/05_analysis.py, so every number on the page
comes from the analysis. Uses only the Python standard library.

    python src/07_build_dashboard.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
TAB = OUT / "tables"
TEMPLATE = ROOT / "dashboard" / "template"
TARGET = ROOT / "dashboard" / "southwest_fee_dashboard.html"

OUTCOME_KEY = {"Passenger share": "share", "Seat share (capacity)": "capacity", "Passenger minus seat share (demand)": "demand"}


def rows(name: str) -> list[dict]:
    with (TAB / name).open(newline="") as f:
        return list(csv.DictReader(f))


def est(x: dict) -> dict:
    return {"outcome": OUTCOME_KEY[x["outcome"]], "est": round(float(x["effect_pts"]), 2),
            "lo": round(float(x["ci_low_pts"]), 2), "hi": round(float(x["ci_high_pts"]), 2), "p": float(x["p_value"])}


def main() -> None:
    data: dict = {"results": json.loads((OUT / "results.json").read_text())}

    data["main"] = [dict(est(x), period=x["period"], baseline=round(float(x["baseline_share_pct"]), 1)) for x in rows("main_estimates.csv")]
    data["placebo"] = [est(x) for x in rows("placebo.csv")]
    rob = rows("robustness.csv")
    data["robustness"] = [dict(est(x), sample=x["sample"], routes=int(x["routes"]), baseline=round(float(x["baseline_share_pct"]), 1))
                          for x in rob if x["outcome"] in OUTCOME_KEY]
    data["monthly"] = [{"month": x["month_start"], "share": round(float(x["wn_passenger_share"]) * 100, 2),
                        "seat_share": round(float(x["wn_seat_share"]) * 100, 2), "lf": round(float(x["wn_load_factor"]) * 100, 2),
                        "rival_lf": round(float(x["rival_load_factor"]) * 100, 2),
                        "pax": int(float(x["wn_passengers"])), "seats": int(float(x["wn_seats"])),
                        "rival_pax": int(float(x["rival_passengers"])), "rival_seats": int(float(x["rival_seats"]))}
                       for x in rows("overlap_routes_monthly.csv")]

    page = (TEMPLATE / "page.html").read_text()
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    for marker, content in (("/*__CSS__*/", (TEMPLATE / "kit.css").read_text()),
                            ("/*__KIT__*/", (TEMPLATE / "kit.js").read_text()),
                            ("/*__DATA__*/", f"const DATA = {blob};"),
                            ("/*__PAGE__*/", (TEMPLATE / "page.js").read_text())):
        assert marker in page, marker
        page = page.replace(marker, content)
    TARGET.write_text(page)
    print(f"Wrote {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
