"""Render the one-page dashboard image: outputs/dashboard.png

Usage: python src/06_dashboard.py   (after src/05_analysis.py)

Panels: headline numbers; Southwest's passenger and seat share; load factors vs. rivals;
month-by-month capacity vs. demand estimates; the routes with the largest share losses;
results by route group; and airline-wide cancellations and complaints.
"""
import importlib.util
import json
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "dashboard.png"

spec = importlib.util.spec_from_file_location("analysis", ROOT / "src" / "05_analysis.py")
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

INK, INK2, MUTED, GRID, SURFACE, PAGE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#fcfcfb", "#f3f2ee"
BLUE, ORANGE, AQUA, YELLOW, RED = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e34948"
CARRIER_COLORS = {"WN": BLUE, "AA": ORANGE, "DL": AQUA, "UA": YELLOW}

GROUPS = {
    "All shared routes": lambda d: d.route_id.notna(),
    "Routes without Spirit": lambda d: ~d.spirit_in_baseline,
    "Main rival: legacy airline": lambda d: d.main_rival_type == "Legacy",
    "Main rival: low-cost airline": lambda d: d.main_rival_type != "Legacy",
    "Leisure routes": lambda d: d.is_leisure,
    "Non-leisure routes": lambda d: ~d.is_leisure,
}


H = 24.0  # figure height in inches; layout below is given in inches from the top


def fy(inches_from_top):
    return 1 - inches_from_top / H


def box(x, top_in, w, bottom_in):
    """Axes rect from a left edge, width (figure fractions) and top/bottom in inches from the top."""
    return (x, fy(bottom_in), w, (bottom_in - top_in) / H)


def wrap(text, width):
    import textwrap
    return "\n".join(textwrap.wrap(text, width))


def style(ax, title=None, sub=None):
    ax.set_facecolor(SURFACE)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    if title:
        ax.set_title(title, loc="left", fontsize=12.5, fontweight="bold", color=INK, pad=24 if sub else 8)
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=9.2, color=INK2, va="bottom")


def policy(ax, labels=True):
    for x, label in [(A.BAG_START - pd.Timedelta(days=4), "Bag fees"),
                     (A.SEAT_START - pd.Timedelta(days=5), "Assigned seats")]:
        ax.axvline(x, color=MUTED, lw=1, zorder=1)
        if labels:
            ax.text(x, 0.99, f" {label}", transform=ax.get_xaxis_transform(), fontsize=8.5,
                    color=INK2, va="top", ha="left")


def months_axis(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))


def end_label(ax, x, y, text):
    ax.annotate(text, (x, y), xytext=(6, 0), textcoords="offset points", va="center",
                fontsize=9, color=INK2)


def tile(fig, rect, label, value, detail, accent):
    ax = fig.add_axes(rect)
    ax.set_axis_off()
    ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.06",
                                transform=ax.transAxes, facecolor=SURFACE, edgecolor="#dcdbd5", lw=1))
    ax.add_patch(FancyBboxPatch((0, 0.0), 0.012, 1, boxstyle="square,pad=0", transform=ax.transAxes,
                                facecolor=accent, edgecolor="none"))
    ax.text(0.06, 0.80, label, fontsize=10, color=INK2, transform=ax.transAxes, va="center")
    ax.text(0.06, 0.50, value, fontsize=25, fontweight="bold", color=INK, transform=ax.transAxes, va="center")
    ax.text(0.06, 0.18, detail, fontsize=8.6, color=MUTED, transform=ax.transAxes, va="center", wrap=True)


