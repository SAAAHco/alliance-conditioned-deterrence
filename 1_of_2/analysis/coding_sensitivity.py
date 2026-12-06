"""How far do the coded results depend on the amount of text searched and on single terms?

Usage: python coding_sensitivity.py <project_dir>

code_responses.py codes each statement from its passage and 1,000 characters of the source on each side, with
the terms in coding_terms.csv. A list of terms cannot tell who is speaking, so the values depend on how much
text is searched and on which terms are listed. This script repeats the coding and the comparisons

  1. with other amounts of text: the passage alone, and 300, 600, 1,500 and 2,000 characters on each side;
  2. on the statements saved from the responder's own document alone, leaving out press reports;
  3. with each term left out in turn (1,000 characters on each side).

For every run it gives, for each coded feature, the number of statements with the feature where the actor is an
ally of the target and where it is not: for all statements about the act, for the statements of European
Union and NATO bodies together, and for each of the two alone. It gives the same for the statements of European
Union bodies on incidents with an allied actor, air incidents against incidents at sea, on the seabed or by
legal act. For the first check it also gives the two outcomes per incident that depend on the coding: whether
a NATO body names the actor and calls the act a violation, and whether a European Union body at the level of
the Council or above does so within seven days.

Writes data/coding_sensitivity.csv (checks 1 and 2), data/coding_sensitivity_terms.csv (check 3),
data/coding_sensitivity_domains.csv (air against sea, all three checks) and
data/coding_sensitivity_incidents.csv (the incident outcomes under check 1).

The saved sources are not part of the deposited files, which hold the passage of every statement with 1,000
characters on each side (data/response_texts.csv). Without the saved sources the two widest settings, 1,500 and
2,000 characters, cannot be coded again: their rows are then kept as they stand in the stored tables, and every
other row is computed afresh.
"""
import csv
import os
import sys

from scipy.stats import fisher_exact

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import code_responses as cr  # noqa: E402
import conditions_analysis as ca  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
SPANS = [0, 300, 600, 1000, 1500, 2000]
FEATURES = [("names_actor", "names the actor"), ("calls_it_a_violation", "calls the act a violation or condemns it"), ("frame_security", "security frame"),
            ("security_defense", "terms of collective defence"), ("frame_law", "legal frame"), ("frame_bilateral", "bilateral frame")]
GROUPS = [("all statements about the act", lambda r: True), ("EU and NATO bodies", lambda r: r["scope"] in ("EU", "NATO")),
          ("EU bodies", lambda r: r["scope"] == "EU"), ("NATO bodies", lambda r: r["scope"] == "NATO")]
VAR_OF = {"names the actor": "names_actor", "calls the act a violation or condemns it": "calls_it_a_violation", "security frame": "frame_security",
          "terms of collective defence": "frame_security", "legal frame": "frame_law", "bilateral frame": "frame_bilateral"}
inc_rows = cr.read(os.path.join(D, "incidents.csv"))
inc = {r["incident_id"]: r for r in inc_rows}
cache = {}
# the tables as stored, for the settings that cannot be coded again without the saved sources
stored = {n: (cr.read(os.path.join(D, n)) if os.path.exists(os.path.join(D, n)) else [])
          for n in ("coding_sensitivity.csv", "coding_sensitivity_domains.csv", "coding_sensitivity_incidents.csv")}
kept = []


def ids(r):
    return [i.strip() for i in r["incident_id"].split(";")]


def side(r):
    return "ally" if all(inc[i]["actor_relation"].startswith("NATO ally") for i in ids(r)) else "outside"


def domain(r):
    air = [inc[i]["domain"].startswith("Air") for i in ids(r)]
    return "air" if all(air) else ("sea" if not any(air) else "mixed")


def statements(rows, keep=lambda r: True):
    return [dict(r, side=side(r), domain=domain(r), security_defense="yes" if r["security_wording"] in ("collective defence", "both kinds") else "no")
            for r in rows if r["counts_in_summary"] == "yes" and r["statement_about_the_act"] == "yes" and keep(r)]


def p_of(ya, na, yb, nb):
    return round(float(fisher_exact([[ya, na - ya], [yb, nb - yb]])[1]), 4) if na and nb else ""


