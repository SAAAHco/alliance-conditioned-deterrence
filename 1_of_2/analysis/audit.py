import collections
import json
import re
import sys
import unicodedata

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]
raw = json.load(open(D + "/geetha_raw_tables.json", encoding="utf-8"))


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


# ---- 1. Greek definitions page: does it define a sea violation, overflight, engagement, innocent passage?
el = raw["/enimerosi/paravaseis-paraviaseis/epexigiseis-oron/"]["x"]
p = plain(el)
for stem, label in (("αβλαβ", "innocent passage"), ("υπερπτησ", "overflight"), ("εμπλοκ", "engagement"),
                    ("παραβιαση χωρικων", "violation of territorial waters"), ("παραβιασεις χωρικων", "violations of territorial waters (pl.)"),
                    ("σχηματισμ", "formation"), ("οπλισμεν", "armed")):
    idx = [m.start() for m in re.finditer(stem, p)]
    print("GR definitions page | %-40s | hits %d" % (label, len(idx)), "|", p[idx[-1] - 60: idx[-1] + 120].replace("\n", " ") if idx else "")

# ---- 2. sea pages: remark text and header variants by year
var, hdr = collections.defaultdict(list), collections.defaultdict(list)
for path, v in raw.items():
    if not isinstance(v, dict) or "ana-imera" in path or "daily-incidents" in path:
        continue
    if not re.search(r"territorial-waters|chorikon-ydaton|sygkentrotika-stoicheia", path):
        continue
    lang = "en" if path.startswith("/en/") else "el"
    y = re.search(r"(20\d\d)", v.get("h", ""))
    y = y.group(1) if y else "?"
    parts = [s.strip() for s in v.get("x", "").split(" | ")]
    rem = " | ".join(parts[2:])  # drop title and posting date
    rem = re.sub(r"20\d\d", "YYYY", rem)
    var[(lang, rem)].append(y)
    t = [r for tt in v.get("t", []) for r in tt]
    hdr[(lang, " ; ".join(re.sub(r"20\d\d", "YYYY", c) for c in t[0]) if t else "")].append(y)
print("SEA REMARK VARIANTS")
for (lang, rem), ys in sorted(var.items(), key=lambda kv: (kv[0][0], min(kv[1]))):
    print(" ", lang, sorted(ys)[0] + "-" + sorted(ys)[-1], "n=%d" % len(ys), "|", rem[:520])
print("SEA HEADER VARIANTS")
for (lang, h), ys in sorted(hdr.items(), key=lambda kv: (kv[0][0], min(kv[1]))):
    print(" ", lang, sorted(ys)[0] + "-" + sorted(ys)[-1], "n=%d" % len(ys), "|", h[:160])

# ---- 3. sea monthly series
sea = pd.read_csv(D + "/geetha_sea_monthly_all.csv", encoding="utf-8-sig")
sea = sea[(sea.language == "el") & (sea.month != "TOTAL")].copy()
sea["month"] = sea.month.astype(int)
sea["v"] = pd.to_numeric(sea.territorial_water_violations, errors="coerce")
sea = sea.sort_values(["year", "month"]).reset_index(drop=True)
s = sea.dropna(subset=["v"]).reset_index(drop=True)
x = np.log1p(s.v.values)
n = len(x)
cs, cs2 = np.concatenate([[0], np.cumsum(x)]), np.concatenate([[0], np.cumsum(x * x)])


def sse(i, j):  # segment [i, j)
    m = j - i
    return cs2[j] - cs2[i] - (cs[j] - cs[i]) ** 2 / m


MIN = 12
for k in (1, 2, 3, 4):
    best = {(0, j): (sse(0, j), []) for j in range(MIN, n + 1)}
    for b in range(1, k + 1):
        for j in range((b + 1) * MIN, n + 1):
            cand = [(best[(b - 1, i)][0] + sse(i, j), best[(b - 1, i)][1] + [i]) for i in range(b * MIN, j - MIN + 1)
                    if (b - 1, i) in best]
            best[(b, j)] = min(cand)
    tot, br = best[(k, n)]
    segs = [0] + br + [n]
    desc = []
    for a, b_ in zip(segs[:-1], segs[1:]):
        desc.append("%d-%02d..%d-%02d mean %.0f" % (s.year[a], s.month[a], s.year[b_ - 1], s.month[b_ - 1], s.v[a:b_].mean()))
    print("SEA BREAKS k=%d SSE %.1f (no-break SSE %.1f):" % (k, tot, sse(0, n)), " | ".join(desc))
