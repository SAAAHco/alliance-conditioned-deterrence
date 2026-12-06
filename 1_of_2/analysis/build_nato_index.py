"""Complete lists of what NATO has published, to replace ad hoc searches.

Usage: python -I build_nato_index.py <project_dir>

1. Every official text, from the listing service behind nato.int's "Official texts" page (title, date,
   description, address). Written to data/nato_official_texts_index.csv.
2. Every news item and transcript since 2015, from nato.int's sitemap (date and title as carried in the
   address). Written to data/nato_news_index.csv.
3. For each dated incident in data/incidents.csv, every NATO item of the following 30 days whose title
   names the target state or the actor. Written to data/systematic_search_nato.csv.

A title search cannot see a remark made inside a press conference; it can show whether NATO issued any
text about an incident.
"""
import csv
import datetime
import os
import re
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
UA = {"User-Agent": "python-requests (academic source reader)"}
BASE = "https://www.nato.int"
LIST = BASE + "/content/nato/en/about-us/official-texts-and-resources/official-texts/jcr:content/root/container/general_search.search.json"
MON = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}


def iso(s):
    m = re.match(r"(\d{1,2}) (\w+) (\d{4})", s or "")
    return "%s-%02d-%02d" % (m.group(3), MON[m.group(2)], int(m.group(1))) if m and m.group(2) in MON else ""


def flags(t):
    t = t.lower()
    return dict(mentions_russia=int(bool(re.search(r"russia|kremlin|belarus", t))),
                mentions_turkiye=int(bool(re.search(r"t[uü]rk", t))),
                mentions_greece=int(bool(re.search(r"greece|greek|hellenic|aegean", t))),
                mentions_cyprus_eastmed=int(bool(re.search(r"cyprus|eastern mediterranean", t))),
                mentions_airspace_hybrid=int(bool(re.search(r"airspace|air space|incursion|drone|hybrid|sabotage|cyber|undersea|cable|violation", t))))


# ---- 1. official texts
texts, page = [], 1
while True:
    r = requests.get(LIST, headers=UA, timeout=60, params=dict(searchText="", searchType="wcm", sortBy="dateDesc", pageSize="100", page=str(page),
                                                               urlTags="", selectedTagsFilter="", languages="", startDate="", endDate=""))
    j = r.json()
    for p in j["pages"]:
        title = (p.get("title") or "").strip()
        row = dict(date=iso(p.get("pageDate", "")), title=title, page_type=p.get("pageType", ""),
                   is_council_statement=int(bool(re.search(r"north atlantic council", title, re.I) and re.search(r"statement|declaration", title, re.I))),
                   url=BASE + (p.get("link") or "").split("?")[0], description=re.sub(r"\s+", " ", p.get("description") or "")[:300])
        row.update(flags(title + " " + row["description"]))
        texts.append(row)
    if page >= j["numberOfPages"]:
        break
    page += 1
    time.sleep(1)
