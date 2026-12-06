"""Which conditions go with a collective response? A small-N analysis of the matched incidents.

Usage: python conditions_analysis.py <project_dir>

Thirty-one incidents are too few to train a predictive model that would mean anything. The right tool for
"under what conditions" with a few dozen cases is a truth table: record each incident as having or lacking
each condition, then ask how consistently a condition, or a combination, goes with the outcome.
  sufficiency consistency = share of incidents with the condition that show the outcome
  coverage                = share of incidents with the outcome that the condition accounts for
  necessity               = is the outcome ever seen without the condition?
The script also reports a leave-one-out check of a two-level decision tree, as an honest measure of how
well the conditions predict a case the tree has not seen, and two-sided Fisher exact tests for the contrasts
quoted in the paper.

It reads the incident table (data/incidents.csv) and the responses as coded by code_responses.py
(data/responses_coded.csv). Two outcomes depend on what a statement says (whether NATO, or the European Union
within seven days, names the actor and calls the act a violation); coding_sensitivity.py repeats them with
less and with more text around each passage.

Writes data/conditions_table.csv (the incidents as conditions and outcomes), data/conditions_analysis.csv
(every condition and pair, per outcome) and data/conditions_configurations.csv (the combinations named in the
paper).
"""
import csv
import datetime
import itertools
import os
import sys

EU_TOP = {"High Representative", "Commission President", "European Council President", "European Council President; Commission President", "Council", "European Council"}

# what kind of step each "material measure" text records; only the first two count as a collective measure taken
KIND = {
    "Allied aircraft scrambled": "defensive deployment",
    "Deterrence and air defence to be reinforced; Eastern Sentry already running": "defensive deployment",
    "Eastern Sentry launched": "defensive deployment",
    "A German air-defence frigate and other assets added to Baltic Sentry": "defensive deployment",
    "Baltic Sentry launched": "defensive deployment",
    "Air transport talks suspended; Association Council not held; pre-accession aid for 2020 cut; EIB lending under review": "restrictions on the actor",
    "Sanctions framework created: Decision (CFSP) 2019/1894": "restrictions on the actor",
    "Two officials of the state oil company listed": "restrictions on the actor",
    "A bilateral de-confliction mechanism with a hotline between the two states": "de-confliction between the parties",
    "Options for measures requested": "announced or requested only",
    "Council invited to adopt additional listings under the drilling framework; none followed": "announced or requested only",
    "Asks the Council to consider sanctions and the Commission to review funding; nothing adopted": "announced or requested only",
    "Eastern Flank Watch and a drone wall announced": "announced or requested only",
    "Sanctions on the shadow fleet promised": "announced or requested only",
    "Further sanctions on Belarus in preparation": "announced or requested only",
    "One of the two persons removed from the list": "measure withdrawn",
    "Framework renewed to 30 November 2026 with no one listed": "measure withdrawn",
}
NONE = {"none", "", "none in the text", "none; a positive agenda offered on condition"}
CONDS = ["OUTSIDER", "ASKED", "ASKED_NATO", "ASKED_EU", "CLEAR", "CERTAIN", "OVERLAND", "HARM", "MARITIME"]
OUTS = ["nato_council_text", "nato_names_and_condemns", "eu_names_and_condemns_within_7_days", "european_council_text", "collective_measure"]
CONFIGS = [
    ("nato_names_and_condemns", "actor outside the alliance", lambda r: r["OUTSIDER"] == 1),
    ("nato_names_and_condemns", "actor an ally of the target", lambda r: r["OUTSIDER"] == 0),
    ("nato_names_and_condemns", "outside actor, target asked NATO, law uncontested", lambda r: r["OUTSIDER"] == 1 and r["ASKED_NATO"] == 1 and r["CLEAR"] == 1),
    ("nato_names_and_condemns", "outside actor, law uncontested, target did not ask NATO", lambda r: r["OUTSIDER"] == 1 and r["ASKED_NATO"] == 0 and r["CLEAR"] == 1),
    ("nato_names_and_condemns", "outside actor, target asked NATO or the EU, law uncontested", lambda r: r["OUTSIDER"] == 1 and r["ASKED"] == 1 and r["CLEAR"] == 1),
    ("nato_names_and_condemns", "allied actor, law uncontested", lambda r: r["OUTSIDER"] == 0 and r["CLEAR"] == 1),
    ("nato_names_and_condemns", "allied actor, over land", lambda r: r["OUTSIDER"] == 0 and r["OVERLAND"] == 1),
    ("collective_measure", "target asked NATO or the EU", lambda r: r["ASKED"] == 1),
    ("collective_measure", "target did not ask", lambda r: r["ASKED"] == 0),
    ("collective_measure", "target asked NATO", lambda r: r["ASKED_NATO"] == 1),
    ("collective_measure", "target asked the EU", lambda r: r["ASKED_EU"] == 1),
    ("european_council_text", "target asked the EU", lambda r: r["ASKED_EU"] == 1),
    ("european_council_text", "target did not ask the EU", lambda r: r["ASKED_EU"] == 0),
    ("eu_names_and_condemns_within_7_days", "actor outside the alliance", lambda r: r["OUTSIDER"] == 1),
    ("eu_names_and_condemns_within_7_days", "actor an ally of the target", lambda r: r["OUTSIDER"] == 0),
    ("eu_names_and_condemns_within_7_days", "allied actor, maritime or legal act", lambda r: r["OUTSIDER"] == 0 and r["MARITIME"] == 1),
    ("eu_names_and_condemns_within_7_days", "allied actor, air", lambda r: r["OUTSIDER"] == 0 and r["MARITIME"] == 0),
]