ann = sea.groupby("year").v.sum()
print("SEA ANNUAL:", " ".join("%d:%d" % (y, v) for y, v in ann.items()))
print("SEA YoY ratio:", " ".join("%d:%.2f" % (y, ann[y] / ann[y - 1]) for y in ann.index if y - 1 in ann.index and ann[y - 1] > 0))
print("SEA Dec-to-Jan step (Jan / previous Dec):", " ".join(
    "%d:%.1f" % (y, sea[(sea.year == y) & (sea.month == 1)].v.iloc[0] / sea[(sea.year == y - 1) & (sea.month == 12)].v.iloc[0])
    for y in range(2011, 2027)))
for lab, a, b in (("2010-2016", 2010, 2016), ("2017-2024", 2017, 2024), ("2025-2026", 2025, 2026)):
    g = sea[(sea.year >= a) & (sea.year <= b) & ~((sea.year == 2026) & (sea.month > 10))]
    sh = g.groupby("month").v.mean()
    print("SEA mean by calendar month", lab, ":", " ".join("%d:%.0f" % (m, v) for m, v in sh.items()))

# ---- 4. air: chosen page per month, then daily rows
allm = pd.read_csv(D + "/geetha_air_monthly_all.csv", encoding="utf-8-sig")
chosen = set(zip(allm.language, allm.year, allm.month, allm.page_path))
dly = pd.read_csv(D + "/geetha_air_daily.csv", encoding="utf-8-sig", dtype=str).fillna("")
for c in ["year", "month", "formations", "aircraft_in_formations", "armed_aircraft", "single_aircraft", "single_atr72",
          "single_cn235", "single_uav", "single_helicopters", "total_aircraft", "icao_infringements",
          "airspace_violations", "engagements", "overflights"]:
    dly[c] = pd.to_numeric(dly[c], errors="coerce").fillna(0).astype(int)
keep = [(l, y, m, pth) in chosen for l, y, m, pth in zip(dly.language, dly.year, dly.month, dly.page_path)]
dly = dly[keep]
d = dly[((dly.language == "el") & (dly.year >= 2016)) | ((dly.language == "en") & (dly.year == 2015))]
d = d[~((d.year == 2019) & (d.month == 12))]
d = d[~((d.year == 2026) & (d.month == 11))].copy()
g = d.groupby("year").agg(rows=("airspace_violations", "size"), viol=("airspace_violations", "sum"),
                          icao=("icao_infringements", "sum"), ovf=("overflights", "sum"), eng=("engagements", "sum"),
                          ac=("total_aircraft", "sum"), form_ac=("aircraft_in_formations", "sum"),
                          armed=("armed_aircraft", "sum"), uav=("single_uav", "sum"), atr=("single_atr72", "sum"),
                          cn=("single_cn235", "sum"), helo=("single_helicopters", "sum"))
g["viol_days"] = d[d.airspace_violations > 0].groupby("year").size()
g["ovf_days"] = d[d.overflights > 0].groupby("year").size()
g["eng_days"] = d[d.engagements > 0].groupby("year").size()
g = g.fillna(0).astype(int)
print("AIR BY YEAR (2015 = Apr-Dec English tables; 2019 = Jan-Nov; 2026 = Jan-Oct)")
print("year rows viol icao ovf eng ac form_ac armed uav atr cn helo viol_days ovf_days eng_days | ovf/viol% viol/ac icao/ac armed/form_ac% uav/ac%")
for y, r in g.iterrows():
    print(y, r.rows, r.viol, r.icao, r.ovf, r.eng, r.ac, r.form_ac, r.armed, r.uav, r.atr, r.cn, r.helo, r.viol_days,
          r.ovf_days, r.eng_days, "| %.1f %.2f %.2f %.0f %.0f" % (
              100 * r.ovf / max(r.viol, 1), r.viol / max(r.ac, 1), r.icao / max(r.ac, 1),
              100 * r.armed / max(r.form_ac, 1), 100 * r.uav / max(r.ac, 1)))

