"""The components of the collective response, by the actor's relation to the alliance and by forum.

Usage: python -I response_components.py <project_dir>

The components are those agreed for the study: the speed and the level of official statements, attribution,
framing, consultation under Article 4, material measures, and the duration of institutional and of media
attention. Everything is computed from the incident table (data/incidents.csv), the responses as coded by
code_responses.py (data/responses_coded.csv), data/conditions_table.csv, data/response_speed.csv and the two
media files; nothing is coded here.

Definitions
- Side: allied actor when the actor is a NATO ally of the target (identifiers beginning with T), outside actor
  otherwise (identifiers beginning with R).
- Collective statement: a response by a body of the European Union or of NATO that is a statement
  about the act and counts in the summary. A statement that answers several incidents counts for each of them.
- Day of a statement: days from the first day of the incident. Used only for incidents that fell on a single
  date (data/response_speed.csv, single_date = yes).
- Level, European Union: 3 = European Council conclusions; 2 = a president of an institution, the High
  Representative or the Council; 1 = the European Parliament, a spokesperson, a Commission service or report.
- Level, NATO: 3 = the North Atlantic Council, when it issued a statement on the incident or met on it; 2 = the
  Secretary General, or the leaders of a group of allies; 1 = a spokesperson.
- Measures that depend on a search for statements of European Union bodies leave out the incidents for which only
  the target state's sources were searched (searched = no). Measures that rest on complete records (European
  Council conclusions, North Atlantic Council texts, Article 4, collective measures) use all 31 incidents.
- Duration of institutional attention: the day of the last collective statement on file, and the number of
  collective statements in the first 30 days.
- Duration of media attention: days with a headline naming target and actor in one outlet within 31 days
  (data/media_headlines_aljazeera.csv), and days with coverage in the GDELT index for the incidents it answered.

Writes data/response_components_by_incident.csv, data/response_components.csv and data/response_by_forum.csv.
"""
import csv
import datetime
import os
import statistics
import sys

from scipy.stats import fisher_exact, mannwhitneyu

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
rd = lambda n: list(csv.DictReader(open(os.path.join(D, n), encoding="utf-8-sig", newline="")))
inc = {r["incident_id"]: r for r in rd("incidents.csv")}
resp = [dict(r, security_defense="yes" if r["security_wording"] in ("collective defence", "both kinds") else "no")
        for r in rd("responses_coded.csv") if r["counts_in_summary"] == "yes"]
cond = {r["incident_id"]: r for r in rd("conditions_table.csv")}
speed = {r["incident_id"]: r for r in rd("response_speed.csv")}
aj = {r["incident_id"]: r for r in rd("media_headlines_aljazeera.csv")}
gd = {r["incident_id"]: r for r in rd("media_attention_gdelt.csv")}

EU_LEVEL = {"European Council": 3, "European Council President; Commission President": 2, "European Council President": 2, "Commission President": 2,
            "High Representative": 2, "Council": 2, "joint statement at the UN": 2, "European Parliament": 1, "EU spokesperson": 1, "Commission service": 1,
            "Commission report": 1}
NATO_LEVEL = {"North Atlantic Council": 3, "heads of state and government": 2, "NATO Secretary General": 2, "NATO spokesperson": 1}
EU_NAME = {3: "European Council", 2: "president, High Representative or Council", 1: "Parliament, spokesperson or Commission service", 0: "none"}
NATO_NAME = {3: "North Atlantic Council", 2: "Secretary General or leaders of a group of allies", 1: "spokesperson", 0: "none"}


def nato_level(x):
    """A statement made after the Council met on the incident counts at the level of the Council."""
    if x["level"] == "North Atlantic Council" or "Council meeting" in x["consultation"] or "Article 4 meeting held" in x["consultation"] or x["consultation"] == "Council consultations":
        return 3
    return NATO_LEVEL[x["level"]]


def day(s):
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


