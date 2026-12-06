"""Figures made for the manuscript (the two monthly figures come from make_fig1.py and make_fig2.py with "manuscript").

Usage: python -I make_paper_figures.py <project_dir> [name ...]
Names: overview platforms forecast matrix statements estonia attention (all when none is given). The older single-panel
figure of European Council vocabulary can still be drawn by calling euco() and is now panel B of statements.
Run conditions_analysis.py and response_patterns.py first: matrix and statements read their output.

Writes PNG files to paper/figures/. Nothing inside an image states a title or a source: the captions in the paper do.
Colours follow one rule across the paper: blue, orange and aqua are the three Greek series (airspace, FIR, sea);
yellow marks an allied actor (Turkey) and violet an actor outside the alliance (Russia, Belarus). Both sets were
checked with the palette validator of the chart skill on a white surface. Every figure has one axis per panel.
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from sklearn.metrics import roc_auc_score, roc_curve

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D, OUT = os.path.join(P, "data"), os.path.join(P, "paper", "figures")
os.makedirs(OUT, exist_ok=True)
INK, INK2, MUTED, GRID, BASE, EMPTY = "#0b0b0b", "#52514e", "#898781", "#e7e6e2", "#c3c2b7", "#eeede9"
BLUE, ORANGE, AQUA, YELLOW, VIOLET = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#6250d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white"})
read = lambda n, **k: pd.read_csv(os.path.join(D, n), encoding="utf-8-sig", **k)
num = mdates.date2num


def ax_in(fig, left, top, width, height):
    """An axes placed in inches from the top left corner of the figure."""
    w, h = fig.get_size_inches()
    return fig.add_axes([left / w, 1 - (top + height) / h, width / w, height / h])


def clean(ax, grid="y"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    if grid:
        ax.grid(axis=grid, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=250)
    plt.close(fig)
    print("saved", name)


def comma(ax):
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: "{:,.0f}".format(v)))


# ------------------------------------------------------------------ overview: activity and collective responses on one timeline
def overview():
    yr = read("derived_air_by_year.csv")
    yr = yr[yr.year >= 2016]
    ev = read("events_russian_airspace.csv", parse_dates=["date"])
    a4 = read("nato_article4_consultations.csv", parse_dates=["date"])
    a4 = a4[a4.date >= "2014-01-01"]
    nac = read("nato_official_texts_index.csv")
    nac["date"] = pd.to_datetime(nac.date, errors="coerce")
    nac = nac[(nac.is_council_statement == 1) & (nac.date >= "2015-01-01")]
    eu = read("euco_paragraphs_turkiye_russia.csv", parse_dates=["date"])
    air_ru = eu[(eu.airspace == 1) & (eu.names_russia_or_belarus == 1)]
    air_tr = eu[(eu.airspace == 1) & (eu.names_turkiye == 1)]
    nac_ru, nac_gr = nac[nac.mentions_russia == 1], nac[(nac.mentions_greece == 1) | (nac.mentions_cyprus_eastmed == 1)]
    print("  overview: council statements %d, naming Russia or Belarus %d, naming Greece or Cyprus %d | airspace paragraphs: Russia or Belarus %d in %d texts, Turkey %d | Article 4 since 2014: %d"
          % (len(nac), len(nac_ru), len(nac_gr), len(air_ru), air_ru.date.nunique(), len(air_tr), len(a4)))

    bars = [("Turkish violations of Greek airspace recorded by Greece, per year", yr.year.values, yr.airspace_violations.values, BLUE, [2019, 2026], [0, 5000, 10000], 12800, 0.92),
            ("Turkish violations of Greek territorial waters recorded by Greece, per year", yr.year.values[1:], yr.sea_violations_full_table.values[1:], AQUA, [2026], [0, 1500, 3000], 3700, 0.92),
            ("Russian violations of allied airspace, events per year (n = %d)" % len(ev), np.arange(2014, 2027), ev.groupby(ev.date.dt.year).size().reindex(range(2014, 2027), fill_value=0).values,
             VIOLET, [2026], [0, 10, 20, 30], 33, 0.78)]
    lanes = [("Article 4 consultations at NATO, by requesting ally", a4.date, 0.44),
             ("North Atlantic Council statements that name Russia or Belarus (%d of %d since 2015)" % (len(nac_ru), len(nac)), nac_ru.date, 0.22),
             ("North Atlantic Council statements that name Greece, the Aegean, Cyprus, or the Eastern Mediterranean (%d of %d)" % (len(nac_gr), len(nac)), nac_gr.date, 0.22),
             ("European Council texts with a paragraph on airspace that names Russia or Belarus (%d texts, 2015 to June 2026)" % air_ru.date.nunique(), air_ru.date.drop_duplicates(), 0.22),
             ("European Council texts with a paragraph on airspace that names Turkey (%d texts)" % air_tr.date.nunique(), air_tr.date.drop_duplicates(), 0.22)]
    W, L, AW, TITLE, HEADER = 8.0, 0.62, 7.22, 0.24, 0.3
    H = 0.1 + HEADER + sum(TITLE + b[7] + 0.1 for b in bars) + 0.3 + HEADER + sum(TITLE + ln[2] + 0.05 for ln in lanes) + 0.3
    fig = plt.figure(figsize=(W, H))
    x0, x1 = num(pd.Timestamp("2014-01-01")), num(pd.Timestamp("2027-01-01"))
    mids = [num(pd.Timestamp(year=y, month=7, day=2)) for y in range(2014, 2027)]

    def frame(ax, labels):
        ax.set_xlim(x0, x1)
        for y in range(2015, 2027):
            ax.axvline(num(pd.Timestamp(year=y, month=1, day=1)), color=GRID, linewidth=0.8, zorder=0)
        ax.set_xticks(mids)
        ax.set_xticklabels([str(y) for y in range(2014, 2027)] if labels else [])

    top = 0.1
    fig.text(L / W, 1 - (top + 0.2) / H, "Recorded activity", fontsize=9.5, fontweight="bold", color=INK)
    top += HEADER
    for k, (title, years, vals, colour, partial, ticks, ymax, height) in enumerate(bars):
        top += TITLE
        ax = ax_in(fig, L, top, AW, height)
        clean(ax)
        frame(ax, labels=(k == len(bars) - 1))
        for y, v in zip(years, vals):
            ax.bar(num(pd.Timestamp(year=int(y), month=7, day=2)), v, width=300, color=colour, alpha=0.5 if y in partial else 1.0, linewidth=0)
        ax.set_ylim(0, ymax)
        ax.set_yticks(ticks)
        comma(ax)
        ax.set_title(title, loc="left", fontsize=8.5, color=INK2, pad=4)
        big = int(np.argmax(vals))
        ax.text(num(pd.Timestamp(year=int(years[big]), month=7, day=2)), vals[big] + ymax * 0.02, "{:,.0f}".format(vals[big]), ha="center", va="bottom", fontsize=7.5, color=INK2)
        small = int(np.argmin(vals))  # a bar too short to see is labelled, so that it is not read as a missing year
        if vals[small] < ymax * 0.01:
            ax.text(num(pd.Timestamp(year=int(years[small]), month=7, day=2)), vals[small] + ymax * 0.02, "{:,.0f}".format(vals[small]), ha="center", va="bottom", fontsize=7.5, color=INK2)
        top += height + 0.1
    top += 0.3
    fig.text(L / W, 1 - (top + 0.2) / H, "Collective responses", fontsize=9.5, fontweight="bold", color=INK)
    top += HEADER
    short = {"Türkiye": "Turkey", "Poland": "Poland", "Estonia": "Estonia"}
    for k, (title, dates, height) in enumerate(lanes):
        top += TITLE
        ax = ax_in(fig, L, top, AW, height)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
        ax.set_yticks([])
        frame(ax, labels=(k == len(lanes) - 1))
        ax.set_ylim(-1, 1 if k else 3.2)
        ax.axhline(0, color=BASE, linewidth=0.8, zorder=1)
        ax.set_title(title, loc="left", fontsize=8.5, color=INK2, pad=3)
        if len(dates):
            ax.plot([num(d) for d in dates], [0] * len(dates), "o", markersize=6, color=INK, markeredgecolor="white", markeredgewidth=0.9, zorder=3, clip_on=False)
        else:
            ax.text((x0 + x1) / 2, 0, "none", ha="center", va="center", fontsize=8, color=MUTED, style="italic", bbox=dict(facecolor="white", edgecolor="none", pad=2), zorder=3)
        if k == 0:  # who asked; two consultations in September 2025 share one label
            done = False
            for r in a4.itertuples():
                if r.date >= pd.Timestamp("2025-09-01"):
                    if not done:
                        ax.text(num(pd.Timestamp("2025-09-16")), 0.85, "Poland, Estonia", ha="center", va="bottom", fontsize=7.5, color=INK2)
                    done = True
                else:
                    ax.text(num(r.date), 0.85, short.get(r.requested_by, "eight allies"), ha="center", va="bottom", fontsize=7.5, color=INK2)
        top += height + 0.05
    save(fig, "figure_overview.png")


# ------------------------------------------------------------------ platforms: crewed and uncrewed aircraft per year
def platforms():
    yr = read("derived_air_by_year.csv")
    yr = yr[yr.year >= 2016]
    fig, ax = plt.subplots(figsize=(8, 3.3))
    clean(ax)
    crewed = yr.aircraft - yr.uav
    ax.bar(yr.year, crewed, width=0.72, color=BASE, edgecolor="white", linewidth=1.2, label="Crewed aircraft")
    ax.bar(yr.year, yr.uav, width=0.72, bottom=crewed, color=BLUE, edgecolor="white", linewidth=1.2, label="Uncrewed aircraft (share of all aircraft above the bar)")
    for r in yr.itertuples():
        if r.uav_pct_of_aircraft >= 1:
            ax.text(r.year, r.aircraft + 45, "%.0f%%" % r.uav_pct_of_aircraft, ha="center", va="bottom", fontsize=8, color=INK2)
    ax.set_xticks(yr.year)
    ax.set_xticklabels([("%d*" % y if c != "full year" else str(y)) for y, c in zip(yr.year, yr.coverage)])
    ax.set_ylim(0, 3150)
    ax.set_ylabel("Aircraft recorded")
    comma(ax)
    ax.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=INK2, handlelength=1.2)
    fig.subplots_adjust(left=0.085, right=0.985, top=0.96, bottom=0.11)
    print("  platforms: uncrewed share by year", dict(zip(yr.year, yr.uav_pct_of_aircraft)), "| part years", [int(y) for y, c in zip(yr.year, yr.coverage) if c != "full year"])
    save(fig, "figure_platforms.png")


# ------------------------------------------------------------------ forecast: weekly record against the boosted forecast, and the errors
def forecast():
    wk = read("model_backtest_weekly.csv", parse_dates=["week_ending"])
    sm = read("model_backtest_summary.csv")
    one = wk[wk.horizon_weeks == 1].sort_values("week_ending")
    fig = plt.figure(figsize=(8, 5.9))
    ax = ax_in(fig, 0.75, 0.3, 7.1, 2.3)
    clean(ax)
    ax.set_yscale("function", functions=(lambda v: np.sqrt(np.clip(v, 0, None)), lambda v: np.square(v)))
    ax.plot(one.week_ending, one.actual, color=BLUE, linewidth=1.3, label="Recorded")
    ax.plot(one.week_ending, one.boosted_model, color=INK, linewidth=0.7, label="Forecast one week ahead, gradient-boosted model")
    top = max(one.actual.max(), one.boosted_model.max())
    ax.set_ylim(0, top * 1.5)
    ax.set_yticks([t for t in (0, 10, 50, 100, 250, 500, 1000) if t <= top])
    comma(ax)
    ax.set_ylabel("Airspace violations per week\n(square-root scale)")
    eq = pd.Timestamp("2023-02-06")
    ax.axvline(eq, color=INK2, linewidth=0.9, linestyle=(0, (4, 3)))
    ax.text(eq + pd.Timedelta(days=25), top * 1.42, "Earthquakes, 6 Feb 2023", ha="left", va="top", fontsize=8, color=INK2)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_xlim(one.week_ending.min() - pd.Timedelta(days=20), one.week_ending.max() + pd.Timedelta(days=20))
    ax.legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=INK2, handlelength=1.6, borderaxespad=0.1)
    fig.text(0.012, 1 - 0.22 / 5.9, "A", fontsize=11, fontweight="bold", color=INK)
    fig.text(0.012, 1 - 3.28 / 5.9, "B", fontsize=11, fontweight="bold", color=INK)
    periods = list(dict.fromkeys(sm.period))
    for k, h in enumerate((1, 4)):
        bx = ax_in(fig, 0.75 + k * 3.7, 3.45, 3.4, 1.75)
        clean(bx)
        s = sm[sm.horizon_weeks == h]
        bx.axhline(1, color=INK2, linewidth=0.9, linestyle=(0, (4, 3)))
        for i, p in enumerate(periods):
            for model, dx, face in (("mean_8_weeks", -0.13, "white"), ("boosted_model", 0.13, INK)):
                v = float(s[(s.period == p) & (s.model == model)].error_relative_to_last_value.iloc[0])
                bx.plot([i + dx], [v], "o", markersize=7, markerfacecolor=face, markeredgecolor=INK, markeredgewidth=1.2, zorder=3)
                bx.text(i + dx + (-0.1 if dx < 0 else 0.1), v, "%.2f" % v, ha="right" if dx < 0 else "left", va="center", fontsize=7.5, color=INK2,
                        bbox=dict(facecolor="white", edgecolor="none", pad=0.8), zorder=2)
        bx.set_xlim(-0.55, len(periods) - 0.45)
        bx.set_ylim(0, 4.3)
        bx.set_yticks([0, 1, 2, 3, 4])
        bx.set_xticks(range(len(periods)))
        bx.set_xticklabels(["%s\n%d weeks\nmean %s a week" % (p, int(s[s.period == p].weeks.iloc[0]), ("%.0f" if s[s.period == p].mean_weekly_violations.iloc[0] >= 100 else "%.1f")
                                                             % s[s.period == p].mean_weekly_violations.iloc[0]) for p in periods], fontsize=7.5)
        bx.set_title("Forecast %s ahead" % ("one week" if h == 1 else "four weeks"), loc="left", fontsize=8.5, color=INK2, pad=4)
        if k == 0:
            bx.set_ylabel("Error relative to carrying\nthe last value forward")
        else:
            bx.legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=7, markerfacecolor=INK, markeredgecolor=INK, label="Gradient-boosted model"),
                               Line2D([], [], marker="o", linestyle="", markersize=7, markerfacecolor="white", markeredgecolor=INK, markeredgewidth=1.2, label="Mean of the previous eight weeks")],
                      loc="upper right", frameon=False, fontsize=8, labelcolor=INK2, handletextpad=0.3, borderaxespad=0.1)
    save(fig, "figure_forecast.png")


# ------------------------------------------------------------------ matrix: conditions and collective responses, incident by incident
def fmt_date(s):
    s = "" if pd.isna(s) else str(s)
    if len(s) == 10:
        return pd.Timestamp(s).strftime("%d %b %Y").lstrip("0")
    if len(s) == 7:
        return pd.Timestamp(s + "-01").strftime("%b %Y")
    return s or "undated"


def span(start, end):
    """A short date label: one day, or the months an act ran over when it lasted more than eight days."""
    s, e = ("" if pd.isna(start) else str(start)), ("" if pd.isna(end) else str(end))
    if not s:
        return "to " + fmt_date(e) if e else "undated"
    if len(s) == 10 and len(e) == 10 and (pd.Timestamp(e) - pd.Timestamp(s)).days > 8:
        a, b = pd.Timestamp(s), pd.Timestamp(e)
        return "%s to %s" % (a.strftime("%b") if a.year == b.year else a.strftime("%b %Y"), b.strftime("%b %Y"))
    return fmt_date(s)


DOMAIN = {"Air, crewed": "crewed aircraft", "Air, crewed and uncrewed": "aircraft, drones", "Air, uncrewed": "drones", "Sea surface; seabed and cables": "ships, seabed",
          "Sea surface": "ships", "Seabed: drilling": "drilling", "Air: radar lock": "radar lock", "Legal act": "legal act", "Seabed and cables": "seabed, cables",
          "Border act": "border act", "Air: balloons": "balloons"}


def matrix():
    t = read("conditions_table.csv")  # made by conditions_analysis.py
    inc = read("incidents.csv").set_index("incident_id")
    conds = [("ASKED_NATO", "Target asked NATO"), ("ASKED_EU", "Target asked the EU"), ("CLEAR", "Law uncontested"), ("CERTAIN", "Actor identified"),
             ("OVERLAND", "Over land or inhabited place"), ("HARM", "Damage, disruption, or loss")]
    outs = [("nato_names_and_condemns", "NATO names actor and violation"), ("eu_names_and_condemns_within_7_days", "EU names both within 7 days"),
            ("european_council_text", "European Council text"), ("collective_measure", "Collective measure")]
    t["start"] = [inc.loc[i, "date_start"] if not pd.isna(inc.loc[i, "date_start"]) else inc.loc[i, "date_end"] for i in t.incident_id]
    t["sortdate"] = t.start.fillna("9999").astype(str)
    blocks = [("Actor is an ally of the target (n = %d)", t[t.OUTSIDER == 0], YELLOW), ("Actor is outside the alliance (n = %d)", t[t.OUTSIDER == 1], VIOLET)]
    W, ROW, PITCH, GAP, X0, TW, TH, HEADH = 7.6, 0.17, 0.36, 0.26, 3.12, 0.26, 0.12, 1.45
    H = 0.08 + HEADH + sum(0.3 + ROW * len(b[1]) + 0.08 for b in blocks) + 0.62
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    xs = [X0 + i * PITCH for i in range(len(conds))] + [X0 + len(conds) * PITCH + GAP + j * PITCH for j in range(len(outs))]
    for x, (_, label) in zip(xs, conds + outs):
        ax.text(x - 0.05, 0.08 + HEADH - 0.06, label, rotation=50, ha="left", va="bottom", fontsize=7.6, color=INK2, rotation_mode="anchor")
    y = 0.08 + HEADH
    for title, sub, colour in blocks:
        sub = sub.sort_values(["ASKED_NATO", "ASKED_EU", "CLEAR", "sortdate"], ascending=[False, False, False, True])
        ax.text(0.1, y + 0.17, title % len(sub), fontsize=8.5, fontweight="bold", color=INK, va="center")
        y += 0.3
        for r in sub.itertuples():
            target = str(r.target).replace("France (aircraft on a NATO operation)", "France").replace(";", ",")
            ax.text(0.1, y + ROW / 2, "%s, %s" % (target, span(inc.loc[r.incident_id, "date_start"], inc.loc[r.incident_id, "date_end"])), fontsize=7.6, color=INK2, va="center")
            ax.text(2.08, y + ROW / 2, DOMAIN[inc.loc[r.incident_id, "domain"]], fontsize=7.0, color=MUTED, va="center")
            for x, (col, _) in zip(xs, conds + outs):
                v = getattr(r, col)
                if pd.isna(v):
                    ax.plot([x], [y + ROW / 2], "o", markersize=2.2, color=MUTED)
                else:
                    ax.add_patch(Rectangle((x - TW / 2, y + (ROW - TH) / 2), TW, TH, facecolor=colour if int(v) == 1 else EMPTY, edgecolor="none"))
            y += ROW
        y += 0.08
    for lab, a, b in (("Conditions", xs[0], xs[len(conds) - 1]), ("Collective responses", xs[len(conds)], xs[-1])):
        ax.plot([a - TW / 2, b + TW / 2], [y + 0.04, y + 0.04], color=BASE, linewidth=0.9)
        ax.text((a + b) / 2, y + 0.16, lab, ha="center", va="center", fontsize=8.5, fontweight="bold", color=INK)
    ly = y + 0.44
    ax.add_patch(Rectangle((0.1, ly - TH / 2), TW * 0.8, TH, facecolor=YELLOW, edgecolor="none"))
    ax.add_patch(Rectangle((0.1 + TW * 0.8 + 0.04, ly - TH / 2), TW * 0.8, TH, facecolor=VIOLET, edgecolor="none"))
    ax.text(0.68, ly, "yes", fontsize=7.6, color=INK2, va="center")
    ax.add_patch(Rectangle((1.05, ly - TH / 2), TW * 0.8, TH, facecolor=EMPTY, edgecolor="none"))
    ax.text(1.36, ly, "no", fontsize=7.6, color=INK2, va="center")
    ax.plot([1.72], [ly], "o", markersize=2.2, color=MUTED)
    ax.text(1.8, ly, "not assessed", fontsize=7.6, color=INK2, va="center")
    print("  matrix rows:", " | ".join("%s %s [%s .. %s] -> %s" % (i, str(inc.loc[i, "target"])[:10], inc.loc[i, "date_start"], inc.loc[i, "date_end"], span(inc.loc[i, "date_start"], inc.loc[i, "date_end"]))
                                       for i in t.incident_id))
    print("  matrix: NATO names actor and violation by block:", {b[0][:14]: "%d of %d" % (b[1].nato_names_and_condemns.sum(), len(b[1])) for b in blocks},
          "| collective measure by ASKED:", {int(k): "%d of %d" % (v.sum(), len(v)) for k, v in t.groupby("ASKED").collective_measure})
    print("  matrix: not assessed (dots):", {c: int(t[c].isna().sum()) for c, _ in outs})
    save(fig, "figure_matrix.png")


# ------------------------------------------------------------------ statements: what European bodies said, by actor
def statements():
    """Two panels with one form: coded statements on the matched incidents (A) and European Council paragraphs (B)."""
    rp = read("response_patterns.csv")
    rp = rp[rp.group == "EU and NATO bodies"].set_index("variable")
    rows_a = [("names_actor", "Names the actor"), ("calls_it_a_violation", "Calls the act a violation\nor condemns it"), ("frame_security", "Security frame"),
              ("security_defense", "Terms of collective defence"), ("frame_law", "Legal frame"), ("frame_bilateral", "Bilateral frame")]
    e = read("euco_paragraphs_turkiye_russia.csv")
    tr, ru = e[e.names_turkiye == 1], e[(e.names_russia_or_belarus == 1) & (e.names_turkiye == 0)]  # as in analyze_euco.py: a paragraph that names both counts as Turkish
    groups = [("Condemnation", ["condemns"]), ("Sanctions or restrictive measures", ["sanctions"]), ("Concern", ["concern"]), ("Dialogue or negotiation", ["dialogue"]), ("Solidarity", ["solidarity"])]
    share = lambda d, cols: 100 * (d[cols].sum(axis=1) > 0).mean()
    fig = plt.figure(figsize=(8, 5.95))
    axa, axb = ax_in(fig, 2.25, 0.62, 5.55, 2.18), ax_in(fig, 2.25, 3.65, 5.55, 1.82)

    def dumbbell(ax, vals, labels, xmax, ticks, pad):
        clean(ax, grid="x")
        ax.spines["bottom"].set_visible(False)
        for k, (a, b) in enumerate(vals):
            ax.plot([a, b], [k, k], color=BASE, linewidth=2.2, zorder=1, solid_capstyle="round")
            ax.plot([a], [k], "o", markersize=9, color=YELLOW, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
            ax.plot([b], [k], "o", markersize=9, color=VIOLET, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
            if abs(a - b) < pad * 4.6:  # the two labels would meet: put both outside the pair
                lo, hi = min(a, b), max(a, b)
                ax.text(lo - pad, k, "%.0f%%" % lo, ha="right", va="center", fontsize=8.5, color=INK2)
                ax.text(hi + pad, k, "%.0f%%" % hi, ha="left", va="center", fontsize=8.5, color=INK2)
            else:
                for v, other in ((a, b), (b, a)):
                    ax.text(v + (pad if v > other else -pad), k, "%.0f%%" % v, ha="left" if v > other else "right", va="center", fontsize=8.5, color=INK2)
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=8.5)
        ax.set_ylim(len(labels) - 0.5, -0.6)
        ax.set_xlim(-xmax * 0.085, xmax * 1.1)
        ax.set_xticks(ticks)
        ax.set_xticklabels(["%d%%" % v for v in ticks])

    va = [(100 * rp.loc[v, "allied_share"], 100 * rp.loc[v, "outside_share"]) for v, _ in rows_a]
    dumbbell(axa, va, [l for _, l in rows_a], 100, [0, 25, 50, 75, 100], 3.4)
    axa.set_xlabel("Share of statements by EU and NATO bodies on the matched incidents")
    vb = [(share(tr, cols), share(ru, cols)) for _, cols in groups]
    dumbbell(axb, vb, [g[0] for g in groups], 30, [0, 10, 20, 30], 1.1)
    axb.set_xlabel("Share of European Council paragraphs that contain a word of the group")
    na, nb = int(rp.loc["names_actor", "allied_n"]), int(rp.loc["names_actor", "outside_n"])
    for ax, letter, note, top in ((axa, "A", "%d statements on incidents with an allied actor, %d on incidents with an outside actor" % (na, nb), 1 + 0.182 / 2.18),
                                  (axb, "B", "%d paragraphs that name Turkey, %d that name Russia or Belarus" % (len(tr), len(ru)), 1.1)):
        ax.text(-0.405, top, letter, transform=ax.transAxes, fontsize=11, fontweight="bold", color=INK, va="center")
        ax.text(-0.36, top, note, transform=ax.transAxes, fontsize=8, color=INK2, va="center")
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=8, color=YELLOW, label="Allied actor (Turkey)"),
                        Line2D([], [], marker="o", linestyle="", markersize=8, color=VIOLET, label="Actor outside the alliance (Russia or Belarus)")],
               loc="upper left", bbox_to_anchor=(0.005, 1.0), ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2, handletextpad=0.3, columnspacing=1.6)
    for (v, label), (a, b) in zip(rows_a, va):
        print("  statements A: %-42s allied %4.0f%% (n = %d) | outside %4.0f%% (n = %d)" % (label.replace("\n", " "), a, na, b, nb))
    for (label, _), (a, b) in zip(groups, vb):
        print("  statements B: %-42s Turkey %4.1f%% (n = %d) | Russia or Belarus %4.1f%% (n = %d)" % (label, a, len(tr), b, len(ru)))
    save(fig, "figure_statements.png")


# ------------------------------------------------------------------ euco: vocabulary of European Council paragraphs
def euco():
    e = read("euco_paragraphs_turkiye_russia.csv")
    tr, ru = e[e.names_turkiye == 1], e[(e.names_russia_or_belarus == 1) & (e.names_turkiye == 0)]  # as in analyze_euco.py: a paragraph that names both counts as Turkish
    groups = [("Condemnation", ["condemns"]), ("Sanctions or restrictive measures", ["sanctions"]), ("Concern", ["concern"]), ("Dialogue or negotiation", ["dialogue"]), ("Solidarity", ["solidarity"])]
    share = lambda d, cols: 100 * (d[cols].sum(axis=1) > 0).mean()
    fig, ax = plt.subplots(figsize=(8, 2.75))
    clean(ax, grid="x")
    ax.spines["bottom"].set_visible(False)
    for k, (label, cols) in enumerate(groups):
        a, b = share(tr, cols), share(ru, cols)
        print("  euco: %-34s Turkey %4.1f%% (n = %d) | Russia or Belarus %4.1f%% (n = %d)" % (label, a, len(tr), b, len(ru)))
        ax.plot([a, b], [k, k], color=BASE, linewidth=2.2, zorder=1, solid_capstyle="round")
        ax.plot([a], [k], "o", markersize=9, color=YELLOW, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
        ax.plot([b], [k], "o", markersize=9, color=VIOLET, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
        for v, other in ((a, b), (b, a)):
            ax.text(v + (1.1 if v > other else -1.1), k, "%.0f%%" % v, ha="left" if v > other else "right", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([g[0] for g in groups], fontsize=8.5)
    ax.set_ylim(len(groups) - 0.5, -0.6)
    ax.set_xlim(-2.5, 31)
    ax.set_xticks([0, 10, 20, 30])
    ax.set_xticklabels(["0%", "10%", "20%", "30%"])
    ax.set_xlabel("Share of paragraphs that contain a word of the group")
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=8, color=YELLOW, label="Paragraphs that name Turkey (n = %d)" % len(tr)),
                        Line2D([], [], marker="o", linestyle="", markersize=8, color=VIOLET, label="Paragraphs that name Russia or Belarus (n = %d)" % len(ru))],
               loc="upper left", bbox_to_anchor=(0.01, 1.0), ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2, handletextpad=0.3, columnspacing=1.6)
    fig.subplots_adjust(left=0.27, right=0.985, top=0.9, bottom=0.17)
    save(fig, "figure_euco.png")


# ------------------------------------------------------------------ estonia: twelve years of recorded violations
def estonia():
    ev = read("events_russian_airspace.csv", parse_dates=["date"])
    es = ev[ev.target == "Estonia"].copy()
    es["minutes"] = pd.to_numeric(es.duration_minutes, errors="coerce")
    es["protest"] = pd.to_numeric(es.national_protest_in_notice, errors="coerce").fillna(0).astype(int)
    known = es.dropna(subset=["minutes"])
    fig, ax = plt.subplots(figsize=(8, 3.2))
    clean(ax)
    for flag, face in ((1, VIOLET), (0, "white")):
        s = known[known.protest == flag]
        ax.plot(s.date, s.minutes, "o", markersize=6.5, markerfacecolor=face, markeredgecolor=VIOLET if flag == 0 else "white", markeredgewidth=1.3 if flag == 0 else 0.8, linestyle="",
                zorder=3, label="Protest recorded in the notice" if flag else "No protest recorded in the notice")
    big = known.loc[known.minutes.idxmax()]
    ax.annotate("%s: three armed fighters, %.0f minutes;\nArticle 4 consultations requested the same day" % (big.date.strftime("%d %B %Y").lstrip("0"), big.minutes), xy=(big.date, big.minutes),
                xytext=(pd.Timestamp("2018-03-01"), 11.6), fontsize=8, color=INK2, ha="left", va="center", arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
    ax.set_ylim(0, 13)
    ax.set_yticks([0, 2, 4, 6, 8, 10, 12])
    ax.set_ylabel("Minutes inside Estonian airspace")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_xlim(pd.Timestamp("2013-12-01"), pd.Timestamp("2026-12-20"))
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.8), frameon=False, fontsize=8.5, labelcolor=INK2, handletextpad=0.3, borderaxespad=0.2)
    fig.subplots_adjust(left=0.075, right=0.985, top=0.96, bottom=0.11)
    before = es[es.date < "2025-09-01"]
    print("  estonia: %d events, %d with a duration | median %.2f min | under two minutes %.0f%% | longest %.0f, next %.0f | before Sep 2025: %d events, protest recorded for %d | protest recorded overall %d"
          % (len(es), len(known), known.minutes.median(), 100 * (known.minutes < 2).mean(), known.minutes.max(), known.minutes.nlargest(2).iloc[-1], len(before), before.protest.sum(), es.protest.sum()))
    save(fig, "figure_estonia.png")


# ------------------------------------------------------------------ attention: what predicted a headline, and how well
NAMES = {"log_amount": "Number of objects (log)", "wartime": "After 24 February 2022", "since_2025": "Since January 2025", "target_romania": "Target: Romania",
         "damage": "Damage, casualties, or a shootdown", "log_other_events_14_days": "Other events in prior 14 days (log)", "target_estonia": "Target: Estonia",
         "drone": "Drone", "target_poland": "Target: Poland", "missile": "Missile"}


def attention():
    m = read("events_model_attention.csv")
    co = m[m.row == "coefficient"].copy()
    co["value"] = co.value.astype(float)
    p = read("events_model_loo_predictions.csv")
    fig = plt.figure(figsize=(8, 3.85))
    ax = ax_in(fig, 2.75, 0.3, 2.45, 2.65)
    clean(ax, grid="x")
    ax.axvline(0, color=INK2, linewidth=0.9)
    for k, r in enumerate(co.itertuples()):
        out = not (r.low < 0 < r.high)
        ax.plot([r.low, r.high], [k, k], color=INK2, linewidth=1.3, solid_capstyle="round", zorder=2)
        ax.plot([r.value], [k], "o", markersize=6.5, markerfacecolor=INK if out else "white", markeredgecolor=INK, markeredgewidth=1.2, zorder=3)
    ax.set_yticks(range(len(co)))
    ax.set_yticklabels([NAMES[v] for v in co.variable], fontsize=8.2)
    ax.set_ylim(len(co) - 0.4, -0.6)
    ax.set_xlim(-2.05, 2.05)
    ax.set_xticks([-2, -1, 0, 1, 2])
    ax.set_xlabel("Coefficient per standard deviation\n(fewer headlines to the left, more to the right)", fontsize=8)
    bx = ax_in(fig, 5.75, 0.3, 2.05, 2.05)
    clean(bx, grid="both")
    bx.plot([0, 1], [0, 1], color=MUTED, linewidth=0.9, linestyle=(0, (1, 2)))
    for col, style, label in (("logistic_regression", "-", "Logistic regression"), ("gradient_boosting", (0, (4, 2)), "Gradient boosting")):
        fpr, tpr, _ = roc_curve(p.headline_about_the_act, p[col])
        auc = roc_auc_score(p.headline_about_the_act, p[col])
        bx.plot(fpr, tpr, color=INK, linewidth=1.4, linestyle=style, label="%s, %.2f" % (label, auc))
        print("  attention: %s leave-one-out AUC %.3f | events %d, with a headline %d" % (label, auc, len(p), int(p.headline_about_the_act.sum())))
    bx.set_xlim(0, 1)
    bx.set_ylim(0, 1)
    bx.set_xticks([0, 0.5, 1])
    bx.set_yticks([0, 0.5, 1])
    bx.set_aspect("equal")
    bx.set_xlabel("False positive rate", fontsize=8)
    bx.set_ylabel("True positive rate", fontsize=8)
    bx.legend(loc="upper left", bbox_to_anchor=(-0.05, -0.3), frameon=False, fontsize=8, labelcolor=INK2, handlelength=2.2, title="Area under the curve", title_fontsize=8, alignment="left")
    fig.text(0.012, 1 - 0.2 / 3.85, "A", fontsize=11, fontweight="bold", color=INK)
    fig.text(5.25 / 8, 1 - 0.2 / 3.85, "B", fontsize=11, fontweight="bold", color=INK)
    save(fig, "figure_attention.png")


ALL = dict(overview=overview, platforms=platforms, forecast=forecast, matrix=matrix, statements=statements, estonia=estonia, attention=attention)
if __name__ == "__main__":  # the figure script in paper/ imports this file for its drawing functions and must not trigger a run
    for name in (sys.argv[2:] or list(ALL)):
        ALL[name]()
