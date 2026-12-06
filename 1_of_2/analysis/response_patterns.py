"""What the coded responses said, by the side of the actor: attribution, labeling, frames, speed and level.

Usage: python -I response_patterns.py <project_dir>

Reads the incident table (data/incidents.csv), the responses as coded by code_responses.py
(data/responses_coded.csv) and data/conditions_table.csv.
A response is on the allied side when the actor of its incident is a NATO ally of the target (the Turkish cases
and the radar lock that Turkey alleged against Greece) and on the outside side otherwise. Only rows that are
statements about the act and that count in the summary are used. Proportions are compared with two-sided Fisher
exact tests. The matched incidents were chosen purposively, so the tests describe this set and nothing wider.

Writes data/response_patterns.csv (shares per group and feature) and data/response_speed.csv (days from a
single-date incident to the first statement of each kind).
"""
import collections
import csv
import os
import statistics
import sys

from scipy.stats import fisher_exact, mannwhitneyu

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n), encoding="utf-8-sig", newline="")))
inc = {r["incident_id"]: r for r in rd("incidents.csv")}
resp = [dict(r, security_defense="yes" if r["security_wording"] in ("collective defence", "both kinds") else "no") for r in rd("responses_coded.csv")]
FEATURES = [("names_actor", "names the actor"), ("calls_it_a_violation", "calls the act a violation or condemns it"), ("frame_security", "security frame"),
            ("security_defense", "terms of collective defence"), ("frame_law", "legal frame"), ("frame_bilateral", "bilateral frame")]


def side(r):
    s = {("ally" if inc[i.strip()]["actor_relation"].startswith("NATO ally") else "outside") for i in r["incident_id"].split(";")}
    assert len(s) == 1, r["response_id"]
    return s.pop()


rows = [dict(r, side=side(r)) for r in resp if r["counts_in_summary"] == "yes"]
st = [r for r in rows if r["statement_about_the_act"] == "yes"]
GROUPS = [("EU and NATO bodies", lambda r: r["scope"] in ("EU", "NATO")), ("EU bodies", lambda r: r["scope"] == "EU"), ("NATO bodies", lambda r: r["scope"] == "NATO"),
          ("EU bodies, Council level and above", lambda r: r["scope"] == "EU" and r["level"] in ("Council", "European Council", "High Representative", "Commission President",
                                                                                                  "European Council President", "European Council President; Commission President")),
          ("target and third states", lambda r: r["scope"] in ("national", "third state"))]
out = []
print("rows that count: %d | statements about the act: %d | by scope and side: %s" % (len(rows), len(st), dict(collections.Counter((r["scope"], r["side"]) for r in st))))
for g, keep in GROUPS:
    a, b = [r for r in st if keep(r) and r["side"] == "ally"], [r for r in st if keep(r) and r["side"] == "outside"]
    print("\n%s: allied actor n = %d, outside actor n = %d" % (g, len(a), len(b)))
    for v, label in FEATURES:
        ya, yb = sum(r[v] == "yes" for r in a), sum(r[v] == "yes" for r in b)
        p = fisher_exact([[ya, len(a) - ya], [yb, len(b) - yb]])[1] if a and b else float("nan")
        out.append(dict(group=g, feature=label, variable=v, allied_yes=ya, allied_n=len(a), allied_share=round(ya / len(a), 3) if a else "", outside_yes=yb, outside_n=len(b),
                        outside_share=round(yb / len(b), 3) if b else "", fisher_p=round(p, 4)))
        print("   %-42s allied %2d of %2d (%3.0f%%) | outside %2d of %2d (%3.0f%%) | p = %.3f" % (label, ya, len(a), 100 * ya / len(a) if a else 0, yb, len(b),
                                                                                              100 * yb / len(b) if b else 0, p))
    both = sum(r["names_actor"] == "yes" and r["calls_it_a_violation"] == "yes" for r in a), sum(r["names_actor"] == "yes" and r["calls_it_a_violation"] == "yes" for r in b)
    p = fisher_exact([[both[0], len(a) - both[0]], [both[1], len(b) - both[1]]])[1] if a and b else float("nan")
    out.append(dict(group=g, feature="names the actor and calls the act a violation", variable="both", allied_yes=both[0], allied_n=len(a),
                    allied_share=round(both[0] / len(a), 3) if a else "", outside_yes=both[1], outside_n=len(b), outside_share=round(both[1] / len(b), 3) if b else "", fisher_p=round(p, 4)))
    print("   %-42s allied %2d of %2d (%3.0f%%) | outside %2d of %2d (%3.0f%%) | p = %.3f" % ("names the actor and calls it a violation", both[0], len(a), 100 * both[0] / len(a) if a else 0,
                                                                                          both[1], len(b), 100 * both[1] / len(b) if b else 0, p))