# ---- 5. phases (monthly means) and air-sea co-movement
m = d.groupby(["year", "month"]).agg(viol=("airspace_violations", "sum"), icao=("icao_infringements", "sum"),
                                     ovf=("overflights", "sum"), eng=("engagements", "sum"),
                                     ac=("total_aircraft", "sum"), form_ac=("aircraft_in_formations", "sum"),
                                     armed=("armed_aircraft", "sum"), uav=("single_uav", "sum"),
                                     patrol=("single_cn235", "sum")).reset_index()
m["patrol"] = m.patrol + d.groupby(["year", "month"]).single_atr72.sum().values
m = m.merge(sea[["year", "month", "v"]].rename(columns={"v": "sea"}), on=["year", "month"], how="left")
m["t"] = m.year * 12 + m.month
PH = [("P1 2016-01..2019-11 baseline", 2016 * 12 + 1, 2019 * 12 + 11), ("P2 2020-01..2023-01 escalation", 2020 * 12 + 1, 2023 * 12 + 1),
      ("P3 2023-02..2024-12 detente", 2023 * 12 + 2, 2024 * 12 + 12), ("P4 2025-01..2026-10 return", 2025 * 12 + 1, 2026 * 12 + 10)]
print("PHASE MONTHLY MEANS: months | viol icao ovf eng aircraft formation_ac armed uav patrol(ATR+CN) sea | sea/(sea+viol)")
for lab, a, b in PH:
    q = m[(m.t >= a) & (m.t <= b)]
    print(" ", lab, len(q), "| %.0f %.0f %.1f %.1f %.0f %.0f %.1f %.1f %.1f %.0f | %.2f" % (
        q.viol.mean(), q.icao.mean(), q.ovf.mean(), q.eng.mean(), q.ac.mean(), q.form_ac.mean(), q.armed.mean(),
        q.uav.mean(), q.patrol.mean(), q.sea.mean(), q.sea.sum() / (q.sea.sum() + q.viol.sum())))
print("AIR-SEA CO-MOVEMENT (monthly): n | Pearson log levels | Spearman | Pearson of month-to-month log changes")
for lab, a, b in PH + [("2016-01..2023-01 all pre-earthquake", 2016 * 12 + 1, 2023 * 12 + 1), ("2023-02..2026-10 all post-earthquake", 2023 * 12 + 2, 2026 * 12 + 10)]:
    q = m[(m.t >= a) & (m.t <= b)].dropna(subset=["sea"])
    la, ls = np.log1p(q.viol), np.log1p(q.sea)
    print("  %-38s %3d | %.2f | %.2f | %.2f" % (lab, len(q), la.corr(ls), q.viol.corr(q.sea, method="spearman"), la.diff().corr(ls.diff())))
    li = np.log1p(q.icao)
    print("  %-38s     FIR infringements vs sea: %.2f | FIR vs air violations: %.2f" % ("", li.corr(ls), li.corr(la)))
print("SEA SHARE of (sea + air violations) by year:", " ".join(
    "%d:%.2f" % (y, q.sea.sum() / (q.sea.sum() + q.viol.sum())) for y, q in m.groupby("year")))

# ---- 5b. save the derived tables
g2 = g.rename(columns={"rows": "days_listed", "viol": "airspace_violations", "icao": "fir_infringements",
                       "ovf": "overflights", "eng": "engagements", "ac": "aircraft", "form_ac": "aircraft_in_formations",
                       "armed": "armed_aircraft", "uav": "uav", "atr": "atr72", "cn": "cn235", "helo": "helicopters",
                       "viol_days": "days_with_violation", "ovf_days": "days_with_overflight",
                       "eng_days": "days_with_engagement"}).copy()
