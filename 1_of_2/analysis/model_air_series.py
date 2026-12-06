"""Forecasting, break and anomaly models on GEETHA's daily air record and monthly sea record.

Usage: python -I model_air_series.py <project_dir>

Four pieces, each written to data/:
1. model_backtest_weekly.csv and model_backtest_summary.csv
   Weekly airspace violations forecast one and four weeks ahead, tested the honest way: at each week
   the models see only earlier weeks. A gradient-boosting model with lagged counts and season is set
   against two simple rules (last value; mean of the last eight weeks). Errors are reported by period.
2. model_changepoints.csv
   Dates at which the monthly level shifts, chosen by the data (least-squares segmentation of log counts),
   for airspace violations, FIR infringements and territorial-water violations.
3. model_counterfactual.csv
   What the months after the February 2023 earthquakes would have recorded had the earlier seasonal
   pattern continued, against what was recorded. Two baselines are shown because the answer depends on
   whether the 2022 peak counts as normal. This is accounting, not proof of cause.
4. model_anomaly_days.csv and model_forecast_next.csv
   Days ranked by how far they exceed what the recent past and the calendar predict (negative binomial
   model), and by overflights; and a forecast for the four weeks after the last full week on record.

The series is Greek-recorded activity under Greek definitions. A model can learn its calendar and its
persistence. It cannot foresee a political break such as February 2023, and the tests below show that.
"""
import os
import sys
import warnings

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")  # keeps a harmless core-count warning out of the output

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.ensemble import HistGradientBoostingRegressor

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
rng = np.random.default_rng(20261130)

# ------------------------------------------------------------------ daily series, 2016 onward, Greek pages
allm = pd.read_csv(D + "/geetha_air_monthly_all.csv", encoding="utf-8-sig")
chosen = set(zip(allm.language, allm.year, allm.month, allm.page_path))
raw = pd.read_csv(D + "/geetha_air_daily.csv", encoding="utf-8-sig", dtype=str).fillna("")
NUM = ["formations", "aircraft_in_formations", "armed_aircraft", "single_uav", "total_aircraft", "icao_infringements",
       "airspace_violations", "engagements", "overflights"]
for c in ["year", "month"] + NUM:
    raw[c] = pd.to_numeric(raw[c], errors="coerce").fillna(0).astype(int)
raw = raw[[(l, y, m, p) in chosen for l, y, m, p in zip(raw.language, raw.year, raw.month, raw.page_path)]]
raw = raw[(raw.language == "el") & (raw.year >= 2016) & ~((raw.year == 2019) & (raw.month == 12))]
raw["date"] = pd.to_datetime(raw.date_iso, errors="coerce")
ok = raw.dropna(subset=["date"])
ok = ok[(ok.date.dt.year == ok.year) & (ok.date.dt.month == ok.month)]
print("day rows used: %d of %d (the rest carry an unreadable or out-of-month date)" % (len(ok), len(raw)))
daily = ok.groupby("date")[NUM].sum()
idx = pd.date_range("2016-01-01", daily.index.max(), freq="D")
daily = daily.reindex(idx)
gap = (daily.index >= "2019-12-01") & (daily.index <= "2019-12-31")
listed = daily.airspace_violations.notna()
daily = daily.fillna(0)
daily[gap] = np.nan  # December 2019 is missing on both GEETHA sites
print("days from %s to %s: %d; listed in a table: %d; absent days set to zero: %d; December 2019 left empty"
      % (idx[0].date(), idx[-1].date(), len(idx), int(listed.sum()), int((~listed & ~gap).sum())))
EQ = pd.Timestamp("2023-02-06")


def period(d):
    return "2018 to Jan 2023" if d < pd.Timestamp("2023-02-01") else ("Feb 2023 to 2024" if d < pd.Timestamp("2025-01-01") else "2025 to 2026")


# ------------------------------------------------------------------ 1. weekly backtest
wk = daily.airspace_violations.resample("W-SUN").sum(min_count=7).dropna()
wk = wk[wk.index <= daily.index.max()]
y = wk.values.astype(float)
t = wk.index
woy = t.isocalendar().week.values.astype(float)


def feats(i, h):
    """Features for forecasting week i from information up to week i - h."""
    j = i - h
    past = y[: j + 1]
    return [past[-1], past[-2], past[-3], past[-4], past[-8:].mean(), past[-4:].mean(), past[-12:].mean(), past[-26:].mean(),
            past[-4:].std(), np.sin(2 * np.pi * woy[i] / 52.2), np.cos(2 * np.pi * woy[i] / 52.2)]