rows = []
for i, r in inc.items():
    side = "allied actor" if i.startswith("T") else "outside actor"
    single = speed[i]["single_date"] == "yes"
    d0 = day(r["date_start"])
    mine = [x for x in resp if i in [k.strip() for k in x["incident_id"].split(";")]]
    coll = [x for x in mine if x["scope"] in ("EU", "NATO") and x["statement_about_the_act"] == "yes"]
    eu, nato = [x for x in coll if x["scope"] == "EU"], [x for x in coll if x["scope"] == "NATO"]
    for x in coll:
        assert x["level"] in EU_LEVEL or x["level"] in NATO_LEVEL, x["level"]
    days = sorted((day(x["date"]) - d0).days for x in coll if single and d0 and day(x["date"]) and (day(x["date"]) - d0).days >= 0)
    a4 = any("Article 4 meeting held" in x["consultation"] for x in mine)
    rows.append(dict(
        incident_id=i, side=side, target=r["target"], date_start=r["date_start"], single_date="yes" if single else "no", searched=speed[i]["searched"],
        days_to_first_eu_statement=cond[i]["days_to_first_eu_statement"], days_to_first_nato_statement=cond[i]["days_to_first_nato_statement"],
        eu_statements=len(eu), nato_statements=len(nato),
        highest_eu_level=EU_NAME[max([EU_LEVEL[x["level"]] for x in eu] or [0])], highest_nato_level=NATO_NAME[max([nato_level(x) for x in nato] or [0])],
        names_actor=sum(x["names_actor"] == "yes" for x in coll), calls_violation=sum(x["calls_it_a_violation"] == "yes" for x in coll),
        frame_security=sum(x["frame_security"] == "yes" for x in coll), frame_bilateral=sum(x["frame_bilateral"] == "yes" for x in coll),
        frame_law=sum(x["frame_law"] == "yes" for x in coll),
        article_4_consultation="yes" if a4 else "no", collective_measure="yes" if cond[i]["collective_measure"] == "1" else "no",
        collective_statements_first_7_days=sum(d <= 7 for d in days) if single else "", collective_statements_first_30_days=sum(d <= 30 for d in days) if single else "",
        day_of_last_collective_statement=days[-1] if days else "",
        media_days_with_headline=aj[i]["days_with_such_a_headline"] if i in aj else "", media_last_day_with_headline=aj[i]["last_day_with_such_a_headline"] if i in aj else "",
        media_window_days=aj[i]["window_days"] if i in aj else "", gdelt_articles=gd[i]["articles"] if i in gd else "",
        gdelt_days_with_coverage=gd[i]["days_with_coverage"] if i in gd else ""))