g2.insert(0, "coverage", ["Apr-Dec, English tables" if y == 2015 else "Jan-Nov" if y == 2019 else "Jan-Oct" if y == 2026
                          else "full year" for y in g2.index])
g2["overflights_pct_of_violations"] = (100 * g.ovf / g.viol.clip(lower=1)).round(1)
g2["fir_pct_of_air_incidents"] = (100 * g.icao / (g.icao + g.viol)).round(0)
g2["formation_pct_of_aircraft"] = (100 * g.form_ac / g.ac).round(0)
g2["uav_pct_of_aircraft"] = (100 * g.uav / g.ac).round(0)
g2["violations_per_aircraft"] = (g.viol / g.ac).round(2)
g2["sea_violations_same_months"] = m.groupby("year").sea.sum().astype(int)
g2["sea_violations_full_table"] = ann.reindex(g2.index).astype(int)
g2.to_csv(D + "/derived_air_by_year.csv", encoding="utf-8")
rows = []
for lab, a, b in PH:
    q = m[(m.t >= a) & (m.t <= b)]
    rows.append(dict(phase=lab, months=len(q), airspace_violations=round(q.viol.mean(), 1), fir_infringements=round(q.icao.mean(), 1),
                     overflights=round(q.ovf.mean(), 2), engagements=round(q.eng.mean(), 2), aircraft=round(q.ac.mean(), 1),
                     aircraft_in_formations=round(q.form_ac.mean(), 1), armed_aircraft=round(q.armed.mean(), 1),
                     uav=round(q.uav.mean(), 1), patrol_aircraft_atr72_cn235=round(q.patrol.mean(), 1),
                     sea_violations=round(q.sea.mean(), 1), sea_share_of_sea_plus_air=round(q.sea.sum() / (q.sea.sum() + q.viol.sum()), 2)))
pd.DataFrame(rows).to_csv(D + "/derived_phase_monthly_means.csv", index=False, encoding="utf-8")
m.drop(columns=["t"]).to_csv(D + "/derived_air_sea_monthly.csv", index=False, encoding="utf-8")
print("FIR % of air incidents by year:", " ".join("%d:%d" % (y, v) for y, v in g2.fir_pct_of_air_incidents.items()))
print("formation % of aircraft:", " ".join("%d:%d" % (y, v) for y, v in g2.formation_pct_of_aircraft.items()))
print("saved derived_air_by_year.csv, derived_phase_monthly_means.csv, derived_air_sea_monthly.csv")

# ---- 6. incident candidates from the daily rows
top = d.sort_values("overflights", ascending=False).head(8)
print("TOP OVERFLIGHT DAYS:", "; ".join("%s ovf %d viol %d armed %d eng %d" % (r.date_iso, r.overflights, r.airspace_violations, r.armed_aircraft, r.engagements) for r in top.itertuples()))
e = d[(d.year >= 2025) & (d.engagements > 0)]
print("ENGAGEMENT DAYS 2025-26:", "; ".join("%s eng %d viol %d form_ac %d armed %d uav %d" % (r.date_iso, r.engagements, r.airspace_violations, r.aircraft_in_formations, r.armed_aircraft, r.single_uav) for r in e.itertuples()))
o = d[(d.year >= 2025) & (d.overflights > 0)]
print("OVERFLIGHT DAYS 2025-26:", "; ".join("%s ovf %s viol %d area %s" % (r.date_iso, r.overflights_as_printed or r.overflights, r.airspace_violations, r.area) for r in o.itertuples()))
nov = dly[(dly.language == "el") & (dly.year == 2026) & (dly.month == 11)]
print("NOV 2026 (days listed %d): viol %d icao %d eng %d ovf %d ac %d uav %d armed %d" % (len(nov), nov.airspace_violations.sum(), nov.icao_infringements.sum(), nov.engagements.sum(), nov.overflights.sum(), nov.total_aircraft.sum(), nov.single_uav.sum(), nov.armed_aircraft.sum()))