rows = []
start = int(np.searchsorted(t, pd.Timestamp("2018-01-01")))
for h in (1, 4):
    model, fitted_at = None, -99
    for i in range(start, len(y)):
        j = i - h
        if j < 30:
            continue
        if i - fitted_at >= 4:  # refit every four weeks on everything known at the origin
            tr = [k for k in range(30 + h, j + 1)]
            X = np.array([feats(k, h) for k in tr])
            model = HistGradientBoostingRegressor(loss="poisson", max_depth=3, max_iter=150, learning_rate=0.06, random_state=1).fit(X, y[tr])
            fitted_at = i
        rows.append(dict(week_ending=t[i].date().isoformat(), horizon_weeks=h, period=period(t[i]), actual=y[i], last_value=y[j],
                         mean_8_weeks=round(y[max(0, j - 7): j + 1].mean(), 1), boosted_model=round(float(model.predict(np.array([feats(i, h)]))[0]), 1)))
bt = pd.DataFrame(rows)
bt.to_csv(D + "/model_backtest_weekly.csv", index=False, encoding="utf-8-sig")
summ = []
for (h, per), g in bt.groupby(["horizon_weeks", "period"], sort=False):
    base = (g.actual - g.last_value).abs().mean()
    for name in ("last_value", "mean_8_weeks", "boosted_model"):
        mae = (g.actual - g[name]).abs().mean()
        summ.append(dict(horizon_weeks=h, period=per, weeks=len(g), mean_weekly_violations=round(g.actual.mean(), 1), model=name,
                         mean_abs_error=round(mae, 1), error_relative_to_last_value=round(mae / base, 2) if base else ""))
summ = pd.DataFrame(summ)
summ.to_csv(D + "/model_backtest_summary.csv", index=False, encoding="utf-8-sig")
print("\n1. WEEKLY BACKTEST (error relative to the last-value rule; below 1 is better)")
print(summ.pivot_table(index=["horizon_weeks", "period", "weeks", "mean_weekly_violations"], columns="model", values="error_relative_to_last_value").to_string())
brk = bt[(bt.horizon_weeks == 4) & (bt.week_ending >= "2023-02-06") & (bt.week_ending <= "2023-04-30")]
print("four-week-ahead forecasts for the 12 weeks after the earthquakes: actual mean %.0f, boosted model %.0f, last value %.0f"
      % (brk.actual.mean(), brk.boosted_model.mean(), brk.last_value.mean()))

# ------------------------------------------------------------------ 2. changepoints chosen by the data
mon = daily.resample("MS").sum(min_count=20)
mon = mon[mon.index <= "2026-10-31"]
sea = pd.read_csv(D + "/geetha_sea_monthly_all.csv", encoding="utf-8-sig")
sea = sea[(sea.language == "el") & (sea.month != "TOTAL")].copy()
sea["date"] = pd.to_datetime(dict(year=sea.year, month=sea.month.astype(int), day=1))
sea["v"] = pd.to_numeric(sea.territorial_water_violations, errors="coerce")
sea = sea.set_index("date").v.dropna()
sea17 = sea[(sea.index >= "2017-01-01") & (sea.index <= "2026-10-31")]


def segment(series, k, minlen=6):
    s = series.dropna()
    x = np.log1p(s.values)
    n = len(x)
    c1, c2 = np.concatenate([[0], np.cumsum(x)]), np.concatenate([[0], np.cumsum(x * x)])
    sse = lambda a, b: c2[b] - c2[a] - (c1[b] - c1[a]) ** 2 / (b - a)
    best = {(0, j): (sse(0, j), []) for j in range(minlen, n + 1)}
    for b in range(1, k + 1):
        for j in range((b + 1) * minlen, n + 1):
            cand = [(best[(b - 1, i)][0] + sse(i, j), best[(b - 1, i)][1] + [i]) for i in range(b * minlen, j - minlen + 1) if (b - 1, i) in best]
            best[(b, j)] = min(cand)
    tot, br = best[(k, n)]
    cuts = [0] + br + [n]
    return 1 - tot / sse(0, n), [(s.index[a].strftime("%Y-%m"), s.index[b - 1].strftime("%Y-%m"), round(float(s.values[a:b].mean()), 1)) for a, b in zip(cuts[:-1], cuts[1:])]