with open(os.path.join(D, "response_patterns.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)

# ---- allied side: air incidents against maritime and legal ones, EU bodies
print("\nEU bodies on the allied side, by domain of the incident:")
for lab, keep in (("air", lambda r: all(inc[i.strip()]["domain"].startswith("Air") for i in r["incident_id"].split(";"))),
                  ("sea, seabed or legal act", lambda r: all(not inc[i.strip()]["domain"].startswith("Air") for i in r["incident_id"].split(";")))):
    g = [r for r in st if r["scope"] == "EU" and r["side"] == "ally" and keep(r)]
    print("   %-26s n = %2d | names actor %2d | violation %2d | both %2d | security %2d | law %2d | bilateral %2d" % (
        lab, len(g), sum(r["names_actor"] == "yes" for r in g), sum(r["calls_it_a_violation"] == "yes" for r in g),
        sum(r["names_actor"] == "yes" and r["calls_it_a_violation"] == "yes" for r in g), sum(r["frame_security"] == "yes" for r in g),
        sum(r["frame_law"] == "yes" for r in g), sum(r["frame_bilateral"] == "yes" for r in g)))

# ---- speed and level
t = rd("conditions_table.csv")
sp = []
for r in t:
    i = inc[r["incident_id"]]
    sp.append(dict(incident_id=r["incident_id"], side="ally" if r["OUTSIDER"] == "0" else "outside", target=r["target"], date_start=r["date_start"],
                   single_date="yes" if r["eu_names_and_condemns_within_7_days"] != "" or r["days_to_first_national_statement"] != "" else "no",
                   searched=("no" if i["eu_nato_response_search"].startswith("Target-state") else "yes"),
                   days_to_first_national_statement=r["days_to_first_national_statement"], days_to_first_eu_statement=r["days_to_first_eu_statement"],
                   days_to_first_nato_statement=r["days_to_first_nato_statement"]))
with open(os.path.join(D, "response_speed.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(sp[0].keys()))
    w.writeheader()
    w.writerows(sp)
print("\ndays from a single-date incident to the first statement on file (statements about the act only):")
for key in ("days_to_first_national_statement", "days_to_first_eu_statement", "days_to_first_nato_statement"):
    for s in ("ally", "outside"):
        v = sorted(int(x[key]) for x in sp if x["side"] == s and x[key] != "")
        dated = [x for x in sp if x["side"] == s and x["single_date"] == "yes" and x["searched"] == "yes"]
        print("   %-34s %-8s incidents with one %2d of %2d single-date incidents searched | days %s | median %s" % (
            key, s, sum(1 for x in dated if x[key] != ""), len(dated), v, statistics.median(v) if v else "-"))
    a = [int(x[key]) for x in sp if x["side"] == "ally" and x[key] != ""]
    b = [int(x[key]) for x in sp if x["side"] == "outside" and x[key] != ""]
    if len(a) >= 3 and len(b) >= 3:
        print("      Mann-Whitney two-sided p = %.3f" % mannwhitneyu(a, b, alternative="two-sided")[1])
print("wrote response_patterns.csv and response_speed.csv")