def main():
    d = A.load()
    rm = d["route_month"]
    ov = rm[rm.route_type == "Overlap"].copy()
    results = json.loads((ROOT / "outputs" / "results.json").read_text())
    est = pd.read_csv(ROOT / "outputs" / "tables" / "main_estimates.csv")
    ev = pd.read_csv(ROOT / "outputs" / "tables" / "event_study.csv", parse_dates=["month_start"])
    series = A.aggregate_series(ov)
    ri = A.route_impacts(ov, d["routes"])

    def e(outcome, period="post"):
        row = est[(est.outcome == A.OUTCOMES[outcome]) & (est.period == A.PERIODS[period])].iloc[0]
        return row

    groups = []
    for label, mask in GROUPS.items():
        sub = ov[mask(ov)]
        g = A.main_estimates(sub)
        post = g[g.period == A.PERIODS["post"]].set_index("outcome")
        groups.append({"label": f"{label} ({sub.route_id.nunique()})",
                       **{k: post.loc[A.OUTCOMES[k]] for k in A.OUTCOMES}})

    # ------------------------------------------------------------------ canvas
    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(16, H), facecolor=PAGE)
    L, R = 0.045, 0.955

    fig.text(L, fy(0.45), "Did Southwest lose travelers when it ended free bags and open seating?",
             fontsize=22, fontweight="bold", color=INK, va="top")
    fig.text(L, fy(0.95), wrap(
             "Checked-bag fees for tickets bought from 28 May 2025; assigned seats on flights from 27 Jan 2026. "
             f"Southwest vs. every rival on the {results['overlap_routes']} city-pair routes they shared "
             "every month from Jun 2024 to May 2025.", 150),
             fontsize=11, color=INK2, va="top", linespacing=1.4)
    fig.text(L, fy(1.55),
             f"{results['flight_records'] / 1e6:.1f}M flight records (BTS On-Time) and "
             f"{results['t100_records'] / 1e6:.1f}M route-level traffic records (BTS T-100), "
             "Jan 2023 – Aug 2026.  Built with dbt (DuckDB / BigQuery) and Python (statsmodels).",
             fontsize=9.5, color=MUTED, va="top")

    # ------------------------------------------------------------------ tiles
    share, seats, demand = e("wn_passenger_share"), e("wn_seat_share"), e("demand_gap")
    rob = pd.read_csv(ROOT / "outputs" / "tables" / "robustness.csv")
    nospirit = rob[(rob["sample"].str.startswith("Excluding routes Spirit")) &
                   (rob.outcome == A.OUTCOMES["wn_passenger_share"])].iloc[0]
    tw, gap, top, th = 0.2125, 0.0125, fy(3.75), 1.75 / H
    ci = lambda r: f"95% CI {r.ci_low_pts:+.2f} to {r.ci_high_pts:+.2f}"
    tile(fig, (L, top, tw, th), "Passenger share change since bag fees", f"{share.effect_pts:+.2f} pts",
         f"{share.relative_change_pct:+.1f}% vs. {share.baseline_share_pct:.1f}% before · {ci(share)}", BLUE)
    tile(fig, (L + (tw + gap), top, tw, th), "…of which flight cuts (seat share)", f"{seats.effect_pts:+.2f} pts",
         f"{ci(seats)} · after assigned seats {e('wn_seat_share', 'both').effect_pts:+.2f}", ORANGE)
    tile(fig, (L + 2 * (tw + gap), top, tw, th), "…of which emptier / fuller planes (demand)",
         f"{demand.effect_pts:+.2f} pts",
         f"{ci(demand)} · after assigned seats {e('demand_gap', 'both').effect_pts:+.2f}", BLUE)
    tile(fig, (L + 3 * (tw + gap), top, tw, th), "Routes without Spirit", f"{nospirit.effect_pts:+.2f} pts",
         f"{nospirit.relative_change_pct:+.1f}% · {ci(nospirit)} · {int(nospirit.routes)} routes", MUTED)
    fig.text(L, fy(4.0), wrap(
             "Reading it: passenger share = seat share + demand part. The demand part falls only if travelers "
             "leave Southwest faster than it removes seats. Spirit's collapse from late 2025 handed Southwest "
             "travelers on Spirit routes, so results are also shown without them.", 175),
             fontsize=9.6, color=INK2, va="top", linespacing=1.4)

    # ------------------------------------------------------------------ row 1: shares + load factor
    x = series.month_start
    ax1 = fig.add_axes(box(L, 5.5, 0.43, 8.9))
    style(ax1, "Southwest's share on shared routes", "Share of passengers and of seats, all airlines on the same city pairs")
    ax1.plot(x, 100 * series.wn_seat_share, color=ORANGE, lw=2)
    ax1.plot(x, 100 * series.wn_passenger_share, color=BLUE, lw=2)
    ax1.set_ylim(29, 39)
    ax1.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    policy(ax1)
    months_axis(ax1)
    end_label(ax1, x.iloc[-1], 100 * series.wn_seat_share.iloc[-1], "Seats")
    end_label(ax1, x.iloc[-1], 100 * series.wn_passenger_share.iloc[-1], "Passengers")
    ax1.set_xlim(x.min(), x.max() + pd.Timedelta(days=95))

    ax2 = fig.add_axes(box(R - 0.43, 5.5, 0.43, 8.9))
    style(ax2, "How full the planes were", "Load factor (passengers ÷ seats) on the same routes")
    ax2.plot(x, 100 * series.rival_load_factor, color=ORANGE, lw=2)
    ax2.plot(x, 100 * series.wn_load_factor, color=BLUE, lw=2)
    ax2.set_ylim(62, 92)
    ax2.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    policy(ax2)
    months_axis(ax2)
    end_label(ax2, x.iloc[-1], 100 * series.rival_load_factor.iloc[-1], "Rivals")
    end_label(ax2, x.iloc[-1], 100 * series.wn_load_factor.iloc[-1], "Southwest")
    ax2.set_xlim(x.min(), x.max() + pd.Timedelta(days=95))

    # ------------------------------------------------------------------ row 2: event study
    for i, (outcome, color, title) in enumerate([
        ("wn_seat_share", ORANGE, "Capacity: change in seat share (pts)"),
        ("demand_gap", BLUE, "Demand: change in passenger share − seat share (pts)"),
    ]):
        ax = fig.add_axes(box(L if i == 0 else R - 0.43, 10.4, 0.43, 13.8))
        sub = ("Vs. the same calendar month in the year before bag fees (shaded), same routes; band = 95% CI"
               ) if i == 0 else "Below zero = Southwest's planes emptied relative to rivals'"
        style(ax, title, sub)
        g = ev[ev.outcome == A.OUTCOMES[outcome]].sort_values("month_start")
        ax.axvspan(A.BASE_START, A.BASE_END + pd.Timedelta(days=30), color="#eeede8", lw=0, zorder=0)
        ax.fill_between(g.month_start, g.ci_low_pts, g.ci_high_pts, color=color, alpha=0.18, lw=0)
        ax.plot(g.month_start, g.effect_pts, color=color, lw=2, marker="o", ms=3)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_ylim(-4, 4)
        policy(ax)
        months_axis(ax)

    # ------------------------------------------------------------------ row 3: routes
    big = ri[ri.baseline_wn_passengers >= 100_000]
    worst = big.nsmallest(14, "share_change_pts").iloc[::-1]
    ax3 = fig.add_axes(box(0.265, 15.6, 0.235, 19.9))
    style(ax3, None)
    ax3.grid(axis="y", visible=False)
    ax3.grid(axis="x", color=GRID, lw=0.8)
    yy = np.arange(len(worst))
    h = 0.38
    ax3.barh(yy + h / 2, worst.capacity_part_pts, height=h, color=ORANGE, label="From seats")
    ax3.barh(yy - h / 2, worst.demand_part_pts, height=h, color=BLUE, label="From demand")
    ax3.axvline(0, color=INK2, lw=1)
    ax3.set_yticks(yy, [f"{n}" for n in worst.route_name], fontsize=8.6, color=INK2)
    for yi, (tot, fl) in enumerate(zip(worst.share_change_pts, worst.wn_flights_change_pct)):
        ax3.text(1.02, yi, f"{tot:+.1f}   {fl:+.0f}%", transform=ax3.get_yaxis_transform(), fontsize=8.6,
                 color=INK, va="center")
    ax3.text(1.02, len(worst) - 0.2, "Share  Flights", transform=ax3.get_yaxis_transform(), fontsize=8.2,
             color=MUTED, va="bottom")
    ax3.set_xlabel("Change in Southwest passenger share (pts)", fontsize=9, color=INK2)
    ax3.legend(loc="lower left", frameon=False, fontsize=8.6)
    fig.text(L, fy(14.55), "Routes with the largest share losses", fontsize=12.5, fontweight="bold", color=INK)
    fig.text(L, fy(14.75), wrap("Routes with 100K+ Southwest passengers in the baseline year; Jun 2025 – Aug 2026 "
             "vs. the same months a year earlier. Almost all of the loss is fewer seats.", 95),
             fontsize=9.2, color=INK2, va="top", linespacing=1.4)

    ax4 = fig.add_axes(box(R - 0.36, 15.6, 0.36, 19.9))
    style(ax4, None)
    ax4.grid(axis="x", color=GRID, lw=0.8)
    size = 10 + 220 * ri.baseline_wn_passengers / ri.baseline_wn_passengers.max()
    ax4.scatter(ri.capacity_part_pts, ri.demand_part_pts, s=size, color=BLUE, alpha=0.45,
                edgecolor=SURFACE, lw=1)
    ax4.axhline(0, color="#c3c2b7", lw=1)
    ax4.axvline(0, color="#c3c2b7", lw=1)
    ax4.set_xlabel("From seats (pts)", fontsize=9, color=INK2)
    ax4.set_ylabel("From demand (pts)", fontsize=9, color=INK2)
    lo = ri.capacity_part_pts.quantile(0.005)
    ax4.set_xlim(max(lo, -32), ri.capacity_part_pts.quantile(0.998) + 2)
    n_down = int((ri.share_change_pts <= -1).sum())
    n_cap = int(((ri.share_change_pts <= -1) & (ri.main_driver == "Flight cuts or additions")).sum())
    fig.text(R - 0.36, fy(14.55), "Where each route's change came from", fontsize=12.5, fontweight="bold", color=INK)
    fig.text(R - 0.36, fy(14.75), wrap(f"Dot = route, sized by Southwest passengers. Of {n_down} routes that lost "
             f"1+ pt, {n_cap} lost it mainly through seats.", 80), fontsize=9.2, color=INK2, va="top",
             linespacing=1.4)
    ax4.text(0.02, 0.03, "spread is wide left–right\n(seats), narrow up–down (demand)", transform=ax4.transAxes,
             fontsize=8.4, color=MUTED, va="bottom")

    # ------------------------------------------------------------------ row 4: groups + reliability
    ax5 = fig.add_axes(box(0.215, 21.2, 0.235, 23.0))
    style(ax5, None)
    ax5.grid(axis="y", visible=False)
    ax5.grid(axis="x", color=GRID, lw=0.8)
    for i, g in enumerate(groups[::-1]):
        for off, key, color in [(0.17, "wn_seat_share", ORANGE), (-0.17, "demand_gap", BLUE)]:
            r = g[key]
            ax5.plot([r.ci_low_pts, r.ci_high_pts], [i + off] * 2, color=color, lw=2, solid_capstyle="round")
            ax5.plot(r.effect_pts, i + off, "o", color=color, ms=5.5, mec=SURFACE, mew=1.5)
        ax5.text(1.03, i, f"{g['wn_passenger_share'].effect_pts:+.2f}", transform=ax5.get_yaxis_transform(),
                 fontsize=8.8, color=INK, va="center")
    ax5.text(1.03, len(groups) - 0.35, "Share", transform=ax5.get_yaxis_transform(), fontsize=8.2,
             color=MUTED, va="bottom")
    ax5.axvline(0, color=INK2, lw=1)
    ax5.set_yticks(range(len(groups)), [g["label"] for g in groups[::-1]], fontsize=8.6, color=INK2)
    ax5.set_xlabel("Change since bag fees (pts), 95% CI", fontsize=9, color=INK2)
    ax5.plot([], [], color=ORANGE, lw=2, marker="o", label="From seats")
    ax5.plot([], [], color=BLUE, lw=2, marker="o", label="From demand")
    ax5.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncols=2, frameon=False, fontsize=8.6)
    fig.text(L, fy(20.55), "By route group", fontsize=12.5, fontweight="bold", color=INK)
    fig.text(L, fy(20.75), "The demand part stays near zero in every group", fontsize=9.2, color=INK2, va="top")

    cm = d["carrier_month"]
    cp = d["complaints"]
    has_complaints = not cp.empty
    w = 0.21 if has_complaints else 0.43
    ax6 = fig.add_axes(box(R - (0.43 if has_complaints else w), 21.2, w, 23.0))
    style(ax6, None)
    for code in ["WN", "AA", "DL", "UA"]:
        s = cm[(cm.carrier_code == code) & cm.cancellation_rate.notna()].sort_values("month_start")
        ax6.plot(s.month_start, 100 * s.cancellation_rate, color=CARRIER_COLORS[code], lw=1.6,
                 label=s.carrier_name.iloc[0])
    ax6.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    policy(ax6, labels=False)
    months_axis(ax6)
    ax6.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncols=4, frameon=False, fontsize=8.6)
    fig.text(R - (0.43 if has_complaints else w), fy(20.55), "Cancellations, all domestic flights",
             fontsize=12.5, fontweight="bold", color=INK)
    fig.text(R - (0.43 if has_complaints else w), fy(20.75),
             "Share of scheduled flights canceled (not limited to shared routes)", fontsize=9.2, color=INK2, va="top")

    if has_complaints:
        ax7 = fig.add_axes(box(R - w, 21.2, w, 23.0))
        style(ax7, None)
        cp = cp.copy()
        cp["month_start"] = pd.to_datetime(cp.month_start)
        for code in ["WN", "AA", "DL", "UA"]:
            s = cp[cp.carrier_code == code].sort_values("month_start")
            if not s.empty:
                ax7.plot(s.month_start, s.complaints_per_100k, color=CARRIER_COLORS[code], lw=1.6)
        policy(ax7, labels=False)
        months_axis(ax7)
        fig.text(R - w, fy(20.55), "Complaints per 100K passengers", fontsize=12.5, fontweight="bold", color=INK)
        fig.text(R - w, fy(20.75), "DOT Air Travel Consumer Reports", fontsize=9.2, color=INK2, va="top")

    fig.text(L, fy(23.85), wrap(
             "Sources: BTS T-100 Domestic Segment; BTS Marketing Carrier On-Time Performance; "
             "BTS T-100 carrier totals (data.bts.gov). Regional flights count for the brand they're sold under. "
             "Model: route × calendar-month fixed effects, weighted by route traffic, SEs clustered by route.", 190),
             fontsize=8.4, color=MUTED, va="bottom", linespacing=1.4)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=130, facecolor=PAGE)
    print(f"{OUT.relative_to(ROOT)}  complaints panel: {'yes' if has_complaints else 'not yet'}")


if __name__ == "__main__":
    main()