def contrasts(st):
    """Statements with each feature, allied actor against outside actor, in each group of responders."""
    out = []
    for g, keep in GROUPS:
        a, b = [r for r in st if keep(r) and r["side"] == "ally"], [r for r in st if keep(r) and r["side"] == "outside"]
        for v, label in FEATURES:
            ya, yb = sum(r[v] == "yes" for r in a), sum(r[v] == "yes" for r in b)
            sa, sb = (round(ya / len(a), 3) if a else ""), (round(yb / len(b), 3) if b else "")
            out.append(dict(group=g, feature=label, allied_yes=ya, allied_n=len(a), allied_share=sa, outside_yes=yb, outside_n=len(b), outside_share=sb,
                            difference_points=round(100 * (sb - sa), 1) if a and b else "", fisher_p=p_of(ya, len(a), yb, len(b))))
    return out


def by_domain(st):
    """European Union bodies on incidents with an allied actor: air incidents against those at sea, on the seabed or by legal act."""
    g = [r for r in st if r["scope"] == "EU" and r["side"] == "ally"]
    a, b = [r for r in g if r["domain"] == "air"], [r for r in g if r["domain"] == "sea"]
    out = []
    for v, label in FEATURES:
        ya, yb = sum(r[v] == "yes" for r in a), sum(r[v] == "yes" for r in b)
        out.append(dict(feature=label, air_yes=ya, air_n=len(a), sea_or_legal_yes=yb, sea_or_legal_n=len(b), fisher_p=p_of(ya, len(a), yb, len(b))))
    return out


