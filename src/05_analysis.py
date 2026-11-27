"""Estimate how Southwest's bag fees and assigned seating changed its share of travelers.

Usage: python src/05_analysis.py   (after `dbt build` has filled data/warehouse.duckdb)

Design
------
Unit: city-pair route x month, on "overlap" routes (Southwest and at least one rival flew the
route every month of the 12 months before bag fees, Jun 2024 - May 2025).

Outcome: Southwest's share of the route's passengers, split exactly into
    passenger share = seat share                       (capacity: flights added or cut)
                    + (passenger share - seat share)   (demand: how full Southwest's planes are
                                                        compared with rivals' on the same route)
The demand part is zero when Southwest's load factor equals the route average, and falls
when travelers leave Southwest faster than Southwest removes seats.

Comparison: each post-policy month against the same calendar month in the 12 months before
bag fees, on the same route (route x calendar-month fixed effects), weighted by the route's
baseline passengers, standard errors clustered by route.

Periods: "Bag fees" = Jun 2025 - Jan 2026 (fees apply to tickets bought from May 28, 2025);
"Bag fees + assigned seats" = Feb - Aug 2026 (assigned seats from flights on Jan 27, 2026).
"""
import json
import os
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
DB = os.environ.get("SW_DUCKDB_PATH", str(ROOT / "data" / "warehouse.duckdb"))
TAB = ROOT / "outputs" / "tables"
FIG = ROOT / "outputs" / "figures"

BASE_START, BASE_END = pd.Timestamp("2024-06-01"), pd.Timestamp("2025-05-01")
BAG_START, SEAT_START = pd.Timestamp("2025-06-01"), pd.Timestamp("2026-02-01")
PERIODS = {"bag": "Bag fees (Jun 2025 – Jan 2026)",
           "both": "Bag fees + assigned seats (Feb – Aug 2026)",
           "post": "All months since bag fees (Jun 2025 – Aug 2026)"}
OUTCOMES = {"wn_passenger_share": "Passenger share",
            "wn_seat_share": "Seat share (capacity)",
            "demand_gap": "Passenger minus seat share (demand)"}

# Chart styling: reference palette (dataviz skill), light mode
INK, INK2, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df", "#fcfcfb"
BLUE, ORANGE = "#2a78d6", "#eb6834"
plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.titlelocation": "left", "legend.frameon": False, "lines.linewidth": 2,
})


# ---------------------------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------------------------
def load() -> dict[str, pd.DataFrame]:
    con = duckdb.connect(DB, read_only=True)
    # the raw views were created by dbt with paths relative to the dbt folder
    con.execute(f"set file_search_path = '{ROOT / 'dbt'}'")
    q = lambda s: con.sql(s).df()
    d = {
        "routes": q("""
            select r.*, coalesce(s.spirit_passengers, 0) > 0 as spirit_in_baseline
            from dim_routes r
            left join (
                select concat(cast(market_a as varchar), '-', cast(market_b as varchar)) as route_id,
                       sum(passengers) as spirit_passengers
                from int_route_brand_month
                where brand = 'NK' and month_start between '2024-06-01' and '2025-05-01'
                group by 1
            ) s using (route_id)"""),
        "route_month": q("""
            select f.*, r.route_name, r.is_leisure, coalesce(s.nk, 0) > 0 as spirit_in_baseline, r.has_ulcc_rival, r.main_rival, r.main_rival_type,
                   r.distance_miles, r.baseline_wn_share,
                   r.baseline_wn_passengers + r.baseline_rival_passengers as baseline_passengers
            from fct_route_month f join dim_routes r using (route_id)
            left join (
                select concat(cast(market_a as varchar), '-', cast(market_b as varchar)) as route_id,
                       sum(passengers) as nk
                from int_route_brand_month
                where brand = 'NK' and month_start between '2024-06-01' and '2025-05-01'
                group by 1
            ) s using (route_id)
            where r.route_type in ('Overlap', 'Southwest only')"""),
        "carrier_month": q("select * from fct_carrier_month"),
        "complaints": q("select * from fct_complaints_month"),
        "counts": q("""select sum(case when source_name = 'flights' then row_count end) as flight_records,
                              sum(case when source_name = 't100_segments' then row_count end) as t100_records
                       from meta_source_counts"""),
    }
    con.close()
    rm = d["route_month"]
    rm["month_start"] = pd.to_datetime(rm["month_start"])
    last_t100 = rm["month_start"].max()
    rm = rm[rm["month_start"] <= last_t100].copy()
    rm["demand_gap"] = rm["wn_passenger_share"] - rm["wn_seat_share"]
    rm["bag"] = ((rm.month_start >= BAG_START) & (rm.month_start < SEAT_START)).astype(float)
    rm["both"] = (rm.month_start >= SEAT_START).astype(float)
    rm["post"] = (rm.month_start >= BAG_START).astype(float)
    rm["fe"] = rm["route_id"] + "_" + rm["calendar_month"].astype(int).astype(str)
    d["route_month"] = rm
    d["carrier_month"]["month_start"] = pd.to_datetime(d["carrier_month"]["month_start"])
    return d


