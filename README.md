# Southwest Airlines Fee Change Impact Analysis

**Did Southwest lose travelers to rivals after it ended free checked bags and open seating?**

Built with SQL in dbt (DuckDB locally, BigQuery-ready) and Python (statsmodels, matplotlib) on 28.4 million flight records and 1.2 million route-level traffic records (January 2023 – August 2026).

**[View the dashboard](https://rishi-ps.github.io/dashboards/southwest-fees.html)**: the three findings, the two charts behind them and the key estimates on one page.

## The question

Southwest dropped two things that set it apart for decades:
- **May 28, 2025:** checked bags stopped being free (Basic fares launched the same day).
- **January 27, 2026:** the first flights with assigned seats took off.

This project measures Southwest's **passenger share** (its percentage of all travelers) on the **439 routes it shares with rivals**, where travelers could switch. A drop in share can have two causes, and the analysis separates them:

- **Demand:** travelers left, so Southwest's planes got emptier.
- **Capacity:** Southwest flew fewer seats.

## Conclusions

1. **Southwest did not measurably lose travelers to rivals.** Its passenger share on shared routes changed by **−0.14 percentage points** (95% CI −0.55 to +0.28) from 32.6%, which is not statistically significant. Its share of all U.S. domestic passengers was 19.6% both before and after.
2. **Where share slipped, Southwest had cut seats.** After assigned seating, its seat share fell 0.56 points, but its planes got slightly *fuller* than rivals' (demand part +0.23 points). Of the 189 routes where it lost 1 point or more of share, 161 lost it mainly through fewer seats.
3. **Spirit's collapse hides part of the loss, but that loss is also seat cuts.** On routes Spirit didn't fly, Southwest's share fell 1.07 points (3.0%), with a demand part of about zero.
4. **The seat cuts started before the fees.** The same comparison in 2024, a year before any fee change, shows an even larger seat-driven drop (−1.60 points).
5. **For pricing:** Southwest added bag and seat fees without measurably losing travelers in the first 15 months. The risk is capacity, not demand: share follows seats. Revenue isn't in the public data, so the net revenue effect isn't measured.

![Southwest's passenger and seat share on shared routes](outputs/figures/01_share_on_shared_routes.png)

## Key results

Each result compares a period after the changes with **the same months in the year before bag fees**, on the same routes. **pts** = percentage points. The range in brackets is the 95% confidence interval: the range the true effect most likely falls in.

| On the 439 shared routes | Passenger share | Of which: seat share (capacity) | Of which: demand |
|---|---|---|---|
| All months, Jun 2025 – Aug 2026 | **−0.14** (−0.55 to +0.28) | | +0.08 (−0.03 to +0.20) |
| Bag fees only, Jun 2025 – Jan 2026 | +0.03 (−0.35 to +0.40) | | |
| Bag fees + assigned seats, Feb – Aug 2026 | −0.33 (−0.86 to +0.20) | −0.56 (−1.09 to −0.03) | **+0.23** (+0.10 to +0.35) |
| Excluding the 198 routes Spirit flew | **−1.07** (−1.48 to −0.66) | | −0.07 (−0.29 to +0.14) |
| Placebo: same test one year earlier | −1.60 | −1.69 | +0.09 |

Load factor (the percentage of seats filled) stayed 6.5 to 7 points below rivals' throughout: 75.2% vs. 81.9% in the baseline year, and 74.7% vs. 81.2% in the following 12 months. The demand part dipped about 0.5 points in June–July 2025, the first two months of bag fees, then recovered.

## Method

### Data

| Source | What it gives | Rows |
|---|---|---|
| [BTS T-100 Domestic Segment](https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4%20Pn44vr45) | Passengers, seats and departures by airline, route and month | 1.2M (Jan 2023 – Aug 2026) |
| [BTS Marketing Carrier On-Time Performance](https://www.transtats.bts.gov/PREZIP/) | Every scheduled flight, with the brand it was sold under | 28.4M (Jan 2023 – Sep 2026) |
| [BTS T-100 summary by carrier](https://data.bts.gov/d/q4tb-tbff) | Published airline totals, used to check the route data | 1,152 |
| [DOT Air Travel Consumer Reports](https://www.transportation.gov/airconsumer/air-travel-consumer-reports) | Complaints per airline (not yet parsed) | |

Two cleaning steps matter:
- **Routes are city pairs, counted in both directions.** Nearby airports are grouped, so Dallas Love Field (Southwest) and DFW (American) count as one Dallas market, matching the choice a traveler makes.
- **Regional flights count for the brand they're sold under.** A SkyWest flight sold as Delta Connection competes as Delta. Each regional airline's passengers are split across brands in proportion to its flights sold under each one. dbt tests check that this split neither creates nor loses passengers, and that route totals match BTS's airline totals within 1%.

### Routes

An **overlap route** is one where Southwest and at least one rival each flew at least 12 times a month, in every one of the 12 months before bag fees (June 2024 – May 2025). There are 439, carrying 86% of Southwest's passengers. The 80 routes Southwest flew alone are a comparison group.

### Separating demand from capacity

> **passenger share = seat share + (passenger share − seat share)**

- **Seat share** is the capacity part.
- **The difference is the demand part.** It falls when travelers leave Southwest faster than Southwest removes seats. A dbt test checks this identity on every row.

### Comparison

- Each month after the change is compared with the same calendar month, on the same route, in the 12 months before bag fees (**route × calendar-month fixed effects**), so seasons and route differences cancel out.
- Routes are weighted by baseline passengers, and standard errors are clustered by route.
- **Why only the 12 months before?** Southwest was already cutting seats on these routes in 2024. The placebo test (a fake "policy" in June 2024) shows a −1.6-point drop, all from seat cuts. A longer baseline would wrongly blame the fees for those cuts.

![Capacity vs. demand, month by month](outputs/figures/02_capacity_vs_demand.png)

### Robustness

| Check | Passenger share (pts) | Demand part (pts) |
|---|---|---|
| Main estimate | −0.14 (−0.55 to +0.28) | +0.08 (−0.03 to +0.20) |
| Excluding July (the 2024 baseline was hit by the CrowdStrike outage) | +0.01 (−0.40 to +0.43) | +0.13 (+0.01 to +0.25) |
| Every route weighted equally | −0.30 (−0.84 to +0.24) | −0.06 (−0.17 to +0.06) |

- **Southwest-only routes:** if travelers had switched to rivals, Southwest's load factor would have fallen more on shared routes than on routes it flies alone. Instead it rose **2.1 points** (1.1 to 3.0) more on shared routes.
- **By route type:** on routes where a legacy airline (American, Delta, United, Alaska or Hawaiian) was the main rival, share fell 0.7 points, again from seat cuts. Breakdowns by leisure, distance, main rival and starting share are in `outputs/tables/heterogeneity.csv`.

![Load factors on shared routes](outputs/figures/03_load_factors.png)

![Routes with the largest share losses](outputs/figures/04_most_affected_routes.png)

## Dashboard

The [interactive dashboard](https://rishi-ps.github.io/dashboards/southwest-fees.html) is built by `python src/07_build_dashboard.py` into `dashboard/southwest_fee_dashboard.html`.

A static one-page version, [`outputs/dashboard.png`](outputs/dashboard.png), shows the results on one page: estimates, shares, load factors, monthly capacity vs. demand, the most affected routes, route groups and cancellations. Rebuild it with `python src/06_dashboard.py`.

![Dashboard](outputs/dashboard.png)

## Limitations

- **The changes came bundled** with Basic fares, new seat options and boarding rules, so the analysis measures the whole package.
- **Fares aren't observed.** If Southwest cut fares to keep planes full, lost demand would show up as lower revenue, not emptier planes. Public fare data (DB1B) doesn't yet cover this period.
- **Seat cuts may be a response to weak bookings**, though cuts of the same size were already happening in 2024.
- **Spirit's collapse is a confounder** (a second event mixed up with the one being measured). Spirit's monthly domestic passengers fell from about 3.7M in mid-2024 to almost none by May 2026, so results are shown with and without Spirit routes.
- **Complaints aren't analyzed yet.** DOT's report PDFs must be downloaded by hand (see Reproduce).

## Project structure

```
src/01_download_ontime.py        BTS on-time flights -> monthly Parquet (data/raw/ontime/)
src/02_download_reference.py     BTS T-100 airline totals (data/raw/t100_carrier_month.csv)
src/03_download_t100.py          BTS T-100 route-level traffic (data/raw/t100/)
src/04_parse_complaints.py       DOT complaint report PDFs -> data/raw/complaints.csv
src/05_analysis.py               estimates, robustness, route ranking, figures
src/06_dashboard.py              one-page dashboard (outputs/dashboard.png)
src/07_build_dashboard.py        interactive dashboard (dashboard/southwest_fee_dashboard.html)
src/load_bigquery.py             load data/raw into BigQuery
dbt/                             staging -> intermediate -> marts, with tests
outputs/                         tables (CSV), figures, dashboard
dashboard/                       interactive dashboard (template/ holds its HTML, CSS and JavaScript)
```

## Reproduce

Needs Python 3.11+ and about 1.5 GB of free disk space while downloading.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/01_download_ontime.py 202301 202609   # about 45 minutes
python src/02_download_reference.py
python src/03_download_t100.py 2023 2026          # TranStats is sometimes down for maintenance
python src/04_parse_complaints.py                 # needs report PDFs in data/raw/atcr/
(cd dbt && dbt build --profiles-dir .)            # builds data/warehouse.duckdb and runs all tests
python src/05_analysis.py
python src/06_dashboard.py
python src/07_build_dashboard.py                  # interactive dashboard
```

**Complaint reports:** DOT's site blocks scripted downloads. Save the monthly report PDFs into `data/raw/atcr/` with a browser.

**BigQuery:** the same dbt models run on BigQuery. Engine differences live in `dbt/macros/cross_db.sql`.

```bash
pip install dbt-bigquery google-cloud-bigquery
gcloud auth application-default login
export SW_GCP_PROJECT=<your-project-id>
python src/load_bigquery.py
(cd dbt && dbt build --profiles-dir . --target bigquery)
```
