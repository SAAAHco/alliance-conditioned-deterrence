"""Interrupted time-series regression for the three monthly Greek series, and a profile of the break date.

Usage: python -I its_regression.py <project_dir> [figure_file]

The paper reports recorded counts as a percentage of the count expected from the earlier seasonal pattern. This
script gives the same comparison as a regression, so that it carries a confidence interval that allows for
overdispersion and for correlation between neighbouring months. For each series (airspace violations, FIR
infringements, territorial-water violations) a Poisson regression of the monthly count on calendar-month effects
and two step terms is fitted: February 2023 to December 2024, and January 2025 to October 2026. The exponent of a
step coefficient is a rate ratio against the months before February 2023. Standard errors are Newey-West with
three lags (robust to overdispersion and to serial correlation). A second fit adds a linear trend.

The break date is then profiled: for every candidate month from January 2018 to December 2025 a model with
calendar-month effects and one step at that month is fitted, and the deviance is recorded. The month with the
lowest deviance is the break the data choose under a single step.

Writes data/its_regression.csv, data/its_break_profile.csv and paper/figures/figure_s1_break_profile.png. A second
argument gives another file for the figure (the supplementary material numbers it Figure S2).
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D, OUT = os.path.join(P, "data"), os.path.join(P, "paper", "figures")
FIG = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, "figure_s1_break_profile.png")
os.makedirs(os.path.dirname(os.path.abspath(FIG)), exist_ok=True)
INK, INK2, MUTED, GRID, BASE = "#0b0b0b", "#52514e", "#898781", "#e7e6e2", "#c3c2b7"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white"})
m = pd.read_csv(os.path.join(D, "derived_air_sea_monthly.csv"), encoding="utf-8-sig")
m["t"] = pd.to_datetime(dict(year=m.year, month=m.month, day=1))
m = m[(m.t >= "2016-01-01") & (m.t <= "2026-10-01")].reset_index(drop=True)
SERIES = [("airspace violations", "viol", "2016-01-01", BLUE), ("FIR infringements", "icao", "2016-01-01", ORANGE), ("territorial-water violations", "sea", "2017-01-01", AQUA)]
rows, prof = [], []


def design(d, steps, trend=False):
    X = pd.get_dummies(d.month, prefix="m", drop_first=True).astype(float)
    X.index = d.index
    for name, a, b in steps:
        X[name] = ((d.t >= a) & (d.t <= b)).astype(float)
    if trend:
        X["trend"] = (d.t.dt.year - 2016) + (d.t.dt.month - 1) / 12.0
    return sm.add_constant(X)


def fit(y, X):
    return sm.GLM(y, X, family=sm.families.Poisson()).fit(cov_type="HAC", cov_kwds={"maxlags": 3})


STEPS = [("February 2023 to December 2024", "2023-02-01", "2024-12-01"), ("January 2025 to October 2026", "2025-01-01", "2026-10-01")]
for label, col, start, colour in SERIES:
    d = m[(m.t >= start) & m[col].notna()].copy()
    y = d[col].astype(float)
    print("\n%s: %d months from %s; missing months left out: %s" % (label, len(d), start[:7], [str(x)[:7] for x in m[(m.t >= start) & m[col].isna()].t]))
    for trend in (False, True):
        r = fit(y, design(d, STEPS, trend))
        for name, a, b in STEPS:
            est, (lo, hi) = r.params[name], r.conf_int().loc[name]
            sub = d[(d.t >= a) & (d.t <= b)]
            rows.append(dict(series=label, model="calendar-month effects" + (" and a linear trend" if trend else ""), period=name, months=len(sub),
                             recorded=int(sub[col].sum()), rate_ratio=round(float(np.exp(est)), 3), ci_low=round(float(np.exp(lo)), 3), ci_high=round(float(np.exp(hi)), 3),
                             p_value=float(r.pvalues[name]), months_in_model=len(d), pearson_dispersion=round(float(r.pearson_chi2 / r.df_resid), 1)))
            print("   %-46s %-30s rate ratio %.3f (95%% CI %.3f to %.3f)  p = %.2g" % (rows[-1]["model"], name, rows[-1]["rate_ratio"], rows[-1]["ci_low"], rows[-1]["ci_high"],
                                                                                   rows[-1]["p_value"]))
    best = None
    for c in pd.date_range("2018-01-01", "2025-12-01", freq="MS"):
        X = design(d, [("step", c, pd.Timestamp("2026-10-01"))])
        if X["step"].sum() < 6 or (1 - X["step"]).sum() < 12:
            continue
        r = sm.GLM(y, X, family=sm.families.Poisson()).fit()
        prof.append(dict(series=label, break_month=c.strftime("%Y-%m"), deviance=round(float(r.deviance), 1), rate_ratio_after=round(float(np.exp(r.params["step"])), 3)))
        if best is None or r.deviance < best[1]:
            best = (c, r.deviance, float(np.exp(r.params["step"])))
    null = sm.GLM(y, design(d, []), family=sm.families.Poisson()).fit().deviance
    print("   single step chosen by the data: %s (deviance %.0f against %.0f with no step; rate ratio after the step %.2f)" % (best[0].strftime("%B %Y"), best[1], null, best[2]))
    rows.append(dict(series=label, model="one step at the month with the lowest deviance", period="from " + best[0].strftime("%B %Y"), months="", recorded="",
                     rate_ratio=round(best[2], 3), ci_low="", ci_high="", p_value="", months_in_model=len(d), pearson_dispersion=""))
pd.DataFrame(rows).to_csv(os.path.join(D, "its_regression.csv"), index=False, encoding="utf-8-sig")
pf = pd.DataFrame(prof)
pf.to_csv(os.path.join(D, "its_break_profile.csv"), index=False, encoding="utf-8-sig")

fig, axes = plt.subplots(3, 1, figsize=(7.2, 5.6), sharex=True)
for ax, (label, col, start, colour) in zip(axes, SERIES):
    s = pf[pf.series == label].copy()
    s["t"] = pd.to_datetime(s.break_month + "-01")
    s["rel"] = s.deviance / s.deviance.max()
    ax.plot(s.t, s.rel, color=colour, linewidth=2)
    k = s.loc[s.deviance.idxmin()]
    ax.plot([k.t], [k.rel], "o", markersize=7, color=colour, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
    ax.annotate(k.t.strftime("%B %Y"), xy=(k.t, k.rel), xytext=(8, -2), textcoords="offset points", fontsize=8.5, color=INK2, va="center")
    ax.axvline(pd.Timestamp("2023-02-06"), color=MUTED, linewidth=0.9, linestyle=(0, (4, 3)))
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_ylim(0, 1.08)
    ax.set_yticks([0, 0.5, 1])
    ax.text(0.0, 1.04, label[0].upper() + label[1:], transform=ax.transAxes, fontsize=8.5, fontweight="bold", color=INK, va="bottom")
axes[1].set_ylabel("Deviance of a model with one step at the month,\nas a share of the largest deviance")
axes[2].set_xlabel("Month at which the step is placed")
fig.subplots_adjust(left=0.11, right=0.985, top=0.95, bottom=0.085, hspace=0.32)
fig.savefig(FIG, dpi=250)
print("\nwrote its_regression.csv, its_break_profile.csv and %s" % os.path.basename(FIG))