# ---------------------------------------------------------------------------------------------
# Estimation
# ---------------------------------------------------------------------------------------------
def fe_regression(df: pd.DataFrame, y: str, xs: list[str], weight: str = "baseline_passengers"):
    """Weighted OLS with route x calendar-month fixed effects (within transformation),
    standard errors clustered by route."""
    d = df.dropna(subset=[y]).copy()
    cols = [y, *xs]
    w = d[weight]
    # weighted group means, so the within transformation matches weighted least squares
    wm = (d[cols].mul(w, axis=0)).groupby(d["fe"]).transform("sum").div(
        w.groupby(d["fe"]).transform("sum"), axis=0)
    dm = d[cols] - wm
    keep = dm[xs].abs().sum(axis=1) > 0
    groups = pd.factorize(d["route_id"])[0]
    return sm.WLS(dm[y], dm[xs], weights=w).fit(cov_type="cluster", cov_kwds={"groups": groups}), d, keep


def effect_rows(model, label: str, outcome: str, terms: list[str], baseline: float, n_routes: int):
    rows = []
    for t in terms:
        b, se = model.params[t], model.bse[t]
        rows.append({
            "sample": label, "outcome": OUTCOMES.get(outcome, outcome), "period": PERIODS.get(t, t),
            "effect_pts": 100 * b, "ci_low_pts": 100 * (b - 1.96 * se), "ci_high_pts": 100 * (b + 1.96 * se),
            "p_value": model.pvalues[t], "baseline_share_pct": 100 * baseline,
            "relative_change_pct": 100 * b / baseline if outcome == "wn_passenger_share" else np.nan,
            "routes": n_routes,
        })
    return rows


def window(df, start, end=None):
    m = df.month_start >= start
    if end is not None:
        m &= df.month_start <= end
    return df[m]


def baseline_share(df) -> float:
    b = window(df, BASE_START, BASE_END)
    return b.wn_passengers.sum() / (b.wn_passengers + b.rival_passengers).sum()


def main_estimates(ov: pd.DataFrame) -> pd.DataFrame:
    sample = window(ov, BASE_START)
    base = baseline_share(ov)
    rows = []
    for y in OUTCOMES:
        for terms in (["bag", "both"], ["post"]):
            m, _, _ = fe_regression(sample, y, terms)
            rows += effect_rows(m, "Overlap routes", y, terms, base, sample.route_id.nunique())
    return pd.DataFrame(rows)


