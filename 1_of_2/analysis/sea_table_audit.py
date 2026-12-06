"""Audit of the yearly tables of territorial-water violations: unit, layout and wording over time.

Usage: python -I sea_table_audit.py <project_dir>

Reads data/geetha_raw_tables.json, which holds every page of the Hellenic National Defence General Staff as read
on 29 November 2026 (Greek tables from 2009, English tables from 2015). For each yearly table the script records
the layout (number of columns and the heading of the count column), the remark printed under the table on who
committed the violations, whether the twelve monthly values add up to the printed total, and whether the Greek and
English tables agree. It then lists the points at which the layout or the wording changes, and the size of the
step in the count at each.

Writes data/sea_table_audit.csv (one row per year and language) and data/sea_table_changes.csv.
"""
import csv
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
J = json.load(open(os.path.join(D, "geetha_raw_tables.json"), encoding="utf-8"))
PAT = r"sygkentrotikos-pinakas|thalassia-sygk|^/sygkentrotika-stoicheia-20|violations-of-territorial"


def num(s):
    s = s.strip().replace(".", "").replace(",", "")
    return int(s) if s.isdigit() else None


rows = []
for k, p in J.items():
    if not re.search(PAT, k):
        continue
    lang = "English" if "/en/" in k else "Greek"
    tab = max(p["t"], key=len)
    year = int(tab[0][0])
    body = [r for r in tab[1:] if not re.match(r"ΣΥΝΟΛΟ|TOTAL", r[0].strip())]  # the table of the current year stops at the last month published
    months = [num(r[1]) for r in body]
    total = num(tab[-1][1])
    x = re.sub(r"\s+", " ", p["x"])
    fishing = bool(re.search(r"Αλιευτικά|Fishing", x))
    navy = bool(re.search(r"Πολεμικό Ναυτικό|Turkish Navy", x))
    coast = bool(re.search(r"Ακτοφυλακή|Coast Guard", x))
    known = [m for m in months if m is not None]
    rows.append(dict(year=year, language=lang, columns=len(tab[0]), count_column_heading=tab[0][1], months_with_a_value=len(known), sum_of_months=sum(known),
                     printed_total=total, sum_equals_total="yes" if sum(known) == total else "no",
                     remark_names="; ".join(n for n, f in (("navy", navy), ("coast guard", coast), ("fishing vessels", fishing)) if f),
                     page=k, monthly_values=" ".join("-" if m is None else str(m) for m in months)))
rows.sort(key=lambda r: (r["language"], r["year"]))
gr = {r["year"]: r for r in rows if r["language"] == "Greek"}
en = {r["year"]: r for r in rows if r["language"] == "English"}
for r in rows:
    other = (en if r["language"] == "Greek" else gr).get(r["year"])
    r["same_as_other_language"] = "" if other is None else ("yes" if other["monthly_values"] == r["monthly_values"] else "no")
with open(os.path.join(D, "sea_table_audit.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("year | cols | heading | months | total | sum ok | remark names | same as English | year-on-year")
prev = None
changes = []
for y in sorted(gr):
    r = gr[y]
    ratio = (r["printed_total"] / prev["printed_total"]) if prev and r["months_with_a_value"] == 12 else None
    print("%d | %d | %-38s | %2d | %5d | %-3s | %-36s | %-3s | %s" % (y, r["columns"], r["count_column_heading"], r["months_with_a_value"], r["printed_total"], r["sum_equals_total"],
                                                                 r["remark_names"], r["same_as_other_language"], "x%.2f" % ratio if ratio else ""))
    if prev and (r["columns"] != prev["columns"] or r["remark_names"] != prev["remark_names"]):
        what = []
        if r["columns"] != prev["columns"]:
            what.append("layout: %d columns become %d (the remarks column is dropped and the heading is abbreviated)" % (prev["columns"], r["columns"]))
        if r["remark_names"] != prev["remark_names"]:
            what.append("remark: '%s' becomes '%s'" % (prev["remark_names"], r["remark_names"]))
        pm = [int(v) for v in prev["monthly_values"].split() if v != "-"]
        cm = [int(v) for v in r["monthly_values"].split() if v != "-"]
        changes.append(dict(year=y, change="; ".join(what), total_before=prev["printed_total"], total_after=r["printed_total"], months_after=r["months_with_a_value"],
                            ratio_of_totals=round(r["printed_total"] / prev["printed_total"], 2) if r["months_with_a_value"] == 12 else "",
                            last_three_months_before=" ".join(map(str, pm[-3:])), first_three_months_after=" ".join(map(str, cm[:3])),
                            monthly_mean_before=round(sum(pm) / len(pm), 1), monthly_mean_after=round(sum(cm) / len(cm), 1)))
    prev = r
with open(os.path.join(D, "sea_table_changes.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(changes[0].keys()))
    w.writeheader()
    w.writerows(changes)
print()
for c in changes:
    print(c)
print("\nmonthly values, Greek tables 2015 to 2018 and 2023 to 2026:")
for y in (2015, 2016, 2017, 2018, 2023, 2024, 2025, 2026):
    print("  ", y, gr[y]["monthly_values"])
print("Greek and English agree in every year both exist:", all(r["same_as_other_language"] in ("yes", "") for r in rows), "| years with both:", sorted(set(gr) & set(en)))
print("wrote sea_table_audit.csv and sea_table_changes.csv")