cp = []
print("\n2. LEVEL SHIFTS CHOSEN BY THE DATA (monthly series, three shifts allowed)")
for name, series in (("airspace violations", mon.airspace_violations), ("FIR infringements", mon.icao_infringements), ("territorial-water violations, from 2017", sea17)):
    for k in (1, 2, 3):
        r2, segs = segment(series, k)
        for a, b, m in segs:
            cp.append(dict(series=name, shifts_allowed=k, variance_explained=round(r2, 3), segment_start=a, segment_end=b, monthly_mean=m))
        if k == 3:
            print("  %-42s %s  (explains %.0f%%)" % (name, " | ".join("%s to %s: %s" % s for s in segs), 100 * r2))
pd.DataFrame(cp).to_csv(D + "/model_changepoints.csv", index=False, encoding="utf-8-sig")

# ------------------------------------------------------------------ 3. counterfactual after February 2023
post = mon[(mon.index >= "2023-02-01")].airspace_violations
cf = []


def expected(pre, months, label, series_name, actual):
    prof = pre.groupby(pre.index.month).mean()
    exp = sum(prof[m.month] for m in months)
    years = sorted(set(pre.index.year))
    sims = []
    for _ in range(4000):  # resample whole pre-period years to show how much the baseline itself varies
        pick = rng.choice(years, size=len(years), replace=True)
        boot = pd.concat([pre[pre.index.year == yv] for yv in pick])
        pb = boot.groupby(boot.index.month).mean().reindex(range(1, 13)).fillna(prof)
        sims.append(sum(pb[m.month] for m in months))
    lo, hi = np.percentile(sims, [5, 95])
    cf.append(dict(series=series_name, baseline=label, months=len(months), expected=round(exp), expected_low=round(lo), expected_high=round(hi),
                   recorded=round(actual), recorded_as_pct_of_expected=round(100 * actual / exp, 1), fewer_than_expected=round(exp - actual)))


pre_all = mon[(mon.index >= "2016-01-01") & (mon.index < "2023-02-01")].airspace_violations.dropna()
expected(pre_all, post.index, "seasonal pattern of 2016 to January 2023", "airspace violations", post.sum())
expected(pre_all[pre_all.index < "2022-01-01"], post.index, "seasonal pattern of 2016 to 2021, leaving out the 2022 peak", "airspace violations", post.sum())
fpre = mon[(mon.index >= "2016-01-01") & (mon.index < "2023-02-01")].icao_infringements.dropna()
fpost = mon[mon.index >= "2023-02-01"].icao_infringements
expected(fpre, fpost.index, "seasonal pattern of 2016 to January 2023", "FIR infringements", fpost.sum())
spre, spost = sea17[sea17.index < "2023-02-01"], sea17[sea17.index >= "2023-02-01"]
expected(spre, spost.index, "seasonal pattern of 2017 to January 2023", "territorial-water violations", spost.sum())
for a, b, lab in (("2023-02-01", "2024-12-31", "February 2023 to December 2024"), ("2025-01-01", "2026-10-31", "January 2025 to October 2026")):
    sub = post[(post.index >= a) & (post.index <= b)]
    expected(pre_all, sub.index, "seasonal pattern of 2016 to January 2023; " + lab, "airspace violations", sub.sum())
    ssub = spost[(spost.index >= a) & (spost.index <= b)]
    expected(spre, ssub.index, "seasonal pattern of 2017 to January 2023; " + lab, "territorial-water violations", ssub.sum())
cf = pd.DataFrame(cf)
cf.to_csv(D + "/model_counterfactual.csv", index=False, encoding="utf-8-sig")
print("\n3. EXPECTED AGAINST RECORDED AFTER FEBRUARY 2023 (to October 2026)")
print(cf.to_string(index=False))

# ------------------------------------------------------------------ 4. anomaly days and next four weeks
dd = daily.dropna(subset=["airspace_violations"]).copy()
v = dd.airspace_violations
dd["level28"] = np.log1p(v.shift(1).rolling(28, min_periods=14).mean())
dd["yesterday"] = np.log1p(v.shift(1))
dd = dd.dropna(subset=["level28", "yesterday"])
X = pd.concat([dd[["level28", "yesterday"]], pd.get_dummies(dd.index.dayofweek, prefix="wd", drop_first=True, dtype=float).set_index(dd.index),
               pd.get_dummies(dd.index.month, prefix="m", drop_first=True, dtype=float).set_index(dd.index)], axis=1)
