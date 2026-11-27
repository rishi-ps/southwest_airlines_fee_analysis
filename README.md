# Southwest Airlines Fee Change Impact Analysis

**Did Southwest lose travelers to rivals after it ended free checked bags and open seating?**

Built with SQL in dbt (DuckDB locally, BigQuery-ready) and Python (statsmodels, matplotlib) on 28.4 million flight records and 1.2 million route-level traffic records (January 2023 – August 2026). The repo also includes a one-page dashboard image.

## The short version

For decades, Southwest stood out for two things: two free checked bags and open seating, where passengers picked any seat when boarding. Both ended:

- **May 28, 2025:** Southwest started charging for checked bags, and launched cheaper Basic fares, on tickets bought from that day.
- **January 27, 2026:** its first flights with assigned seats took off.

The question is whether travelers responded by switching to other airlines. This project measures Southwest's **passenger share**, its percentage of all travelers, on the 439 routes where travelers could pick a rival.

Share can fall for two very different reasons, and the analysis separates them:

1. **Travelers leave** (lower demand): Southwest's planes get emptier.
2. **Southwest flies fewer seats** (lower capacity): there is simply less Southwest to choose.

**Results:**
- Southwest **did not measurably lose travelers to rivals.** Its passenger share on shared routes moved by −0.14 percentage points from 32.6%, which is not statistically significant.
- Where its share did slip, it was because **Southwest cut seats**, not because its planes emptied out. After assigned seating began, its planes actually got slightly *fuller* compared with rivals'.
- **Spirit Airlines' collapse hides part of the loss.** On routes Spirit didn't fly, Southwest's share fell about 1 point (3%), but that too came from seat cuts.
- Southwest's share of all U.S. domestic passengers was 19.6% before and 19.6% after.

