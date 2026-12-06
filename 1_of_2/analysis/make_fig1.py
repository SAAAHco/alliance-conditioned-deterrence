"""Figure 1: monthly air and sea counts recorded by GEETHA, January 2016 to October 2026.

Usage: python -I make_fig1.py <data_dir> <out_png> [manuscript]
With "manuscript" the title, subtitle and source line are left out and the background is white.
Two panels on one time axis (never a dual axis). Colours are slots 1-3 of the validated default
palette; text uses ink colours, not series colours.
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

air = pd.read_csv(D + "/derived_air_sea_monthly.csv")
air = air[air.year >= 2016].copy()
air["date"] = pd.to_datetime(dict(year=air.year, month=air.month, day=15))
full = pd.DataFrame({"date": pd.date_range("2016-01-15", "2026-10-15", freq="MS") + pd.Timedelta(days=14)})
air = full.merge(air[["date", "viol", "icao"]], on="date", how="left")  # December 2019 stays empty

sea = pd.read_csv(D + "/geetha_sea_monthly_all.csv", encoding="utf-8-sig")
sea = sea[(sea.language == "el") & (sea.month != "TOTAL")].copy()
sea["month"] = sea.month.astype(int)
sea["v"] = pd.to_numeric(sea.territorial_water_violations, errors="coerce")
sea = sea[(sea.year >= 2016)].dropna(subset=["v"])
sea["date"] = pd.to_datetime(dict(year=sea.year, month=sea.month, day=15))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTED, "text.color": INK,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
fig, (a, b) = plt.subplots(2, 1, figsize=(10, 6.2 if MS else 7), sharex=True, gridspec_kw={"height_ratios": [1.25, 1], "hspace": 0.2})
fig.patch.set_facecolor(SURFACE)
for ax in (a, b):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e7e6e2", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_ylim(bottom=0)

a.plot(air.date, air.viol, color=BLUE, linewidth=1.8, label="Airspace violations (10-mile limit)")
a.plot(air.date, air.icao, color=ORANGE, linewidth=1.8, label="FIR infringements")
a.set_ylim(0, 2000)
a.set_title("Air: acts recorded per month", loc="left", fontsize=10, color=INK2, pad=6)
a.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK2, handlelength=1.6)
pk = air.loc[air.viol.idxmax()]
a.annotate("Airspace violations\npeak: {:,.0f} in {}".format(pk.viol, pk.date.strftime("%b %Y")), xy=(pk.date, pk.viol),
           xytext=(pd.Timestamp("2020-02-01"), 1650), color=INK2, fontsize=8.5, ha="left", va="center",
           arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
fi = air[air.date == pd.Timestamp("2025-09-15")].iloc[0]
a.annotate("FIR infringements continue:\n300 in 2024, against 8 violations", xy=(pd.Timestamp("2024-07-15"), 30),
           xytext=(pd.Timestamp("2024-02-01"), 760), color=INK2, fontsize=8.5, ha="left", va="center",
           arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))

b.plot(sea.date, sea.v, color=AQUA, linewidth=1.8)
b.set_ylim(0, 700)
b.set_title("Sea: territorial-water violations recorded per month", loc="left", fontsize=10, color=INK2, pad=6)
b.annotate("Count rises 4.8-fold in 2017,\nwhen the table format changed", xy=(pd.Timestamp("2017-01-15"), 116),
           xytext=(pd.Timestamp("2016-02-01"), 430), color=INK2, fontsize=8.5, ha="left", va="center",
           arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
b.annotate("Fishing vessels\nnamed from 2025", xy=(pd.Timestamp("2025-01-15"), 317),
           xytext=(pd.Timestamp("2025-06-01"), 560), color=INK2, fontsize=8.5, ha="left", va="center",
           arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))

EQ, AD = pd.Timestamp("2023-02-06"), pd.Timestamp("2023-12-07")
for ax in (a, b):
    ax.axvline(EQ, color=INK2, linewidth=0.9, linestyle=(0, (4, 3)))
    ax.axvline(AD, color=MUTED, linewidth=0.9, linestyle=(0, (1, 2)))
b.text(EQ - pd.Timedelta(days=25), 690, "Earthquakes,\n6 Feb 2023", ha="right", va="top", fontsize=8.5, color=INK2)
b.text(AD + pd.Timedelta(days=25), 690, "Athens Declaration,\n7 Dec 2023", ha="left", va="top", fontsize=8.5, color=INK2)

b.xaxis.set_major_locator(mdates.YearLocator())
b.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
b.set_xlim(pd.Timestamp("2015-12-01"), pd.Timestamp("2026-12-15"))
a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: "{:,.0f}".format(v)))

fig.suptitle("After February 2023 the air record collapsed; the sea record did not", x=0.065, y=0.975, ha="left",
             fontsize=13, fontweight="bold", color=INK)
fig.text(0.065, 0.925, "Turkish activity recorded by the Greek defence general staff (GEETHA), January 2016 to October 2026",
         ha="left", fontsize=9.5, color=INK2)
fig.text(0.065, 0.018, "Source: GEETHA daily air tables and yearly sea tables, read 29 November 2026. Air data for December 2019 are missing.\n"
         "Counts follow Greek definitions, which Turkey contests. Dashed line: earthquakes; dotted line: Athens Declaration.",
         ha="left", va="bottom", fontsize=7.8, color=MUTED, linespacing=1.4)
fig.subplots_adjust(left=0.065, right=0.975, top=0.86, bottom=0.105)
if MS:  # the caption in the paper carries the title, the source and the meaning of the lines
    for t in list(fig.texts):
        t.remove()
    fig.subplots_adjust(left=0.065, right=0.975, top=0.955, bottom=0.05)
fig.savefig(OUT, dpi=200, facecolor=SURFACE)
print("saved", OUT)