def event_study(ov: pd.DataFrame) -> pd.DataFrame:
    """Each month vs. the same calendar month in the baseline year, same route."""
    d = ov.copy()
    months = sorted(m for m in d.month_start.unique()
                    if not (BASE_START <= m <= BASE_END))
    names = []
    for m in months:
        c = f"m_{pd.Timestamp(m):%Y_%m}"
        d[c] = (d.month_start == m).astype(float)
        names.append(c)
    out = []
    for y in OUTCOMES:
        model, _, _ = fe_regression(d, y, names)
        for m, c in zip(months, names):
            b, se = model.params[c], model.bse[c]
            out.append({"month_start": pd.Timestamp(m), "outcome": OUTCOMES[y], "effect_pts": 100 * b,
                        "ci_low_pts": 100 * (b - 1.96 * se), "ci_high_pts": 100 * (b + 1.96 * se)})
        for m in pd.date_range(BASE_START, BASE_END, freq="MS"):
            out.append({"month_start": m, "outcome": OUTCOMES[y], "effect_pts": 0.0,
                        "ci_low_pts": 0.0, "ci_high_pts": 0.0})
    return pd.DataFrame(out).sort_values(["outcome", "month_start"])


def placebo(ov: pd.DataFrame) -> pd.DataFrame:
    """Same design one year earlier, before any fee change: Jun 2023 - May 2024 as the baseline,
    Jun 2024 - May 2025 as a fake 'after'."""
    d = window(ov, pd.Timestamp("2023-06-01"), BASE_END).copy()
    d["fake_post"] = (d.month_start >= BASE_START).astype(float)
    base_d = window(d, pd.Timestamp("2023-06-01"), pd.Timestamp("2024-05-01"))
    base = base_d.wn_passengers.sum() / (base_d.wn_passengers + base_d.rival_passengers).sum()
    rows = []
    for y in OUTCOMES:
        m, _, _ = fe_regression(d, y, ["fake_post"])
        rows += effect_rows(m, "Placebo: Jun 2024 – May 2025 vs. year before", y, ["fake_post"], base,
                            d.route_id.nunique())
    return pd.DataFrame(rows)


def robustness(ov: pd.DataFrame, wn_only: pd.DataFrame) -> pd.DataFrame:
    rows = []
    sample = window(ov, BASE_START)
    checks = {
        # Spirit shrank sharply from late 2025 (BTS T-100), freeing travelers on its routes
        "Excluding routes Spirit flew in the baseline year": sample[~sample.spirit_in_baseline],
        "Excluding July (2024 baseline hit by the CrowdStrike outage)": sample[sample.calendar_month != 7],
        "Unweighted (every route counts equally)": sample.assign(baseline_passengers=1.0),
    }
    for label, d in checks.items():
        base = baseline_share(d)
        for y in ["wn_passenger_share", "demand_gap"]:
            m, _, _ = fe_regression(d, y, ["post"])
            rows += effect_rows(m, label, y, ["post"], base, d.route_id.nunique())

    # Southwest's load factor on overlap routes vs. routes it flies alone. If travelers switched
    # to rivals, overlap-route load factors should fall relative to routes with no alternative.
    both = pd.concat([window(ov, BASE_START).assign(overlap=1.0), window(wn_only, BASE_START).assign(overlap=0.0)])
    both["post_x_overlap"] = both["post"] * both["overlap"]
    both["wn_weight"] = both.groupby("route_id")["wn_passengers"].transform("mean")
    # common month effects for post months (baseline months are the reference within each
    # route x calendar-month group, so they get no dummy)
    calmonth = pd.get_dummies(both.month_start.dt.strftime("%Y-%m").where(both.post == 1), prefix="t").astype(float)
    both = pd.concat([both, calmonth], axis=1)
    m, _, _ = fe_regression(both, "wn_load_factor", ["post_x_overlap", *calmonth.columns], weight="wn_weight")
    b, se = m.params["post_x_overlap"], m.bse["post_x_overlap"]
    rows.append({"sample": "Southwest load factor: overlap vs. Southwest-only routes",
                 "outcome": "Southwest load factor", "period": PERIODS["post"],
                 "effect_pts": 100 * b, "ci_low_pts": 100 * (b - 1.96 * se), "ci_high_pts": 100 * (b + 1.96 * se),
                 "p_value": m.pvalues["post_x_overlap"], "baseline_share_pct": np.nan,
                 "relative_change_pct": np.nan,
                 "routes": both.route_id.nunique()})
    return pd.DataFrame(rows)