def day(s):
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def table(inc, resp):
    """One row per incident: its conditions and its outcomes. resp holds the coded responses."""
    rows = []
    for r in inc:
        i = r["incident_id"]
        mine = [x for x in resp if i in [y.strip() for y in x["incident_id"].split(";")] and x["counts_in_summary"] == "yes"]
        single = day(r["date_end"]) and day(r["date_start"]) and (day(r["date_end"]) - day(r["date_start"])).days <= 8
        d0 = day(r["date_start"]) if single else None
        named = lambda x: x["names_actor"] == "yes" and x["calls_it_a_violation"] == "yes"
        eu_fast = any(x["scope"] == "EU" and x["level"] in EU_TOP and named(x) and d0 and day(x["date"]) and 0 <= (day(x["date"]) - d0).days <= 7 for x in mine)
        searched = not r["eu_nato_response_search"].startswith("Target-state")

        def first_day(scope, levels=None):
            ds = [(day(x["date"]) - d0).days for x in mine if d0 and x["scope"] == scope and day(x["date"]) and (day(x["date"]) - d0).days >= 0
                  and (levels is None or x["level"] in levels) and x["statement_about_the_act"] == "yes"]
            return min(ds) if ds else ""

        rows.append(dict(
            incident_id=i, actor=r["actor"], target=r["target"], date_start=r["date_start"],
            OUTSIDER=int(not r["actor_relation"].startswith("NATO ally")),   # actor outside the alliance, or suspected to be
            ASKED=int("yes" in (r["asked_nato"], r["asked_eu"])),            # target formally asked NATO or the EU for a collective act
            ASKED_NATO=int(r["asked_nato"] == "yes"), ASKED_EU=int(r["asked_eu"] == "yes"),
            CLEAR=int(r["legal_clarity"] == "1"),                            # unlawful on either side's reading
            CERTAIN=int(r["attribution"] == "certain"),                      # actor identified on direct evidence
            OVERLAND=int(r["over_land"] == "yes"),                           # over land or an inhabited place
            HARM=int(r["harm"] == "yes"),                                    # damage, disruption or loss
            MARITIME=int(not r["domain"].startswith("Air")),                 # sea, seabed, border or legal act rather than air
            nato_council_text=int(any(x["level"] == "North Atlantic Council" for x in mine)),
            nato_names_and_condemns=int(any(x["scope"] == "NATO" and named(x) for x in mine)),
            eu_names_and_condemns_within_7_days="" if (d0 is None or not searched) else int(eu_fast),
            european_council_text=int(any(x["level"] == "European Council" for x in mine)) if searched else "",
            collective_measure=int(any(x["scope"] in ("EU", "NATO") and KIND.get(x["material_measure"]) in ("defensive deployment", "restrictions on the actor")
                                       for x in mine)),
            days_to_first_national_statement=first_day("national"), days_to_first_eu_statement=first_day("EU"),
            days_to_first_nato_statement=first_day("NATO"),
            measure_kinds="; ".join(sorted({KIND.get(x["material_measure"], "UNMAPPED: " + x["material_measure"]) for x in mine
                                            if x["scope"] in ("EU", "NATO") and x["material_measure"] not in NONE}))))
    return rows


def configurations(rows):
    """The combinations named in the paper: incidents with the outcome among the incidents in the group."""
    conf = []
    for out, label, f in CONFIGS:
        g = [r for r in rows if r[out] != "" and f(r)]
        conf.append(dict(outcome=out, incidents=label, with_outcome=sum(int(r[out]) for r in g), cases=len(g),
                         incidents_with_outcome=" ".join(r["incident_id"] for r in g if int(r[out])),
                         incidents_without=" ".join(r["incident_id"] for r in g if not int(r[out]))))
    return conf


