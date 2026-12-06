"""Figure 2: three GEETHA series after February 2023, each as a share of its own earlier seasonal pattern.

Usage: python -I make_fig2.py <data_dir> <out_png> [manuscript]
With "manuscript" the title, subtitle and source line are left out, the y axis is labelled and the background is white.
One chart, one axis: every series is indexed to the same base (100 = the monthly pattern recorded before the
earthquakes), so they can share a scale without a second axis. Three-month totals smooth single months.
Colours are slots 1-3 of the validated default palette; text uses ink colours.
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

D, OUT = sys.argv[1], sys.argv[2]
MS = len(sys.argv) > 3 and sys.argv[3] == "manuscript"  # version for the paper: see the end of the script
SURFACE, INK, INK2, MUTED = ("#ffffff" if MS else "#fcfcfb"), "#0b0b0b", "#52514e", "#898781"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"

m = pd.read_csv(D + "/derived_air_sea_monthly.csv")
m["date"] = pd.to_datetime(dict(year=m.year, month=m.month, day=1))
m = m.set_index("date").sort_index()
m = m.reindex(pd.date_range("2016-01-01", "2026-10-01", freq="MS"))  # December 2019 stays empty


def index_series(col, pre_start):
    pre = m.loc[pre_start:"2023-01-01", col].dropna()
    prof = pre.groupby(pre.index.month).mean()
    post = m.loc["2022-11-01":, col]
    exp = pd.Series([prof[d.month] for d in post.index], index=post.index)
    return (100 * post.rolling(3).sum() / exp.rolling(3).sum()).loc["2023-01-01":]


series = [("Sea violations", index_series("sea", "2017-01-01"), AQUA),
          ("FIR infringements", index_series("icao", "2016-01-01"), ORANGE),
          ("Airspace violations", index_series("viol", "2016-01-01"), BLUE)]

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTED, "text.color": INK,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
fig, ax = plt.subplots(figsize=(10, 4.9 if MS else 5.6))
fig.patch.set_facecolor(SURFACE)
ax.set_facecolor(SURFACE)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.grid(axis="y", color="#e7e6e2", linewidth=0.8)
ax.set_axisbelow(True)
ax.tick_params(length=0)
ax.axhline(100, color=INK2, linewidth=0.9, linestyle=(0, (4, 3)))
if not MS:  # in the paper the caption and the axis label say this
    ax.text(pd.Timestamp("2023-05-10"), 104, "100 = the pattern before February 2023", fontsize=8.5, color=INK2, va="bottom", ha="left")
for (name, s, colour), dy in zip(series, (9, -9, 0)):
    ax.plot(s.index, s.values, color=colour, linewidth=2)
    last = s.dropna()
    ax.annotate("%s, %.0f" % (name, last.iloc[-1]), xy=(last.index[-1], last.iloc[-1]), xytext=(8, dy), textcoords="offset points",
                fontsize=8.5, color=INK2, va="center", ha="left")
    ax.plot([last.index[-1]], [last.iloc[-1]], marker="o", markersize=5, color=colour, markeredgecolor=SURFACE, markeredgewidth=1.5)
for when, label, yv in (("2024-07-01", "Sea violations\nstep up, July 2024", 236), ("2024-08-01", "FIR infringements\nreturn, August 2024", 196),
                        ("2025-01-01", "Airspace violations\nreturn, January 2025", 19)):
    d = pd.Timestamp(when)
    ax.axvline(d, color=MUTED, linewidth=0.8, linestyle=(0, (1, 2)))
    side = "left"
    if MS and when == "2024-08-01":  # in the paper the two 2024 labels share one block left of both dotted lines
        continue
    if MS and when == "2024-07-01":
        label, d, side = "Sea violations step up, July 2024\nFIR infringements return, August 2024", d - pd.Timedelta(days=24), "right"
    ax.text(d + pd.Timedelta(days=12), yv, label, fontsize=8, color=INK2, va="center", ha=side)
ax.set_ylim(0, 260)
ax.set_xlim(pd.Timestamp("2023-01-01"), pd.Timestamp("2027-06-15"))
ax.xaxis.set_major_locator(mdates.YearLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set_xticks([pd.Timestamp("%d-01-01" % yv) for yv in (2023, 2024, 2025, 2026)])
fig.suptitle("Pressure returned in order of legal ambiguity", x=0.06, y=0.975, ha="left", fontsize=13, fontweight="bold", color=INK)
fig.text(0.06, 0.915, "Recorded Turkish activity as a share of its own pre-earthquake seasonal pattern (three-month totals), January 2023 to October 2026",
         ha="left", fontsize=9.2, color=INK2)
fig.text(0.06, 0.02, "Source: GEETHA daily air tables and yearly sea tables, read 29 November 2026. Base: monthly averages for 2016 to January 2023 (sea: from 2017).\n"
         "Dotted lines: level shifts chosen by a least-squares segmentation of each monthly series. Counts follow Greek definitions, which Turkey contests.",
         ha="left", va="bottom", fontsize=7.8, color=MUTED, linespacing=1.4)
fig.subplots_adjust(left=0.06, right=0.975, top=0.86, bottom=0.15)
if MS:  # the caption in the paper carries the title, the source and the meaning of the lines
    for t in list(fig.texts):
        t.remove()
    ax.set_ylabel("Recorded count as % of expected count")
    fig.subplots_adjust(left=0.075, right=0.975, top=0.965, bottom=0.075)
fig.savefig(OUT, dpi=200, facecolor=SURFACE)
print("saved", OUT)
for name, s, _ in series:
    print("  %-30s 2023 mean %.0f | 2024 mean %.0f | 2025 mean %.0f | 2026 mean %.0f" % (
        name, s["2023"].mean(), s["2024"].mean(), s["2025"].mean(), s["2026"].mean()))
print("  three months to January 2023: " + " | ".join("%s %.0f" % (name, s[pd.Timestamp("2023-01-01")]) for name, s, _ in series))
