"""What the European Council said about Türkiye and about Russia, across every text of 2015 to 2026.

Usage: python -I analyze_euco.py <project_dir>

Reads the texts collected by collect_euco.py, splits them into paragraphs, and records for every paragraph
that names Türkiye, Russia or Belarus which words it uses: condemn, deplore, regret, concern, urge, call on,
solidarity, sanctions, dialogue, de-escalation, and whether it mentions airspace, sovereignty or the Aegean.
Word lists are a transparent first measure, not a classifier: every hit can be read in the output.

Written to data/euco_paragraphs_turkiye_russia.csv (one row per paragraph) and
data/euco_summary_by_year.csv.
"""
import csv
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
idx = list(csv.DictReader(open(os.path.join(D, "euco_texts_index.csv"), encoding="utf-8-sig", newline="")))
print("texts:", len(idx), "| by kind:", {k: sum(1 for r in idx if r["kind"] == k) for k in sorted({r["kind"] for r in idx})})
WORDS = dict(strongly_condemns=r"strongly condemn", condemns=r"condemn", deplores=r"deplor", regrets=r"regret", concern=r"concern",
             urges=r"\burge", calls_on=r"calls? (?:up)?on|calls for", expects=r"\bexpect", welcomes=r"welcom", solidarity=r"solidarity",
             sanctions=r"sanction|restrictive measure|listing", dialogue=r"dialogue|negotiat", de_escalation=r"de-?escalat",
             airspace=r"air ?space", sovereignty=r"sovereign|territorial integrity", aegean_eastmed=r"aegean|eastern mediterranean",
             greece=r"greece|greek", cyprus=r"cyprus|cypriot|varosha", hybrid=r"hybrid|sabotage|critical infrastructure|undersea")
rows = []
for r in idx:
    raw = open(os.path.join(P, r["file"]), encoding="utf-8").read().split("-" * 70, 1)[1]
    raw = re.sub(r"\nEUCO(?: [A-Z]+)? \d+/\d+\s*\n+\s*\d+\s*\n+\s*EN\s*\n", "\n", raw)  # page footers
    raw = re.sub(r"\nConclusions [–-] [^\n]+\n", "\n", raw)                             # running heads
    parts = re.split(r"\n\s*(?:\d{1,3}\.|[IVX]{1,4}\.)\s*\n", raw)
    for n, p in enumerate(parts):
        t = re.sub(r"\s+", " ", p).strip()
        if len(t) < 60:
            continue
        tur, rus = bool(re.search(r"Turk|Türk", t)), bool(re.search(r"Russia|Belarus", t))
        if not (tur or rus):
            continue
        low = t.lower()
        row = dict(date=r["date"], document=r["document"], kind=r["kind"], names_turkiye=int(tur), names_russia_or_belarus=int(rus))
        row.update({k: int(bool(re.search(v, low))) for k, v in WORDS.items()})
        row["condemns"] = int(row["condemns"] and not row["strongly_condemns"]) if False else row["condemns"]
        row["paragraph"] = t[:1500]
        row["file"] = r["file"]
        rows.append(row)
rows.sort(key=lambda r: (r["date"], r["document"]))
with open(os.path.join(D, "euco_paragraphs_turkiye_russia.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
tur = [r for r in rows if r["names_turkiye"]]
rus = [r for r in rows if r["names_russia_or_belarus"] and not r["names_turkiye"]]
print("paragraphs naming Türkiye:", len(tur), "in", len({r["document"] for r in tur}), "texts | naming Russia or Belarus (not Türkiye):", len(rus),
      "in", len({r["document"] for r in rus}), "texts")


def share(group, k):
    return "%3d (%2.0f%%)" % (sum(r[k] for r in group), 100 * sum(r[k] for r in group) / max(1, len(group)))


print("%-20s %-12s %-12s" % ("word in paragraph", "Türkiye", "Russia/Belarus"))
for k in WORDS:
    print("%-20s %-12s %-12s" % (k, share(tur, k), share(rus, k)))
tgc = [r for r in tur if r["greece"] or r["cyprus"] or r["aegean_eastmed"]]
print("\nTürkiye paragraphs that also name Greece, Cyprus, the Aegean or the Eastern Mediterranean:", len(tgc), "in", len({r["document"] for r in tgc}), "texts")
print("  of those, with the word airspace:", sum(r["airspace"] for r in tgc), "| condemn:", sum(r["condemns"] for r in tgc), "| deplore:", sum(r["deplores"] for r in tgc),
      "| concern:", sum(r["concern"] for r in tgc), "| solidarity:", sum(r["solidarity"] for r in tgc), "| sanctions or listings:", sum(r["sanctions"] for r in tgc))
print("\nevery paragraph with the word airspace:")
for r in rows:
    if r["airspace"]:
        who = ("Türkiye " if r["names_turkiye"] else "") + ("Russia/Belarus" if r["names_russia_or_belarus"] else "")
        i = r["paragraph"].lower().find("airspace")
        print("  ", r["date"], r["document"], "|", who, "|", r["paragraph"][max(0, i - 150): i + 110])
by = {}
for r in rows:
    y = r["date"][:4]
    b = by.setdefault(y, dict(year=y, turkiye_paragraphs=0, turkiye_condemn=0, turkiye_deplore=0, turkiye_concern=0, turkiye_solidarity=0, turkiye_airspace=0,
                              russia_paragraphs=0, russia_condemn=0, russia_airspace=0, russia_hybrid=0))
    if r["names_turkiye"]:
        b["turkiye_paragraphs"] += 1
        for k, c in (("condemns", "turkiye_condemn"), ("deplores", "turkiye_deplore"), ("concern", "turkiye_concern"), ("solidarity", "turkiye_solidarity"), ("airspace", "turkiye_airspace")):
            b[c] += r[k]
    elif r["names_russia_or_belarus"]:
        b["russia_paragraphs"] += 1
        for k, c in (("condemns", "russia_condemn"), ("airspace", "russia_airspace"), ("hybrid", "russia_hybrid")):
            b[c] += r[k]
texts_by_year = {}
for r in idx:
    texts_by_year[r["date"][:4]] = texts_by_year.get(r["date"][:4], 0) + 1
out = [dict(texts=texts_by_year.get(y, 0), **by[y]) for y in sorted(by)]
with open(os.path.join(D, "euco_summary_by_year.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["year", "texts"] + [k for k in out[0] if k not in ("year", "texts")])
    w.writeheader()
    w.writerows(out)
print("\nby year (texts | Türkiye paragraphs: condemn, deplore, concern, solidarity, airspace | Russia paragraphs: condemn, airspace, hybrid)")
for o in out:
    print("  %s  %2d | %2d: %d %d %d %d %d | %3d: %d %d %d" % (o["year"], o["texts"], o["turkiye_paragraphs"], o["turkiye_condemn"], o["turkiye_deplore"], o["turkiye_concern"],
                                                               o["turkiye_solidarity"], o["turkiye_airspace"], o["russia_paragraphs"], o["russia_condemn"], o["russia_airspace"], o["russia_hybrid"]))
