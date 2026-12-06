"""Headlines in the eight days from each event of the larger set, from Al Jazeera's daily sitemaps.

Usage: python -I event_headlines.py <project_dir>

For every row of data/events_russian_airspace.csv, and for the 19 days on which GEETHA recorded ten or more
Turkish overflights, the script counts the headlines of days 0 to 7 that name the target state together with
the actor or the act. Written to data/events_headlines_aljazeera.csv. One outlet and strict matching: a
thin measure of relative attention.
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
D = os.path.join(P, "data")
UA = {"User-Agent": "python-requests (academic source reader)"}
TARGET = {"Estonia": r"estonia|estonian", "Finland": r"finland|finnish", "Hungary": r"hungary|hungarian", "Latvia": r"latvia|latvian", "Lithuania": r"lithuania|lithuanian",
          "Norway": r"norway|norwegian", "Poland": r"poland|polish", "Romania": r"romania|romanian", "Turkey": r"turkey|turkish|turkiye", "Greece": r"greece|greek|aegean"}
RUS = r"russia|russian|putin|kremlin|nato|drones?|missiles?|airspace|jets?|incursion"
TUR = r"turkey|turkish|turkiye|erdogan|airspace|jets?|overflights?|incursion"
cache = {}


def day_slugs(d):
    if d not in cache:
        url = "https://www.aljazeera.com/sitemap.xml?yyyy=%d&mm=%02d&dd=%02d" % (d.year, d.month, d.day)
        items = []
        for attempt in range(2):
            try:
                r = requests.get(url, headers=UA, timeout=40)
                if r.status_code == 200:
                    items = re.findall(r"<loc>([^<]+)</loc>", r.text)
                    break
            except Exception:
                pass
            time.sleep(3)
        time.sleep(0.5)
        cache[d] = [u.rsplit("/", 1)[1].lower() for u in items if "/%d/%d/%d/" % (d.year, d.month, d.day) in u]
    return cache[d]


units = [dict(unit_id=r["event_id"], date=r["date"], target=r["target"], actor="Russia") for r in csv.DictReader(open(os.path.join(D, "events_russian_airspace.csv"), encoding="utf-8-sig", newline=""))]
for k, r in enumerate(csv.DictReader(open(os.path.join(D, "severe_days_responses.csv"), encoding="utf-8-sig", newline="")), 1):
    units.append(dict(unit_id="S%02d" % k, date=r["date"], target="Greece", actor="Turkey"))
TODAY = datetime.date(2026, 11, 30)
out = []
for u in units:
    d0 = datetime.date.fromisoformat(u["date"])
    if d0.year < 2014:
        continue
    n, first, heads = 0, "", []
    for k in range(8):
        d = d0 + datetime.timedelta(days=k)
        if d > TODAY:
            break
        for slug in day_slugs(d):
            w = lambda pat: re.search(r"(?:^|-)(?:%s)(?:-|$)" % pat, slug)
            if w(TARGET[u["target"]]) and w(RUS if u["actor"] == "Russia" else TUR):
                n += 1
                first = k if first == "" else first
                heads.append(slug.replace("-", " ")[:90])
    out.append(dict(unit_id=u["unit_id"], date=u["date"], target=u["target"], actor=u["actor"], headlines_days_0_to_7=n, first_headline_day=first, headlines=" || ".join(heads[:6])))
    if len(out) % 20 == 0:
        print(len(out), "of", len(units), "done", flush=True)
with open(os.path.join(D, "events_headlines_aljazeera.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
print("wrote events_headlines_aljazeera.csv", len(out), "| with a headline:", sum(1 for o in out if o["headlines_days_0_to_7"]), "| days read:", len(cache))