![Southwest's passenger and seat share on shared routes](outputs/figures/01_share_on_shared_routes.png)

## Background

A few terms used throughout:

- **Overlap route:** a route that Southwest and at least one rival both fly regularly, so travelers have a choice. These are the only routes where switching can show up.
- **Seat share:** Southwest's percentage of all seats flown on a route. It measures capacity.
- **Load factor:** the percentage of seats filled with passengers. Emptier planes mean a lower load factor.
- **pts (percentage points):** the difference between two percentages. A share going from 32.6% to 32.5% is −0.1 pts.
- **95% confidence interval (CI):** the range the true effect most likely falls in. If it includes zero, the effect is not statistically significant.

## Key findings

How to read the table:
- Each result compares a period after the changes with **the same months in the year before bag fees**, on the same routes.
- The **demand part** is passenger share minus seat share (explained in Method). If travelers had left Southwest, it would turn negative.

| On the 439 routes Southwest shares with rivals | Result (95% CI) |
|---|---|
| Southwest's passenger share, Jun 2025 – Aug 2026 vs. the year before | **−0.14 pts** (−0.55 to +0.28), from 32.6%: a **0.4%** relative change, not statistically significant |
| Bag fees only (Jun 2025 – Jan 2026) | +0.03 pts (−0.35 to +0.40) |
| Bag fees + assigned seats (Feb – Aug 2026) | −0.33 pts (−0.86 to +0.20) |
| … of which capacity (seat share), Feb – Aug 2026 | −0.56 pts (−1.09 to −0.03): Southwest cut seats |
| … of which demand (passenger share − seat share), Feb – Aug 2026 | **+0.23 pts** (+0.10 to +0.35): its planes got slightly *fuller* than rivals' |
| Excluding the 198 routes Spirit flew (Spirit's collapse sent Southwest extra travelers there) | **−1.07 pts** (−1.48 to −0.66), a **3.0%** relative drop, from 35.6%; demand part −0.07 (−0.29 to +0.14) |
| Same comparison one year earlier, before any fee change (placebo) | −1.60 pts, of which seat share −1.69 and demand +0.09 |
| Southwest's share of all U.S. domestic passengers | 19.6% before and 19.6% after |
| Routes where Southwest's share fell 1 pt or more | 189, of which 161 mostly from flight cuts and 28 mostly from emptier planes |

A **placebo test** runs the same analysis at a time when nothing changed. If it shows an "effect" anyway, part of the main result comes from something else, such as a trend that was already under way.

## What it means

1. **The fees didn't push travelers away at scale.**
   - Southwest's load factor on shared routes stayed 6.5 to 7 points below rivals', before and after: 75.2% vs. 81.9% in the baseline year, and 74.7% vs. 81.2% in the following 12 months.
   - The demand part dipped about 0.5 points in June and July 2025, the first two months of bag fees. It recovered by August and stayed close to or above zero after that.
2. **Share losses came from Southwest's own seat cuts.** Those cuts were already happening in 2024, and on a larger scale (see the placebo). Of the 189 routes where Southwest lost a point or more of share, 161 lost it mainly through fewer seats.
3. **Spirit's collapse hides some of the loss.** On routes without Spirit, Southwest's share fell about 1 point (3%). On routes where a legacy airline (American, Delta, United, Alaska or Hawaiian) was the main rival, it fell 0.7 points. In both cases the demand part is close to zero, so those losses are flight cuts too.
4. **For pricing:**
   - Charging for bags and seats did not cost Southwest load factor compared with rivals. It added the fees without a measurable loss of travelers in the first 15 months.
   - Fare and fee revenue aren't in the public data, so the net revenue effect isn't measured here.
   - The risk to watch is capacity: share follows seats, and the routes Southwest trims are the ones where it loses ground.

## Dashboard

[`outputs/dashboard.png`](outputs/dashboard.png) puts the results on one page:
- headline estimates
- Southwest's passenger and seat share
- load factors compared with rivals
- month-by-month flight cuts vs. lost travelers
- the routes with the largest share losses, and where each route's change came from
- results by route group
- airline-wide cancellations

A complaints panel will appear once the DOT reports are added. Rebuild it with `python src/06_dashboard.py`.

![Dashboard](outputs/dashboard.png)

## Method

### Data

| Source | What it gives | Rows |
|---|---|---|
| [BTS T-100 Domestic Segment](https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4%20Pn44vr45) | Passengers, seats and departures by airline, airport pair and month | 1.2 million (Jan 2023 – Aug 2026) |
| [BTS Marketing Carrier On-Time Performance](https://www.transtats.bts.gov/PREZIP/) | Every scheduled flight by the larger U.S. airlines, with the brand it was sold under | 28.4 million (Jan 2023 – Sep 2026) |
| [BTS T-100 summary by carrier](https://data.bts.gov/d/q4tb-tbff) | Published monthly totals per airline, used to check the route-level data | 1,152 |
| [DOT Air Travel Consumer Reports](https://www.transportation.gov/airconsumer/air-travel-consumer-reports) | Complaints per airline and month | Not yet parsed (see Reproduce) |

BTS is the Bureau of Transportation Statistics, part of the U.S. Department of Transportation (DOT).

Two cleaning steps matter:

- **Routes are city pairs, counted in both directions.**
  - BTS city markets group nearby airports. For example, Dallas Love Field (Southwest) and DFW (American) count as one Dallas market.
  - That matches the choice a traveler actually makes.
- **Regional flights count for the brand they're sold under.**
  - SkyWest, Republic, Envoy and other regional airlines report their own traffic. But a SkyWest flight sold as Delta Connection competes as Delta.
  - So each regional airline's passengers on a route are split across brands, in proportion to its flights sold under each brand that month (from the on-time records).
  - One dbt test checks that the split neither creates nor loses passengers. Another checks that route-level totals match BTS's published airline totals within 1%.

### Which routes

- An **overlap route** is one where Southwest and at least one rival brand each flew at least 12 times a month (about three times a week), in every one of the 12 months before bag fees (June 2024 – May 2025).
- There are 439 of them, carrying 86% of Southwest's passengers in that year.
- The 80 routes Southwest flew with no rival at all are used as a comparison group.

### Separating lost demand from flight cuts

A drop in Southwest's passenger share can mean travelers left (demand), or Southwest flew fewer seats on the route (capacity). The two are separated exactly:

> **passenger share = seat share + (passenger share − seat share)**

- **Seat share** is the capacity part.
- **The second term is the demand part.** It is positive when Southwest's planes are fuller than the route average. It falls when travelers leave Southwest faster than Southwest removes seats.
- In other words, passenger share = seat share × Southwest's load factor ÷ the route's load factor. A dbt test checks this on every row.

### Comparison

Each month after the change is compared with **the same calendar month, on the same route, in the 12 months before bag fees**. This way, seasons and differences between routes cancel out. (In statistics, these are called **route × calendar-month fixed effects**.)

- Routes are weighted by their baseline passengers, so the result describes the typical traveler rather than the typical route.
- Standard errors are **clustered by route**, because months on the same route aren't independent.
- Periods:
  - **Bag fees:** June 2025 – January 2026
  - **Bag fees + assigned seats:** February – August 2026 (the latest T-100 month)

**Why compare only with the 12 months just before?** Southwest was already shrinking on these routes in 2024, before any fee change (Figure 2, left).
- Running the same comparison one year earlier, with a fake "policy" in June 2024, gives a −1.6-point "effect" on passenger share.
- All of it is seat cuts. The demand part doesn't change (+0.09 points, not significant).
- A longer before/after comparison would wrongly blame the fees for cuts that were already under way.

![Capacity vs. demand, month by month](outputs/figures/02_capacity_vs_demand.png)

### Robustness

A **robustness check** reruns the analysis with different choices, to see whether the answer holds.

| Check | Passenger share (pts) | Demand part (pts) |
|---|---|---|
| Main estimate, all months since bag fees | −0.14 (−0.55 to +0.28) | +0.08 (−0.03 to +0.20) |
| Excluding routes Spirit flew | −1.07 (−1.48 to −0.66) | −0.07 (−0.29 to +0.14) |
| Excluding July (the 2024 baseline was hit by the CrowdStrike outage) | +0.01 (−0.40 to +0.43) | +0.13 (+0.01 to +0.25) |
| Every route weighted equally | −0.30 (−0.84 to +0.24) | −0.06 (−0.17 to +0.06) |

**A second test uses the 80 routes Southwest flies alone,** where travelers can't switch airlines.
- If travelers had left for rivals, Southwest's load factor would have fallen more on shared routes than on these.
- It did the opposite: shared-route load factor rose **2.1 points** (1.1 to 3.0) compared with Southwest-only routes.

**Breakdowns by route type** (leisure, distance, main rival, Southwest's starting share) are in `outputs/tables/heterogeneity.csv`. Most differences between groups follow Spirit's exit: leisure routes, and routes with a low-cost main rival, gained share for Southwest.

![Load factors on shared routes](outputs/figures/03_load_factors.png)

![Routes with the largest share losses](outputs/figures/04_most_affected_routes.png)

### Complaints

Complaints to DOT per 100,000 passengers come from DOT's monthly Air Travel Consumer Reports. `src/04_parse_complaints.py` parses them once the report PDFs are saved (see Reproduce). This section will then compare Southwest with American, Delta and United.

## Limitations

- **The changes came bundled.** Bag fees launched the same day as Basic fares and other fare changes. Assigned seating came with new seat options and boarding rules. The analysis measures the whole package, not each piece.
- **Fares aren't observed.** If Southwest cut fares to keep planes full, lost demand would show up as lower revenue rather than emptier planes. The public fare data (DB1B) is published with a long delay and doesn't yet cover the period after bag fees.
- **Flight cuts can be a response to demand.** The capacity part counts Southwest's own seat decisions, and some cuts may have been reactions to weaker bookings. However, seat cuts of the same size were already under way in 2024, a year before the fee changes.
- **Spirit's collapse is a confounder**, a second event mixed up with the one being measured.
  - Spirit's domestic passengers fell from about 3.7 million a month in mid-2024 to under 2 million by late 2025, and to almost none from May 2026 (BTS T-100 carrier totals).
  - That freed up travelers on Spirit routes at the same time as Southwest's changes, so results are reported with and without the routes Spirit flew.
- **Overlap routes only.** Routes where Southwest has no rival can't show switching, so they are only a comparison group.

## Project structure

```
src/01_download_ontime.py        BTS on-time flights -> slim monthly Parquet (data/raw/ontime/)
src/02_download_reference.py     BTS T-100 carrier-month totals (data/raw/t100_carrier_month.csv)
src/03_download_t100.py          BTS T-100 route-level traffic via the TranStats form (data/raw/t100/)
src/04_parse_complaints.py       DOT Air Travel Consumer Report PDFs -> data/raw/complaints.csv
src/05_analysis.py               estimates, robustness, route ranking, figures
src/06_dashboard.py              one-page dashboard image (outputs/dashboard.png)
src/load_bigquery.py             load data/raw into BigQuery for the bigquery dbt target
dbt/                             dbt project: staging -> intermediate -> marts, with tests
  models/staging/                one cleaned view per source
  models/intermediate/           brand split for regional airlines; city-pair routes; city names
  models/marts/                  dim_routes, fct_route_month, fct_carrier_month, fct_complaints_month
  seeds/                         airline types and brands; leisure city markets
  tests/                         share identity, passenger conservation, T-100 reconciliation
outputs/tables/                  result tables (CSV)
outputs/figures/                 charts used above
outputs/dashboard.png            the dashboard
```

## Reproduce

Needs Python 3.11+ and about 1.5 GB of free disk space while downloading.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/01_download_ontime.py 202301 202609   # ~45 files, about 45 minutes
python src/02_download_reference.py
python src/03_download_t100.py 2023 2026          # a few minutes; TranStats is sometimes down for maintenance
python src/04_parse_complaints.py                 # needs the report PDFs in data/raw/atcr/ (see below)
(cd dbt && dbt build --profiles-dir .)            # builds data/warehouse.duckdb and runs all tests
python src/05_analysis.py
python src/06_dashboard.py
```

**Complaint reports.** DOT's site doesn't allow scripted downloads. Save the monthly Air Travel Consumer Report PDFs from the link in the data table into `data/raw/atcr/` with your browser, then rerun from `04_parse_complaints.py`.

**BigQuery.** The same dbt models run on BigQuery. The SQL avoids DuckDB-only syntax, and the few differences (building dates, safe division, types) live in `dbt/macros/cross_db.sql`:

```bash
pip install dbt-bigquery google-cloud-bigquery
gcloud auth application-default login
export SW_GCP_PROJECT=<your-project-id>
python src/load_bigquery.py
(cd dbt && dbt build --profiles-dir . --target bigquery)
```
