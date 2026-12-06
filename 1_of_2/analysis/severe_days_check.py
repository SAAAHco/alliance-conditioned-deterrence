"""A rule-based Turkish case list, checked against the complete NATO and EU records.

Usage: python -I severe_days_check.py <project_dir>

Instead of incidents picked by hand, take every day since 2016 on which GEETHA recorded ten or more
overflights of Greek territory. For each, list what the complete records hold in the weeks after:
  NATO official texts and news or transcript titles naming Greece, the Aegean or Türkiye (30 days);
  EEAS statements naming both Türkiye and Greece (30 days), if data/eeas_statements_turkiye.csv exists;
  European Council paragraphs naming Türkiye together with Greece, the Aegean or the Eastern Mediterranean (90 days).
Written to data/severe_days_responses.csv.
"""
import csv
import datetime
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n), encoding="utf-8-sig", newline=""))) if os.path.exists(os.path.join(D, n)) else None
days = {}
for r in rd("model_anomaly_days.csv"):
    if r["ranked_by"].startswith("overflights") and float(r["overflights"]) >= 10:
        days[r["date"]] = r
nato_t, nato_n, euco, eeas = rd("nato_official_texts_index.csv"), rd("nato_news_index.csv"), rd("euco_paragraphs_turkiye_russia.csv"), rd("eeas_statements_turkiye.csv")
GT = re.compile(r"greece|greek|hellenic|aegean|t[uü]rk", re.I)
GR = re.compile(r"greece|greek|hellenic|aegean|eastern mediterranean", re.I)
out = []
for d in sorted(days):
    d0 = datetime.date.fromisoformat(d)
    within = lambda s, n: bool(s) and 0 <= (datetime.date.fromisoformat(s) - d0).days <= n
    a = [t for t in nato_t if within(t["date"], 30) and GT.search(t["title"])]
    b = [t for t in nato_n if within(t["date"], 30) and GT.search(t["title"])]
    c = [p for p in euco if within(p["date"], 90) and p["names_turkiye"] == "1" and (p["greece"] == "1" or p["aegean_eastmed"] == "1")]
    e = [s for s in eeas if within(s["date"], 30) and s["mentions_turkiye"] == "1" and s["mentions_greece"] == "1"] if eeas else None
    r = days[d]
    out.append(dict(date=d, overflights=int(float(r["overflights"])), airspace_violations=int(float(r["airspace_violations"])), armed_aircraft=int(float(r["armed_aircraft"])),
                    engagements=int(float(r["engagements"])), nato_official_texts_30d=len(a), nato_news_titles_30d=len(b),
                    nato_titles_naming_greece_30d=sum(1 for t in a + b if GR.search(t["title"])),
                    nato_titles="; ".join(t["date"] + " " + t["title"][:70] for t in a + b),
                    eeas_statements_30d="" if e is None else len(e), eeas_with_airspace_30d="" if e is None else sum(int(s["mentions_airspace"]) for s in e),
                    eeas_titles="" if e is None else "; ".join(s["date"] + " " + s["title"][:70] for s in e),
                    european_council_paragraphs_90d=len(c), european_council_first="; ".join(sorted({p["date"] + " " + p["document"] for p in c}))[:160]))
with open(os.path.join(D, "severe_days_responses.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
n = len(out)
print("days with ten or more overflights since 2016:", n, "| years:", sorted({o["date"][:4] for o in out}))
print("  followed within 30 days by a NATO official text naming Greece or Türkiye:", sum(1 for o in out if o["nato_official_texts_30d"]))
print("  followed within 30 days by a NATO news or transcript title naming Greece or Türkiye:", sum(1 for o in out if o["nato_news_titles_30d"]),
      "| naming Greece, the Aegean or the Eastern Mediterranean:", sum(1 for o in out if o["nato_titles_naming_greece_30d"]))
if eeas:
    print("  followed within 30 days by an EEAS statement naming Türkiye and Greece:", sum(1 for o in out if o["eeas_statements_30d"]),
          "| one that mentions airspace or overflights:", sum(1 for o in out if o["eeas_with_airspace_30d"]))
print("  followed within 90 days by a European Council paragraph on Türkiye and Greece or the Aegean:", sum(1 for o in out if o["european_council_paragraphs_90d"]))
for o in out:
    print("   %s overflights %2d | NATO %d/%d | EEAS %s | European Council %d %s %s" % (o["date"], o["overflights"], o["nato_official_texts_30d"], o["nato_news_titles_30d"],
                                                                                     o["eeas_statements_30d"], o["european_council_paragraphs_90d"], o["european_council_first"][:60],
                                                                                     ("| " + o["nato_titles"][:90]) if o["nato_titles"] else ""))