def heterogeneity(ov: pd.DataFrame) -> pd.DataFrame:
    sample = window(ov, BASE_START).copy()
    sample["distance_band"] = pd.cut(sample.distance_miles, [0, 750, 1500, 10000],
                                     labels=["Under 750 mi", "750–1,500 mi", "Over 1,500 mi"])
    sample["rival_group"] = np.where(sample.main_rival_type == "Legacy", "Main rival: legacy airline",
                                     "Main rival: low-cost or ultra-low-cost")
    sample["leisure_group"] = np.where(sample.is_leisure, "Leisure route", "Other route")
    sample["share_group"] = np.where(sample.baseline_wn_share >= 0.5, "Southwest had 50%+ of travelers",
                                     "Southwest had under 50%")
    rows = []
    for col in ["rival_group", "leisure_group", "distance_band", "share_group"]:
        for g, d in sample.groupby(col, observed=True):
            base = baseline_share(d)
            for y in OUTCOMES:
                m, _, _ = fe_regression(d, y, ["post"])
                rows += [{**r, "group": str(g), "dimension": col}
                         for r in effect_rows(m, str(g), y, ["post"], base, d.route_id.nunique())]
    return pd.DataFrame(rows)


def route_impacts(ov: pd.DataFrame, routes: pd.DataFrame) -> pd.DataFrame:
    """Per route: average change since bag fees vs. the same calendar month in the baseline year."""
    base = window(ov, BASE_START, BASE_END)
    post = window(ov, BAG_START)
    cols = ["wn_passenger_share", "wn_seat_share", "demand_gap", "wn_load_factor", "rival_load_factor",
            "wn_passengers", "rival_passengers", "wn_departures"]
    m = post.merge(base[["route_id", "calendar_month", *cols]], on=["route_id", "calendar_month"],
                   suffixes=("", "_base"))
    agg = m.groupby("route_id").agg(
        months=("month_start", "nunique"),
        **{f"{c}_post": (c, "mean") for c in cols[:5]},
        **{f"{c}_base": (f"{c}_base", "mean") for c in cols[:5]},
        wn_passengers_post=("wn_passengers", "sum"), wn_passengers_base=("wn_passengers_base", "sum"),
        rival_passengers_post=("rival_passengers", "sum"), rival_passengers_base=("rival_passengers_base", "sum"),
        wn_departures_post=("wn_departures", "sum"), wn_departures_base=("wn_departures_base", "sum"),
    ).reset_index()
    agg["share_change_pts"] = 100 * (agg.wn_passenger_share_post - agg.wn_passenger_share_base)
    agg["capacity_part_pts"] = 100 * (agg.wn_seat_share_post - agg.wn_seat_share_base)
    agg["demand_part_pts"] = 100 * (agg.demand_gap_post - agg.demand_gap_base)
    agg["wn_passengers_change_pct"] = 100 * (agg.wn_passengers_post / agg.wn_passengers_base - 1)
    agg["wn_flights_change_pct"] = 100 * (agg.wn_departures_post / agg.wn_departures_base - 1)
    agg["route_passengers_change_pct"] = 100 * (
        (agg.wn_passengers_post + agg.rival_passengers_post) /
        (agg.wn_passengers_base + agg.rival_passengers_base) - 1)
    # travelers Southwest would have carried at its old share of today's market, minus what it carried
    market_post = agg.wn_passengers_post + agg.rival_passengers_post
    agg["passengers_vs_old_share"] = agg.wn_passengers_post - agg.wn_passenger_share_base * market_post
    agg["main_driver"] = np.where(
        agg.share_change_pts.abs() < 1, "Little change",
        np.where(agg.capacity_part_pts.abs() >= agg.demand_part_pts.abs(), "Flight cuts or additions",
                 "Fuller or emptier planes (demand)"))
    agg = agg.merge(routes[["route_id", "route_name", "airports_a", "airports_b", "distance_miles",
                            "is_leisure", "main_rival", "main_rival_type", "n_full_rivals",
                            "baseline_wn_passengers", "baseline_rival_passengers"]], on="route_id")
    return agg.sort_values("demand_part_pts")


