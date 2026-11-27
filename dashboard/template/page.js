/* Page logic for the airline fee change dashboard. All numbers come from DATA (built by src/07_build_dashboard.py). */
(() => {
  const { h, fmt } = K;
  const $ = (id) => document.getElementById(id);
  const R = DATA.results;
  const pts = (x, d = 2) => fmt.spts(x, d) + " pts";
  const sig = (e) => e.lo > 0 || e.hi < 0;
  const T = (m) => Date.parse(m + "T00:00:00Z");
  const markers = [{ x: T("2025-06-01"), label: "Bag fees", anchor: "end" }, { x: T("2026-02-01"), label: "Assigned seats", anchor: "end" }];
  const shade = [{ x0: T("2024-06-01"), x1: T("2025-05-01") + 15 * 864e5, label: "Year before fees" }];
  const yearTicks = () => ["2023-01-01", "2024-01-01", "2025-01-01", "2026-01-01"].map(T);
  K.initTheme($("theme"));

  const find = (list, outcome, start) => list.find((e) => e.outcome === outcome && (!start || (e.period || e.sample).startsWith(start)));
  const main = (outcome, start) => find(DATA.main, outcome, start);
  const placebo = (outcome) => find(DATA.placebo, outcome);
  const spirit = (outcome) => DATA.robustness.find((e) => e.outcome === outcome && e.sample.startsWith("Excluding routes Spirit"));
  const allShare = main("share", "All months");

  // Average of a monthly field over a range of months, or a ratio of two summed fields.
  const M = DATA.monthly, mx = M.map((m) => T(m.month));
  const within = (a, b) => M.filter((m) => m.month >= a && m.month <= b);
  const mean = (a, b, k) => { const r = within(a, b); return r.reduce((x, m) => x + m[k], 0) / r.length; };
  const ratio = (a, b, num, den) => { const r = within(a, b); return (r.reduce((x, m) => x + m[num], 0) / r.reduce((x, m) => x + m[den], 0)) * 100; };
  const Y0 = ["2023-06-01", "2024-05-01"], Y1 = ["2024-06-01", "2025-05-01"], Y2 = ["2025-06-01", "2026-05-01"];

  /* ---------- Findings ---------- */
  const finding = (value, title, text) => h("li", { class: "finding" }, h("p", { class: "value", text: value }), h("h2", { text: title }), h("p", { text: text }));
  $("findings").append(
    finding(fmt.pct(allShare.baseline, 1), "Travelers stayed with Southwest",
      `Southwest's passenger share on shared routes held steady through the 15 months after bag fees. The change, ${pts(allShare.est)}, is too small to tell apart from zero.`),
    finding(`${R.routes_share_down_1pt_plus_mostly_capacity} of ${R.routes_share_down_1pt_plus}`, "Where share dipped, it wasn't travelers leaving",
      `Of the routes where Southwest lost 1 point or more of share, most were routes where it chose to fly fewer seats, not routes where its planes emptied out.`),
    finding("2024", "The fees weren't the cause",
      `Southwest's ${fmt.num(Math.abs(placebo("share").est), 1)}-point dip in share happened in 2024, a full year before any fee, as it trimmed seats.`),
  );
  $("bottom-line").append(h("strong", { text: "Bottom line: " }),
    "Southwest added bag and seat fees and kept its travelers. Its share tracks the seats it chooses to fly, so it stays in control of its own share.");

  /* ---------- Share vs seat share ---------- */
  $("share-legend").append(K.legend([{ name: "Seat share", color: "var(--c2)" }, { name: "Passenger share", color: "var(--c1)" }]));
  K.lineChart($("share-chart"), {
    ariaLabel: "Southwest's monthly passenger share and seat share on 439 shared routes, January 2023 to August 2026. Both fell during 2024 and were flat after the fees.",
    height: 300, series: [
      { name: "Seat share", color: "var(--c2)", pts: M.map((m, i) => [mx[i], m.seat_share]) },
      { name: "Passenger share", color: "var(--c1)", pts: M.map((m, i) => [mx[i], m.share]) },
    ],
    markers, shade, xFmt: fmt.month, xTickFmt: fmt.monthShort, xTicks: yearTicks, yFmt: (y) => fmt.pct(y, 1), yTickFmt: (y) => y + "%",
  });
  const sh = [Y0, Y1, Y2].map(([a, b]) => mean(a, b, "share"));
  $("share-takeaway").append(h("strong", { text: "Steady through both fee changes. " }),
    `Average passenger share: ${fmt.pct(sh[0], 1)} from mid-2023 to mid-2024, ${fmt.pct(sh[1], 1)} in the year before bag fees, and ${fmt.pct(sh[2], 1)} in the year after. The 2024 dip came before any fee, and share has held level since.`);

  /* ---------- Load factors ---------- */
  $("lf-legend").append(K.legend([{ name: "Rivals", color: "var(--ref)", kind: "dash" }, { name: "Southwest", color: "var(--c1)" }]));
  K.lineChart($("lf-chart"), {
    ariaLabel: "Monthly load factor on the 439 shared routes, Southwest vs rivals. The gap stayed about the same after the fees.",
    height: 280, series: [
      { name: "Rivals", color: "var(--ref)", dash: true, pts: M.map((m, i) => [mx[i], m.rival_lf]) },
      { name: "Southwest", color: "var(--c1)", pts: M.map((m, i) => [mx[i], m.lf]) },
    ],
    markers, shade, xFmt: fmt.month, xTickFmt: fmt.monthShort, xTicks: yearTicks, yFmt: (y) => fmt.pct(y, 1), yTickFmt: (y) => y + "%",
    tipNote: (x) => { const m = M[mx.indexOf(x)]; return `Gap: ${fmt.num(m.rival_lf - m.lf, 1)} points`; },
  });
  const pre = [ratio(...Y1, "pax", "seats"), ratio(...Y1, "rival_pax", "rival_seats")];
  const post = [ratio(...Y2, "pax", "seats"), ratio(...Y2, "rival_pax", "rival_seats")];
  $("lf-takeaway").append(h("strong", { text: "Planes stayed full. " }),
    `Southwest filled ${fmt.pct(pre[0], 1)} of seats vs. rivals' ${fmt.pct(pre[1], 1)} in the year before bag fees, and ${fmt.pct(post[0], 1)} vs. ${fmt.pct(post[1], 1)} in the year after.`);

  /* ---------- Key numbers ---------- */
  const cell = (e, label, strong) => {
    if (!e) return h("td", { class: "num", "data-label": label, text: "–" });
    const v = strong ? h("b", { text: fmt.spts(e.est, 2) }) : fmt.spts(e.est, 2);
    return h("td", { class: "num" + (label === "Travelers" && sig(e) && e.est > 0 ? " pos" : ""), "data-label": label }, v, h("span", { class: "ns", text: sig(e) ? "significant" : "not significant" }));
  };
  const lines = [
    ["All 15 months after bag fees", main("share", "All months"), main("capacity", "All months"), main("demand", "All months")],
    ["Bag fees only (Jun 2025 – Jan 2026)", main("share", "Bag fees ("), main("capacity", "Bag fees ("), main("demand", "Bag fees (")],
    ["Bag fees + assigned seats (Feb – Aug 2026)", main("share", "Bag fees + assigned"), main("capacity", "Bag fees + assigned"), main("demand", "Bag fees + assigned")],
    [`Leaving out the routes Spirit flew`, spirit("share"), null, spirit("demand")],
    ["For comparison: the year before any fee (2024)", placebo("share"), placebo("capacity"), placebo("demand"), "placebo"],
  ];
  // Seat part for the Spirit row is passenger share minus the demand part (the identity holds exactly).
  const sp = lines[3]; if (sp[1] && sp[3]) sp[2] = { est: sp[1].est - sp[3].est, derived: true };
  $("key-table").append(
    h("thead", {}, h("tr", {}, ["Period", "Change in passenger share", "From seats flown", "From travelers leaving or joining"].map((t, i) => h("th", { scope: "col", class: i ? "num" : null, text: t })))),
    h("tbody", {}, lines.map(([label, share, cap, dem, cls]) => h("tr", { class: cls || null },
      h("td", { text: label }), cell(share, "Share", true),
      cap && cap.derived ? h("td", { class: "num", "data-label": "Seats", text: fmt.spts(cap.est, 2) }) : cell(cap, "Seats"),
      cell(dem, "Travelers")))));
  $("routes-takeaway").append(h("strong", { text: "Travelers didn't leave anywhere. " }),
    `Even leaving out Spirit's routes, where Spirit's collapse sent travelers Southwest's way, the travelers part is ${pts(spirit("demand").est)}, effectively zero. Where share moved, it followed the seats Southwest chose to fly.`);
  /* ---------- Conclusion ---------- */
  const takeaway = (lead, text) => h("li", {}, h("span", {}, h("strong", { text: lead + " " }), text));
  $("takeaways").append(
    takeaway("Travelers stayed.", `Southwest charged for bags and assigned seats without measurably losing travelers to rivals: its share on shared routes held at ${fmt.pct(allShare.baseline, 1)}.`),
    takeaway("Share follows seats.", `Where share dipped, Southwest had chosen to fly fewer seats (${R.routes_share_down_1pt_plus_mostly_capacity} of ${R.routes_share_down_1pt_plus} routes), and the dip began in 2024, before any fee.`),
    takeaway("Southwest is in control.", "The new fees didn't push travelers away, so how much of each route Southwest wins comes down to how many seats it decides to fly."),
  );
})();