X = sm.add_constant(X)
nb = sm.NegativeBinomial(dd.airspace_violations.astype(float), X).fit(disp=0, maxiter=200)
mu = nb.predict(X)
alpha = nb.params["alpha"]
size = 1 / alpha
dd["expected"] = mu
dd["tail_probability"] = stats.nbinom.sf(dd.airspace_violations - 1, size, size / (size + mu))
wd = [nb.params.get("wd_%d" % k, 0.0) for k in range(1, 7)]
print("\n4. DAILY MODEL: weekend effect %.0f%% of a Monday on Saturday, %.0f%% on Sunday; dispersion %.2f"
      % (100 * np.exp(wd[4]), 100 * np.exp(wd[5]), alpha))
coded = {"2022-04-27": "T01", "2026-09-18": "T03", "2026-11-17": "T02"}
out = dd.assign(date=dd.index.strftime("%Y-%m-%d"))
cols = ["date", "airspace_violations", "expected", "tail_probability", "overflights", "armed_aircraft", "engagements", "total_aircraft", "single_uav", "icao_infringements"]
a1 = out.sort_values("tail_probability").head(40)[cols].assign(ranked_by="surprise given the previous 28 days and the calendar")
a2 = out.sort_values(["overflights", "airspace_violations"], ascending=False).head(40)[cols].assign(ranked_by="overflights of Greek territory")
an = pd.concat([a1, a2])
an["expected"] = an.expected.round(1)
an["tail_probability"] = an.tail_probability.map(lambda p: "%.2e" % p)
an["coded_incident"] = an.date.map(coded).fillna("")
an.to_csv(D + "/model_anomaly_days.csv", index=False, encoding="utf-8-sig")
print("top ten days by overflights:")
print(a2.head(10)[["date", "overflights", "airspace_violations", "armed_aircraft", "engagements"]].to_string(index=False))
print("top ten days by surprise:")
print(a1.head(10)[["date", "airspace_violations", "expected", "overflights", "engagements"]].round(1).to_string(index=False))
ov = out[out.overflights > 0]
print("days with at least one overflight since 2016: %d; with ten or more: %d; with twenty or more: %d"
      % (len(ov), int((ov.overflights >= 10).sum()), int((ov.overflights >= 20).sum())))

# forecast for the four weeks after the last full week, with a range taken from past errors in the current period
h = 4
i_last = len(y) - 1
tr = list(range(30 + h, i_last + 1))
model = HistGradientBoostingRegressor(loss="poisson", max_depth=3, max_iter=150, learning_rate=0.06, random_state=1).fit(np.array([feats(k, h) for k in tr]), y[tr])
past = y
f = [past[-1], past[-2], past[-3], past[-4], past[-8:].mean(), past[-4:].mean(), past[-12:].mean(), past[-26:].mean(), past[-4:].std()]
nxt = []
cur = bt[(bt.horizon_weeks == 4) & (bt.period == "2025 to 2026")]
ratio = ((cur.actual + 1) / (cur.boosted_model + 1)).quantile([0.1, 0.5, 0.9]).values
for step in range(1, 5):
    wk_end = t[-1] + pd.Timedelta(weeks=step)
    w = float(wk_end.isocalendar().week)
    p = float(model.predict(np.array([f + [np.sin(2 * np.pi * w / 52.2), np.cos(2 * np.pi * w / 52.2)]]))[0])
    nxt.append(dict(week_ending=wk_end.date().isoformat(), forecast_airspace_violations=round(p, 1), low_10pct=round(max(0, (p + 1) * ratio[0] - 1), 1),
                    high_90pct=round((p + 1) * ratio[2] - 1, 1), basis="boosted model trained to %s; range from its four-week errors in 2025 to 2026" % t[-1].date()))
pd.DataFrame(nxt).to_csv(D + "/model_forecast_next.csv", index=False, encoding="utf-8-sig")
print("\nlast full week on record ends %s with %d violations; mean of the last eight weeks %.1f" % (t[-1].date(), y[-1], y[-8:].mean()))
print(pd.DataFrame(nxt)[["week_ending", "forecast_airspace_violations", "low_10pct", "high_90pct"]].to_string(index=False))
