"""Turkish activity in the Greek record before and after February 2023, by instrument.

Usage: python -I pressure_by_period.py <project_dir>

Reads data/derived_air_sea_monthly.csv (air measures per month, without December 2019, whose table is unusable)
and data/geetha_sea_monthly.csv (territorial-water violations per month). Three periods are compared:
  before   January 2016 to January 2023 (sea: from January 2017, because the sea table changed in 2017)
  lull     February 2023 to December 2024
  return   January 2025 to October 2026
For each instrument the script gives the monthly mean per period, the mean as a percentage of the mean before, and
the recorded count as a percentage of the count expected from the seasonal pattern before February 2023 (for each
calendar month, the average of that month over the years before; the method of analysis/model_air_series.py).
The instruments are ordered by the three properties the study examines: whether the act enters space that both
sides hold to be Greek (legal ambiguity), whether it involves armed or engaged aircraft (escalation), and whether
it is flown by crewed formations, which are seen and reported, or by uncrewed aircraft and vessels (visibility).

Writes data/pressure_by_period.csv.
"""
import csv
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n), encoding="utf-8-sig", newline="")))
air = [dict(ym=(int(r["year"]), int(r["month"])), **{k: float(r[k]) for k in ("viol", "icao", "ovf", "eng", "ac", "form_ac", "armed", "uav")}) for r in rd("derived_air_sea_monthly.csv")]
sea = [dict(ym=(int(r["year"]), int(r["month"])), sea=float(r["territorial_water_violations"])) for r in rd("geetha_sea_monthly.csv") if r["territorial_water_violations"] not in ("", None)]
PERIODS = [("before", (2016, 1), (2023, 1)), ("lull", (2023, 2), (2024, 12)), ("return", (2025, 1), (2026, 10))]
LABEL = dict(before="January 2016 to January 2023", lull="February 2023 to December 2024", **{"return": "January 2025 to October 2026"})
ROWS = [("ovf", "Overflights of Greek territory", "uncontested law; crewed aircraft over land"),
        ("eng", "Engagements with Greek interceptors", "escalation"),
        ("armed", "Armed aircraft", "escalation"),
        ("form_ac", "Aircraft in formations", "crewed fighters; visible"),
        ("viol", "Airspace violations (inside 10 nautical miles)", "contested and uncontested space together"),
        ("icao", "FIR infringements", "contested rule; no entry into national space"),
        ("uav", "Uncrewed aircraft", "no crew at risk"),
        ("sea", "Territorial-water violations", "no published definition; no daily record")]


def expected(series, key, a, b, first=None):
    """Count expected in the months of a period that are on file, from the calendar-month averages before February 2023."""
    base = [r for r in series if (first or (2016, 1)) <= r["ym"] <= (2023, 1)]
    by_month = {m: [r[key] for r in base if r["ym"][1] == m] for m in range(1, 13)}
    avg = {m: sum(v) / len(v) for m, v in by_month.items()}
    months = [r["ym"] for r in series if a <= r["ym"] <= b]
    return sum(avg[m] for _, m in months)


def mean(series, key, a, b, first=None):
    v = [r[key] for r in series if a <= r["ym"] <= b and (first is None or r["ym"] >= first)]
    return sum(v) / len(v), len(v), sum(v)


out = []
for key, label, prop in ROWS:
    series, first = (sea, (2017, 1)) if key == "sea" else (air, None)
    row = dict(measure=label, property=prop)
    base = None
    for name, a, b in PERIODS:
        m, n, tot = mean(series, key, a, b, first)
        base = m if name == "before" else base
        row["%s_monthly_mean" % name] = round(m, 2)
        row["%s_months" % name] = n
        row["%s_total" % name] = int(tot)
        if name != "before":
            row["%s_pct_of_before" % name] = round(100 * m / base, 1) if base else ""
            exp = expected(series, key, a, b, first)
            row["%s_expected_from_seasonal_pattern" % name] = round(exp, 1)
            row["%s_pct_of_expected" % name] = round(100 * tot / exp, 2) if exp else ""
    out.append(row)
    print("%-48s before %8.2f (n=%d) | lull %8.2f (%5.1f%% of mean; %5.1f%% of seasonal expectation %7.1f) | return %8.2f (%5.1f%%; %5.1f%% of %7.1f)" % (
        label, row["before_monthly_mean"], row["before_months"], row["lull_monthly_mean"], row["lull_pct_of_before"], row["lull_pct_of_expected"],
        row["lull_expected_from_seasonal_pattern"], row["return_monthly_mean"], row["return_pct_of_before"], row["return_pct_of_expected"], row["return_expected_from_seasonal_pattern"]))
with open(os.path.join(D, "pressure_by_period.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)

print("\nRates per period:")
for name, a, b in PERIODS:
    tot = {k: mean(air, k, a, b)[2] for k in ("viol", "icao", "ovf", "eng", "ac", "form_ac", "armed", "uav")}
    s = mean(sea, "sea", a, b, (2017, 1))
    sea_same = sum(r["sea"] for r in sea if a <= r["ym"] <= b and r["ym"] >= (2017, 1))
    viol_same = sum(r["viol"] for r in air if max(a, (2017, 1)) <= r["ym"] <= b)
    print("   %-7s %-30s engagements per 100 violations %5.2f | overflights per 100 violations %5.2f | armed share of aircraft %4.1f%% | formation share %4.1f%% | "
          "uncrewed share %4.1f%% | FIR share of air incidents %4.1f%% | sea share of sea plus airspace violations (from 2017) %4.1f%%" % (
              name, LABEL[name], 100 * tot["eng"] / tot["viol"], 100 * tot["ovf"] / tot["viol"], 100 * tot["armed"] / tot["ac"], 100 * tot["form_ac"] / tot["ac"],
              100 * tot["uav"] / tot["ac"], 100 * tot["icao"] / (tot["icao"] + tot["viol"]), 100 * sea_same / (sea_same + viol_same)))
print("\nLast twelve months on file (November 2025 to October 2026):")
for key in ("viol", "ovf", "eng", "armed", "form_ac", "uav", "ac", "icao"):
    print("   %-8s %d" % (key, mean(air, key, (2025, 11), (2026, 10))[2]))
print("   sea      %d" % mean(sea, "sea", (2025, 11), (2026, 10))[2])
print("wrote pressure_by_period.csv")