def aggregate_series(ov: pd.DataFrame) -> pd.DataFrame:
    g = ov.groupby("month_start")[["wn_passengers", "rival_passengers", "wn_seats", "rival_seats"]].sum()
    g["wn_passenger_share"] = g.wn_passengers / (g.wn_passengers + g.rival_passengers)
    g["wn_seat_share"] = g.wn_seats / (g.wn_seats + g.rival_seats)
    g["wn_load_factor"] = g.wn_passengers / g.wn_seats
    g["rival_load_factor"] = g.rival_passengers / g.rival_seats
    return g.reset_index()


def national(cm: pd.DataFrame) -> pd.DataFrame:
    big = ["WN", "AA", "DL", "UA"]
    d = cm[cm.carrier_code.isin(big) & cm.passengers.notna()].copy()
    return d.pivot_table(index="month_start", columns="carrier_code",
                         values=["domestic_passenger_share", "load_factor", "cancellation_rate"]).reset_index()


# ---------------------------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------------------------
def policy_lines(ax, ymax_frac=0.98):
    for x, label in [(BAG_START, "Bag fees"), (SEAT_START, "Assigned seats")]:
        ax.axvline(x, color=MUTED, lw=1, ls=(0, (3, 3)), zorder=1)
        ax.text(x, ax.get_ylim()[1], f" {label}", color=INK2, fontsize=9, va="top", ha="left")


def fmt_months(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))