def write(name, rows):
    with open(os.path.join(D, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def show(v):
    return "%s/%s" % v


# ---- 1 and 2: the amount of text, and the responder's own documents
res, incid, dom = [], [], []
for span in SPANS:
    label = "the passage alone" if span == 0 else "%s characters on each side%s" % (format(span, ","), " (as coded)" if span == cr.SPAN else "")
    try:
        coded = cr.code_all(P, span, cache=cache)
    except cr.TextNotStored:
        old = {n: [r for r in rows if r["setting"] == label and r.get("check", "amount of text") == "amount of text"] for n, rows in stored.items()}
        if not all(old.values()):
            raise SystemExit("%s: the saved sources are not at hand and the stored tables hold no rows for this setting" % label)
        res += old["coding_sensitivity.csv"]
        dom += old["coding_sensitivity_domains.csv"]
        incid += old["coding_sensitivity_incidents.csv"]
        kept.append(label)
        continue
    st = statements(coded)
    for c in contrasts(st):
        res.append(dict(check="amount of text", setting=label, **c))
    for c in by_domain(st):
        dom.append(dict(check="amount of text", setting=label, **c))
    table = ca.table(inc_rows, coded)
    for out in ("nato_names_and_condemns", "eu_names_and_condemns_within_7_days"):
        a, b = [r for r in table if r[out] != "" and r["OUTSIDER"] == 0], [r for r in table if r[out] != "" and r["OUTSIDER"] == 1]
        ya, yb = sum(int(r[out]) for r in a), sum(int(r[out]) for r in b)
        incid.append(dict(setting=label, outcome=out, allied_with_outcome=ya, allied_incidents=len(a), outside_with_outcome=yb, outside_incidents=len(b),
                          fisher_p=p_of(ya, len(a), yb, len(b)), allied_incidents_with_outcome=" ".join(r["incident_id"] for r in a if int(r[out])),
                          outside_incidents_with_outcome=" ".join(r["incident_id"] for r in b if int(r[out]))))
    if span == cr.SPAN:
        main = coded
own = "the responder's own documents only, %s characters on each side" % format(cr.SPAN, ",")
st_own = statements(main, lambda r: r["source_kind"] == "primary")
for c in contrasts(st_own):
    res.append(dict(check="kind of source", setting=own, **c))
for c in by_domain(st_own):
    dom.append(dict(check="kind of source", setting=own, **c))
write("coding_sensitivity.csv", res)
write("coding_sensitivity_incidents.csv", incid)
for g, keep in GROUPS:
    print("statements with the feature, allied actor | outside actor, by amount of text: %s" % g)
    for v, label in FEATURES:
        print("  %-42s %s" % (label, "   ".join("%s: %s/%s | %s/%s" % (r["setting"].split(" characters")[0].replace("the passage alone", "0"), r["allied_yes"], r["allied_n"], r["outside_yes"],
                                                                   r["outside_n"]) for r in res if r["feature"] == label and r["group"] == g and r["check"] == "amount of text")))
print("the responder's own documents only:")
for r in res:
    if r["check"] == "kind of source":
        print("  %-30s %-42s allied %s/%s | outside %s/%s | p = %s" % (r["group"], r["feature"], r["allied_yes"], r["allied_n"], r["outside_yes"], r["outside_n"], r["fisher_p"]))
print("European Union bodies, allied actor: air | sea, seabed or legal act")
for r in dom:
    print("  %-64s %-42s %s/%s | %s/%s | p = %s" % (r["setting"][:64], r["feature"], r["air_yes"], r["air_n"], r["sea_or_legal_yes"], r["sea_or_legal_n"], r["fisher_p"]))
print("incident outcomes by amount of text:")
for r in incid:
    print("  %-42s %-38s allied %s of %s | outside %s of %s | p = %.3f" % (r["setting"], r["outcome"], r["allied_with_outcome"], r["allied_incidents"], r["outside_with_outcome"],
                                                                       r["outside_incidents"], float(r["fisher_p"])))
if kept:
    print("kept as stored, because the saved sources are not at hand: " + "; ".join(kept))

# ---- 3: each term left out in turn
states, lists = cr.load_terms(P)
base = {(c["group"], c["feature"]): c for c in contrasts(statements(main))}
terms = []
for (variable, kind), pats in sorted(lists.items()):
    if kind != "include" or variable == "names_actor":
        continue
    for pat, applies_to, name in pats:
        st = statements(cr.code_all(P, cr.SPAN, leave_out=(variable, pat), cache=cache))
        # leaving a term out can only change its own variable, and the value "both" of names_actor
        mine = lambda feature: VAR_OF[feature] == variable or (variable == "calls_it_a_violation" and feature == "names the actor")
        for c in contrasts(st):
            if not mine(c["feature"]):
                continue
            b = base[(c["group"], c["feature"])]
            terms.append(dict(variable=variable, list=name, term_left_out=pat, group=c["group"], feature=c["feature"], allied_yes=c["allied_yes"], allied_n=c["allied_n"],
                              outside_yes=c["outside_yes"], outside_n=c["outside_n"], difference_points=c["difference_points"],
                              change_in_difference_points=round(c["difference_points"] - b["difference_points"], 1), fisher_p=c["fisher_p"]))
        for c in by_domain(st):
            if mine(c["feature"]):
                dom.append(dict(check="one term left out", setting=pat, **c))
write("coding_sensitivity_terms.csv", terms)
write("coding_sensitivity_domains.csv", dom)
print("each term left out in turn (%d terms): range of the count on each side" % len({(t["variable"], t["term_left_out"]) for t in terms}))
for g, keep in GROUPS:
    for v, label in FEATURES:
        rows = [t for t in terms if t["group"] == g and t["feature"] == label]
        if not rows:
            continue
        b = base[(g, label)]
        print("  %-30s %-42s as coded %s/%s | %s/%s   allied %d to %d | outside %d to %d | p from %.4f to %.4f" % (
            g, label, b["allied_yes"], b["allied_n"], b["outside_yes"], b["outside_n"], min(t["allied_yes"] for t in rows), max(t["allied_yes"] for t in rows),
            min(t["outside_yes"] for t in rows), max(t["outside_yes"] for t in rows), min(t["fisher_p"] for t in rows), max(t["fisher_p"] for t in rows)))
for v, label in FEATURES:
    rows = [t for t in dom if t["check"] == "one term left out" and t["feature"] == label]
    if rows:
        print("  %-30s %-42s air %d to %d of %s | sea %d to %d of %s | p from %.4f to %.4f" % (
            "EU bodies, allied, by domain", label, min(t["air_yes"] for t in rows), max(t["air_yes"] for t in rows), rows[0]["air_n"], min(t["sea_or_legal_yes"] for t in rows),
            max(t["sea_or_legal_yes"] for t in rows), rows[0]["sea_or_legal_n"], min(t["fisher_p"] for t in rows), max(t["fisher_p"] for t in rows)))
print("wrote coding_sensitivity.csv, coding_sensitivity_terms.csv, coding_sensitivity_domains.csv and coding_sensitivity_incidents.csv")