texts.sort(key=lambda x: x["date"], reverse=True)
with open(os.path.join(P, "data", "nato_official_texts_index.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(texts[0].keys()))
    w.writeheader()
    w.writerows(texts)
print("official texts:", len(texts), "(listing says %d)" % j["numberOfResults"])

# ---- 2. news and transcripts from the sitemap
sm = requests.get(BASE + "/sitemap.xml", headers=UA, timeout=180).text
news = []
for u in re.findall(r"<loc>([^<]+)</loc>", sm):
    m = re.match(BASE + r"/en/news-and-events/(articles|events)/([\w-]+)/(\d{4})/(\d\d)/(\d\d)/([^/?]+)$", u)
    if m and int(m.group(3)) >= 2015:
        title = m.group(6).replace("-", " ")
        row = dict(date="%s-%s-%s" % m.group(3, 4, 5), kind=m.group(2), title=title, url=u)
        row.update(flags(title))
        news.append(row)
news.sort(key=lambda x: x["date"], reverse=True)
with open(os.path.join(P, "data", "nato_news_index.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(news[0].keys()))
    w.writeheader()
    w.writerows(news)
print("news items and transcripts since 2015:", len(news))

# ---- 3. window search for each dated incident
TERMS = {"Greece": r"greece|greek|hellenic|aegean", "Cyprus": r"cyprus|cypriot", "Turkey": r"t[uü]rk", "Estonia": r"estonia", "Lithuania": r"lithuania",
         "Poland": r"poland|polish", "Romania": r"romania", "Denmark": r"denmark|danish|copenhagen", "Finland": r"finland|finnish|baltic sea|undersea|cable",
         "United Kingdom": r"united kingdom|britain|british|yantar", "Ireland": r"ireland|irish", "France": r"france|french|baltic sea",
         "Russia": r"russia|kremlin", "Belarus": r"belarus|balloon"}
inc = list(csv.DictReader(open(os.path.join(P, "data", "incidents.csv"), encoding="utf-8-sig", newline="")))
hits, summary = [], []
for row in inc:
    try:
        d0 = datetime.date.fromisoformat(row["date_start"])
    except ValueError:
        continue
    keys = [k for k in TERMS if k in row["target"] or k in row["actor"]]
    pat = re.compile("|".join(TERMS[k] for k in keys), re.I)
    n = dict(official=0, council=0, news=0)
    for src, items in (("NATO official text", texts), ("NATO news or transcript", news)):
        for it in items:
            if not it["date"]:
                continue
            dd = (datetime.date.fromisoformat(it["date"]) - d0).days
            if 0 <= dd <= 30 and pat.search(it["title"]):
                hits.append(dict(incident_id=row["incident_id"], incident_date=row["date_start"], target=row["target"], actor=row["actor"], source=src,
                                 kind=it.get("page_type") or it.get("kind"), date=it["date"], days_after=dd, title=it["title"], url=it["url"]))
                n["official" if src.startswith("NATO official") else "news"] += 1
                n["council"] += it.get("is_council_statement", 0)
    summary.append((row["incident_id"], row["date_start"], row["actor"][:22], row["target"][:22], n["official"], n["council"], n["news"]))
with open(os.path.join(P, "data", "systematic_search_nato.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(hits[0].keys()))
    w.writeheader()
    w.writerows(hits)
print("\nNATO items in the 30 days after each incident whose title names the target or the actor")
print("%-5s %-11s %-23s %-23s %8s %8s %8s" % ("id", "date", "actor", "target", "official", "council", "news"))
for s in summary:
    print("%-5s %-11s %-23s %-23s %8d %8d %8d" % s)

# ---- overall counts since 2015
recent = [t for t in texts if t["date"] >= "2015-01-01"]
cs = [t for t in recent if t["is_council_statement"]]
print("\nofficial texts since 2015:", len(recent), "| Council statements and declarations:", len(cs))
print("  Council statements naming Russia or Belarus:", sum(t["mentions_russia"] for t in cs))
print("  Council statements naming Türkiye:", sum(t["mentions_turkiye"] for t in cs), "| naming Greece or the Aegean:", sum(t["mentions_greece"] for t in cs),
      "| naming Cyprus or the Eastern Mediterranean:", sum(t["mentions_cyprus_eastmed"] for t in cs))
for t in recent:
    if t["mentions_greece"] or t["mentions_cyprus_eastmed"] or (t["mentions_turkiye"] and t["is_council_statement"]):
        print("   ", t["date"], "|", t["title"][:110])
gt = [x for x in news if x["mentions_greece"] and x["mentions_turkiye"]]
print("\nnews items and transcripts since 2015 whose title names both Greece and Türkiye:", len(gt))
for x in gt:
    print("   ", x["date"], x["kind"], "|", x["title"][:110])
dc = [x for x in news if re.search(r"de ?confliction", x["title"])]
print("items with 'de-confliction' in the title:", len(dc))
for x in dc:
    print("   ", x["date"], x["kind"], "|", x["title"][:110])