with open(os.path.join(D, "response_components_by_incident.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

A = [r for r in rows if r["side"] == "allied actor"]
B = [r for r in rows if r["side"] == "outside actor"]
out = []


def med(v):
    return ("%g" % statistics.median(v)) if v else "none"


def add(component, measure, a, b, test=""):
    out.append(dict(component=component, measure=measure, allied_actor=a, outside_actor=b, test=test))
    print("%-24s %-66s | allied: %-22s | outside: %-22s %s" % (component, measure, a, b, test))


def fisher(ya, na, yb, nb):
    p = fisher_exact([[ya, na - ya], [yb, nb - yb]])[1]
    return "Fisher exact p < 0.001" if p < 0.0005 else "Fisher exact p = %.3f" % p


def share(group, key, val="yes"):
    y = sum(r[key] == val for r in group)
    return y, len(group)


print("incidents: allied %d, outside %d" % (len(A), len(B)))
# 1 speed
for key, lab in (("days_to_first_eu_statement", "Median days to the first statement by a European Union body"),
                 ("days_to_first_nato_statement", "Median days to the first statement by a NATO body")):
    va = [int(r[key]) for r in A if r[key] != ""]
    vb = [int(r[key]) for r in B if r[key] != ""]
    t = ("Mann-Whitney p = %.2f" % mannwhitneyu(va, vb, alternative="two-sided")[1]) if len(va) >= 3 and len(vb) >= 3 else ""
    add("Speed", lab, "%s (n = %d)" % (med(va), len(va)), "%s (n = %d)" % (med(vb), len(vb)), t)
# 2 level
ya, na = share(A, "highest_eu_level", "European Council")
yb, nb = share(B, "highest_eu_level", "European Council")
add("Level", "Incidents addressed in European Council conclusions", "%d of %d" % (ya, na), "%d of %d" % (yb, nb), fisher(ya, na, yb, nb))
ya, na = share(A, "highest_nato_level", "North Atlantic Council")
yb, nb = share(B, "highest_nato_level", "North Atlantic Council")
add("Level", "Incidents addressed by the North Atlantic Council", "%d of %d" % (ya, na), "%d of %d" % (yb, nb), fisher(ya, na, yb, nb))
# 3 and 4: attribution and framing, on statements
st = [dict(x, side=("allied actor" if all(k.strip().startswith("T") for k in x["incident_id"].split(";")) else "outside actor"))
      for x in resp if x["scope"] in ("EU", "NATO") and x["statement_about_the_act"] == "yes"]
sa, sb = [x for x in st if x["side"] == "allied actor"], [x for x in st if x["side"] == "outside actor"]
for comp, key, lab in (("Attribution", "names_actor", "Collective statements that name the actor"),
                       ("Framing", "calls_it_a_violation", "Collective statements that call the act a violation or condemn it"),
                       ("Framing", "frame_security", "Collective statements with the security frame"),
                       ("Framing", "security_defense", "Collective statements with terms of collective defence"),
                       ("Framing", "frame_bilateral", "Collective statements with the bilateral frame"),
                       ("Framing", "frame_law", "Collective statements with the legal frame")):
    ya, yb = sum(x[key] == "yes" for x in sa), sum(x[key] == "yes" for x in sb)
    add(comp, lab, "%d of %d" % (ya, len(sa)), "%d of %d" % (yb, len(sb)), fisher(ya, len(sa), yb, len(sb)))
# 5 and 6
ya, na = share(A, "article_4_consultation")
yb, nb = share(B, "article_4_consultation")
add("Article 4", "Incidents followed by consultations under Article 4", "%d of %d" % (ya, na), "%d of %d" % (yb, nb), fisher(ya, na, yb, nb))
ya, na = share(A, "collective_measure")
yb, nb = share(B, "collective_measure")
add("Material measures", "Incidents followed by a collective material measure", "%d of %d" % (ya, na), "%d of %d" % (yb, nb), fisher(ya, na, yb, nb))
# 7 institutional attention
sA = [r for r in A if r["single_date"] == "yes" and r["searched"] == "yes"]
sB = [r for r in B if r["single_date"] == "yes" and r["searched"] == "yes"]
va = [r["collective_statements_first_30_days"] for r in sA]
vb = [r["collective_statements_first_30_days"] for r in sB]
add("Institutional attention", "Collective statements in the first 30 days, single-date incidents searched (sum; median)",
    "%d; %s (n = %d)" % (sum(va), med(va), len(va)), "%d; %s (n = %d)" % (sum(vb), med(vb), len(vb)), "Mann-Whitney p = %.2f" % mannwhitneyu(va, vb, alternative="two-sided")[1])
ya, yb = sum(v > 0 for v in va), sum(v > 0 for v in vb)
add("Institutional attention", "Single-date incidents with a collective statement in the first 30 days", "%d of %d" % (ya, len(va)), "%d of %d" % (yb, len(vb)),
    fisher(ya, len(va), yb, len(vb)))
la = [r["day_of_last_collective_statement"] for r in sA if r["day_of_last_collective_statement"] != ""]
lb = [r["day_of_last_collective_statement"] for r in sB if r["day_of_last_collective_statement"] != ""]
add("Institutional attention", "Median day of the last collective statement on file (range)", "%s (%d to %d; n = %d)" % (med(la), min(la), max(la), len(la)),
    "%s (%d to %d; n = %d)" % (med(lb), min(lb), max(lb), len(lb)), "Mann-Whitney p = %.2f" % mannwhitneyu(la, lb, alternative="two-sided")[1])
# 8 media attention
ma = [int(r["media_days_with_headline"]) for r in A if r["media_days_with_headline"] != ""]
mb = [int(r["media_days_with_headline"]) for r in B if r["media_days_with_headline"] != ""]
add("Media attention", "Median days with a headline naming target and actor, one outlet, 31 days (range)", "%s (%d to %d; n = %d)" % (med(ma), min(ma), max(ma), len(ma)),
    "%s (%d to %d; n = %d)" % (med(mb), min(mb), max(mb), len(mb)), "Mann-Whitney p = %.3f" % mannwhitneyu(ma, mb, alternative="two-sided")[1])
ya, yb = sum(v > 0 for v in ma), sum(v > 0 for v in mb)
add("Media attention", "Incidents with at least one such headline", "%d of %d" % (ya, len(ma)), "%d of %d" % (yb, len(mb)), fisher(ya, len(ma), yb, len(mb)))
ga = ["%s: %s articles on %s days" % (r["incident_id"], format(int(r["gdelt_articles"]), ","), r["gdelt_days_with_coverage"]) for r in A if r["gdelt_articles"] != ""]
gb = ["%s: %s articles on %s days" % (r["incident_id"], format(int(r["gdelt_articles"]), ","), r["gdelt_days_with_coverage"]) for r in B if r["gdelt_articles"] != ""]
add("Media attention", "Articles and days with coverage in the GDELT index, 31 days, incidents answered", "; ".join(ga), "; ".join(gb))
with open(os.path.join(D, "response_components.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)

# ---- by forum: the European Union, where Turkey has no seat, against NATO, where it has one
print("\nBy forum (statements about the act):")
forum = []
for scope in ("EU", "NATO"):
    a, b = [x for x in sa if x["scope"] == scope], [x for x in sb if x["scope"] == scope]
    for key, lab in (("names_actor", "names the actor"), ("calls_it_a_violation", "calls the act a violation or condemns it"), ("frame_security", "security frame"),
                     ("security_defense", "terms of collective defence"), ("frame_bilateral", "bilateral frame"), ("frame_law", "legal frame")):
        ya, yb = sum(x[key] == "yes" for x in a), sum(x[key] == "yes" for x in b)
        p = fisher_exact([[ya, len(a) - ya], [yb, len(b) - yb]])[1]
        forum.append(dict(forum=scope, feature=lab, allied_yes=ya, allied_n=len(a), outside_yes=yb, outside_n=len(b), fisher_p=round(p, 4)))
        print("   %-5s %-42s allied %2d of %2d | outside %2d of %2d | p = %.3f" % (scope, lab, ya, len(a), yb, len(b), p))
with open(os.path.join(D, "response_by_forum.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(forum[0].keys()))
    w.writeheader()
    w.writerows(forum)

# ---- membership of the target, and the mirror case
print("\nMembership of the target and collective outcomes:")
for r in rows:
    i = inc[r["incident_id"]]
    r["target_in_nato"], r["target_in_eu"] = i["target_in_nato"], i["target_in_eu"]
for lab, keep in (("target in NATO and the EU", lambda r: r["target_in_nato"] == "yes" and r["target_in_eu"] == "yes"),
                  ("target in the EU only (Cyprus, Ireland)", lambda r: r["target_in_nato"] == "no" and r["target_in_eu"] == "yes"),
                  ("target in NATO only (Turkey, United Kingdom)", lambda r: r["target_in_nato"] == "yes" and r["target_in_eu"] == "no"),
                  ("targets with mixed membership (Greece and Cyprus)", lambda r: r["target_in_nato"].startswith("Greece"))):
    for sidename, grp in (("allied", A), ("outside", B)):
        g = [r for r in grp if keep(r)]
        if g:
            print("   %-50s %-8s n = %2d | NATO statement %2d | EU statement %2d | ids %s" % (
                lab, sidename, len(g), sum(r["nato_statements"] > 0 for r in g), sum(r["eu_statements"] > 0 for r in g), " ".join(r["incident_id"] for r in g)))
print("\nPer incident (single-date incidents): id, side, EU statements, NATO statements, first 30 days, last day, highest levels")
for r in rows:
    print("   %-4s %-14s EU %d NATO %d | 7d %-2s 30d %-2s last %-4s | %-46s | %-22s | A4 %-3s measure %-3s | AJ days %-2s" % (
        r["incident_id"], r["side"], r["eu_statements"], r["nato_statements"], r["collective_statements_first_7_days"], r["collective_statements_first_30_days"],
        r["day_of_last_collective_statement"], r["highest_eu_level"], r["highest_nato_level"], r["article_4_consultation"], r["collective_measure"], r["media_days_with_headline"]))
print("wrote response_components_by_incident.csv, response_components.csv and response_by_forum.csv")