if __name__ == "__main__":
    import numpy as np
    from scipy.stats import fisher_exact
    from sklearn.tree import DecisionTreeClassifier

    sys.stdout.reconfigure(encoding="utf-8")
    P = sys.argv[1]
    D = os.path.join(P, "data")
    rd = lambda n: list(csv.DictReader(open(os.path.join(D, n), encoding="utf-8-sig", newline="")))
    rows = table(rd("incidents.csv"), rd("responses_coded.csv"))
    unmapped = sorted({k for r in rows for k in r["measure_kinds"].split("; ") if k.startswith("UNMAPPED")})
    if unmapped:
        sys.exit("measure texts without a kind: %s" % unmapped)
    with open(os.path.join(D, "conditions_table.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    res = []
    for out in OUTS:
        data = [r for r in rows if r[out] != ""]
        y = np.array([int(r[out]) for r in data])
        lits = [(c, v) for c in CONDS for v in (1, 0)]
        terms = [(l,) for l in lits] + [t for t in itertools.combinations(lits, 2) if t[0][0] != t[1][0]]
        for term in terms:
            m = np.array([all(r[c] == v for c, v in term) for r in data])
            if m.sum() < 3:
                continue
            res.append(dict(outcome=out, cases=len(data), with_outcome=int(y.sum()), condition=" and ".join(("" if v else "not ") + c for c, v in term),
                            cases_with_condition=int(m.sum()), sufficiency_consistency=round(float(y[m].mean()), 2),
                            coverage=round(float(y[m].sum() / y.sum()), 2) if y.sum() else ""))
        yes = [r["incident_id"] for r in data if int(r[out])]
        print("\n%s shown by: %s" % (out, " ".join(yes)), end="")
        X = np.array([[r[c] for c in CONDS if c != "ASKED"] for r in data])
        hits = 0
        for k in range(len(data)):  # leave one incident out, fit, predict it
            tr = [j for j in range(len(data)) if j != k]
            if len(set(y[tr])) < 2:
                hits += int(y[k] == y[tr][0])
                continue
            hits += int(DecisionTreeClassifier(max_depth=2, random_state=0).fit(X[tr], y[tr]).predict(X[[k]])[0] == y[k])
        base = max(y.mean(), 1 - y.mean())
        print("\n%s: %d of %d incidents | leave-one-out accuracy of a two-level tree %.2f against %.2f for always guessing the commoner answer"
              % (out, y.sum(), len(data), hits / len(data), base))
        best = sorted([r for r in res if r["outcome"] == out and r["coverage"] != ""], key=lambda r: (-r["sufficiency_consistency"], -r["coverage"]))
        for b in [x for x in best if " and " not in x["condition"]][:18]:
            print("   %-32s cases %2d  goes with outcome %.2f  covers %.2f" % (b["condition"], b["cases_with_condition"], b["sufficiency_consistency"], b["coverage"]))
        print("   best pairs:")
        for b in [x for x in best if " and " in x["condition"] and x["sufficiency_consistency"] >= 0.8][:5]:
            print("   %-32s cases %2d  goes with outcome %.2f  covers %.2f" % (b["condition"], b["cases_with_condition"], b["sufficiency_consistency"], b["coverage"]))
    with open(os.path.join(D, "conditions_analysis.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()))
        w.writeheader()
        w.writerows(res)

    # ---- the contrasts and combinations quoted in the paper
    conf = configurations(rows)
    with open(os.path.join(D, "conditions_configurations.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(conf[0].keys()))
        w.writeheader()
        w.writerows(conf)
    print("\n\ncombinations quoted in the paper: incidents with the outcome of incidents in the group")
    for r in conf:
        print("   %-38s %-58s %8s   yes: %s" % (r["outcome"], r["incidents"], "%d of %d" % (r["with_outcome"], r["cases"]), r["incidents_with_outcome"]))
    pick = lambda out, f: [int(r[out]) for r in rows if r[out] != "" and f(r)]
    for out, a_lab, fa, b_lab, fb in (
            ("nato_names_and_condemns", "outside actor", lambda r: r["OUTSIDER"] == 1, "allied actor", lambda r: r["OUTSIDER"] == 0),
            ("collective_measure", "asked", lambda r: r["ASKED"] == 1, "did not ask", lambda r: r["ASKED"] == 0),
            ("european_council_text", "asked the EU", lambda r: r["ASKED_EU"] == 1, "did not ask the EU", lambda r: r["ASKED_EU"] == 0),
            ("eu_names_and_condemns_within_7_days", "outside actor", lambda r: r["OUTSIDER"] == 1, "allied actor", lambda r: r["OUTSIDER"] == 0)):
        a, b = pick(out, fa), pick(out, fb)
        print("   Fisher exact, %s: %s %d of %d against %s %d of %d, p = %.3f" % (
            out, a_lab, sum(a), len(a), b_lab, sum(b), len(b), float(fisher_exact([[sum(a), len(a) - sum(a)], [sum(b), len(b) - sum(b)]])[1])))

    print("\ntruth table for the NATO outcome (OUTSIDER, ASKED_NATO, CLEAR, CERTAIN):")
    tt = {}
    for r in rows:
        tt.setdefault((r["OUTSIDER"], r["ASKED_NATO"], r["CLEAR"], r["CERTAIN"]), []).append(r)
    print("   outsider asked_nato clear certain | cases | NATO names and condemns | collective measure | incidents")
    for key in sorted(tt, reverse=True):
        g = tt[key]
        print("   %8d %10d %5d %7d | %5d | %23d | %18d | %s" % (key + (len(g), sum(x["nato_names_and_condemns"] for x in g), sum(x["collective_measure"] for x in g),
                                                                  " ".join(x["incident_id"] for x in g))))