def fig_shares(series: pd.DataFrame, path: Path):
    fig, ax = plt.subplots(figsize=(9, 4.6))
    s = series
    ax.plot(s.month_start, 100 * s.wn_seat_share, color=ORANGE, label="Seat share")
    ax.plot(s.month_start, 100 * s.wn_passenger_share, color=BLUE, label="Passenger share")
    ax.set_ylim(28, 40)
    policy_lines(ax)
    last = s.iloc[-1]
    ax.text(last.month_start + pd.Timedelta(days=12), 100 * last.wn_seat_share, "Seats", color=INK2, va="center")
    ax.text(last.month_start + pd.Timedelta(days=12), 100 * last.wn_passenger_share, "Passengers", color=INK2,
            va="center")
    ax.set_ylabel("Southwest share on shared routes (%)")
    ax.set_title("Southwest's share fell in 2024 with its seat cuts, then held steady after the fee changes")
    ax.legend(loc="lower left", ncols=2)
    fmt_months(ax)
    ax.set_xlim(s.month_start.min(), s.month_start.max() + pd.Timedelta(days=75))
    fig.text(0.01, 0.01, f"{s.route_count.iloc[0]:,} city-pair routes flown by Southwest and at least one rival "
             "every month from Jun 2024 to May 2025. Source: BTS T-100.", color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def fig_event(ev: pd.DataFrame, path: Path):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, outcome, color, title in [
        (axes[0], OUTCOMES["wn_seat_share"], ORANGE, "Capacity: Southwest's seat share"),
        (axes[1], OUTCOMES["demand_gap"], BLUE, "Demand: passenger share minus seat share"),
    ]:
        d = ev[ev.outcome == outcome]
        ax.fill_between(d.month_start, d.ci_low_pts, d.ci_high_pts, color=color, alpha=0.18, lw=0)
        ax.plot(d.month_start, d.effect_pts, color=color, marker="o", ms=3.5)
        ax.axhline(0, color=INK2, lw=1)
        ax.axvspan(BASE_START, BASE_END + pd.Timedelta(days=30), color=GRID, alpha=0.5, lw=0, zorder=0)
        ax.set_ylim(-4, 3)
        policy_lines(ax)
        ax.set_title(title, fontsize=11)
        fmt_months(ax)
        ax.tick_params(axis="x", labelrotation=0, labelsize=8)
    axes[0].set_ylabel("Change vs. same month in baseline year (pts)")
    axes[0].text(BASE_START + pd.Timedelta(days=20), -3.7, "Baseline year", color=INK2, fontsize=8)
    fig.suptitle("Seat cuts moved Southwest's share; how full its planes were barely changed",
                 x=0.01, ha="left", fontweight="bold", color=INK)
    fig.text(0.01, 0.01, "Same route, same calendar month; shaded band = 95% confidence interval "
             "(clustered by route).", color=MUTED, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def fig_load_factors(series: pd.DataFrame, path: Path):
    fig, ax = plt.subplots(figsize=(9, 4.4))
    s = series
    ax.plot(s.month_start, 100 * s.rival_load_factor, color=ORANGE, label="Rivals on the same routes")
    ax.plot(s.month_start, 100 * s.wn_load_factor, color=BLUE, label="Southwest")
    ax.set_ylim(60, 92)
    policy_lines(ax)
    ax.set_ylabel("Load factor: share of seats filled (%)")
    ax.set_title("Southwest's planes stayed about as full relative to rivals' after the changes")
    ax.legend(loc="lower left", ncols=2)
    fmt_months(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def fig_routes(ri: pd.DataFrame, path: Path, n: int = 12):
    big = ri[ri.baseline_wn_passengers >= 100_000]
    top = big.nsmallest(n, "share_change_pts").iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5.4))
    y = np.arange(len(top))
    h = 0.36
    ax.barh(y + h / 2, top.capacity_part_pts, height=h, color=ORANGE, label="Capacity (seat share)")
    ax.barh(y - h / 2, top.demand_part_pts, height=h, color=BLUE, label="Demand (fuller / emptier planes)")
    ax.set_yticks(y, [f"{r}  ({c:+.1f})" for r, c in zip(top.route_name, top.share_change_pts)], fontsize=8)
    ax.axvline(0, color=INK2, lw=1)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Change in Southwest passenger share since bag fees (pts); total in brackets")
    ax.set_title("Biggest share losses were mostly flight cuts, not emptier planes")
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def fig_complaints(cp: pd.DataFrame, path: Path) -> bool:
    d = cp[cp.carrier_code.isin(["WN", "AA", "DL", "UA"])].copy()
    if d.empty:
        return False
    d["month_start"] = pd.to_datetime(d["month_start"])
    wn = d[d.carrier_code == "WN"].sort_values("month_start")
    others = d[d.carrier_code != "WN"].groupby("month_start").apply(
        lambda g: g.complaints.sum() / g.enplanements.sum() * 1e5 if g.enplanements.notna().all()
        else g.complaints_per_100k.mean(), include_groups=False).rename("rate").reset_index()
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.plot(others.month_start, others.rate, color=ORANGE, label="American, Delta, United")
    ax.plot(wn.month_start, wn.complaints_per_100k, color=BLUE, label="Southwest")
    policy_lines(ax)
    ax.set_ylabel("Complaints to DOT per 100,000 passengers")
    ax.set_title("Complaints about Southwest compared with the three largest rivals")
    ax.legend(loc="upper left", ncols=2)
    fmt_months(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return True


# ---------------------------------------------------------------------------------------------
def main():
    for p in (TAB, FIG):
        p.mkdir(parents=True, exist_ok=True)
    d = load()
    rm = d["route_month"]
    ov = rm[rm.route_type == "Overlap"].copy()
    wn_only = rm[rm.route_type == "Southwest only"].copy()

    est = main_estimates(ov)
    ev = event_study(ov)
    plc = placebo(ov)
    rob = robustness(ov, wn_only)
    het = heterogeneity(ov)
    ri = route_impacts(ov, d["routes"])
    series = aggregate_series(ov)
    series["route_count"] = ov.route_id.nunique()
    nat = national(d["carrier_month"])

    est.to_csv(TAB / "main_estimates.csv", index=False)
    ev.to_csv(TAB / "event_study.csv", index=False)
    plc.to_csv(TAB / "placebo.csv", index=False)
    rob.to_csv(TAB / "robustness.csv", index=False)
    het.to_csv(TAB / "heterogeneity.csv", index=False)
    ri.to_csv(TAB / "route_impacts.csv", index=False)
    series.to_csv(TAB / "overlap_routes_monthly.csv", index=False)
    nat.to_csv(TAB / "national_big_four.csv", index=False)

    fig_shares(series, FIG / "01_share_on_shared_routes.png")
    fig_event(ev, FIG / "02_capacity_vs_demand.png")
    fig_load_factors(series, FIG / "03_load_factors.png")
    fig_routes(ri, FIG / "04_most_affected_routes.png")
    has_complaints = fig_complaints(d["complaints"], FIG / "05_complaints.png")

    # ---- headline numbers ----
    post = est[(est.period == PERIODS["post"])].set_index("outcome")
    base = window(ov, BASE_START, BASE_END)
    post_months = window(ov, BAG_START)
    market_post = (post_months.wn_passengers + post_months.rival_passengers).sum()
    share_eff = post.loc[OUTCOMES["wn_passenger_share"], "effect_pts"] / 100
    demand_eff = post.loc[OUTCOMES["demand_gap"], "effect_pts"] / 100
    matched = ri.wn_passengers_post.sum() / ri.wn_passengers_base.sum() - 1
    cm = d["carrier_month"]
    wn_nat = cm[cm.carrier_code == "WN"].set_index("month_start")["domestic_passenger_share"].sort_index()

    results = {
        "flight_records": int(d["counts"].flight_records[0]),
        "t100_records": int(d["counts"].t100_records[0]),
        "months": [str(rm.month_start.min().date()), str(rm.month_start.max().date())],
        "overlap_routes": int(ov.route_id.nunique()),
        "southwest_only_routes": int(wn_only.route_id.nunique()),
        "overlap_share_of_wn_baseline_passengers": float(
            base.wn_passengers.sum() / d["routes"].baseline_wn_passengers.sum()),
        "baseline_wn_passenger_share_pct": 100 * baseline_share(ov),
        "baseline_wn_load_factor_pct": 100 * base.wn_passengers.sum() / base.wn_seats.sum(),
        "baseline_rival_load_factor_pct": 100 * base.rival_passengers.sum() / base.rival_seats.sum(),
        "estimates": est.to_dict(orient="records"),
        "placebo": plc.to_dict(orient="records"),
        "robustness": rob.to_dict(orient="records"),
        "implied_passengers_from_share_change_m": share_eff * market_post / 1e6,
        "implied_passengers_from_demand_part_m": demand_eff * market_post / 1e6,
        "market_passengers_post_m": market_post / 1e6,
        "wn_passengers_change_matched_months_pct": 100 * matched,
        "wn_national_share_baseline_pct": 100 * wn_nat[BASE_START:BASE_END].mean(),
        "wn_national_share_post_pct": 100 * wn_nat[BAG_START:].mean(),
        "routes_share_down_1pt_plus": int((ri.share_change_pts <= -1).sum()),
        "routes_share_down_1pt_plus_mostly_capacity": int(
            ((ri.share_change_pts <= -1) & (ri.main_driver == "Flight cuts or additions")).sum()),
        "routes_share_down_1pt_plus_mostly_demand": int(
            ((ri.share_change_pts <= -1) & (ri.main_driver == "Fuller or emptier planes (demand)")).sum()),
        "complaints_available": bool(has_complaints),
    }
    (ROOT / "outputs" / "results.json").write_text(json.dumps(results, indent=2, default=float))

    # ---- console summary ----
    pd.set_option("display.width", 200)
    show = ["sample", "outcome", "period", "effect_pts", "ci_low_pts", "ci_high_pts", "p_value"]
    print(est[show].round(3).to_string(index=False))
    print(plc[show].round(3).to_string(index=False))
    print(rob[show].round(3).to_string(index=False))
    print(het[het.outcome != OUTCOMES["wn_seat_share"]][["group", "outcome", "effect_pts", "ci_low_pts",
                                                         "ci_high_pts", "routes"]].round(2).to_string(index=False))
    print(json.dumps({k: v for k, v in results.items() if k not in ("estimates", "placebo", "robustness")},
                     indent=1, default=float))


if __name__ == "__main__":
    main()
