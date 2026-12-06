"""Media attention after each incident, counted from a news outlet's own daily sitemaps.

Usage: python -I media_headlines.py <project_dir>

Al Jazeera English publishes a sitemap for every day, listing that day's articles with the headline in the
address. For each incident the script reads the 31 daily sitemaps from the incident's first day and counts
headlines that name the target state together with the actor, and how many of those also name the act.
One outlet is a thin measure: it shows relative attention across incidents, nothing more. Headline matching
is strict, so an article that covers an incident under another headline is missed.

Written to data/media_headlines_aljazeera.csv (one row per incident) and
data/media_headlines_aljazeera_items.csv (every matching headline).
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
TODAY = datetime.date(2026, 11, 30)
INC = {  # incident: (first day, target words, actor words, act words)
    "T01": ("2022-04-27", r"greece|greek|aegean", r"turkey|turkish|turkiye|erdogan", r"airspace|overflight|jets?|violat|incursion"),
    "T03": ("2026-09-18", r"greece|greek|aegean", r"turkey|turkish|turkiye|erdogan", r"airspace|overflight|jets?|violat|incursion"),
    "T02": ("2026-11-17", r"greece|greek|aegean", r"turkey|turkish|turkiye|erdogan", r"airspace|drones?|jets?|violat|incursion"),
    "T06": ("2024-07-22", r"greece|greek|cyprus|aegean", r"turkey|turkish|turkiye|erdogan", r"cable|interconnector|warships?|navy|survey|kasos"),
    "T08": ("2022-01-15", r"cyprus|cypriot", r"turkey|turkish|turkiye|erdogan", r"survey|vessel|ship|frigate|gas"),
    "T10": ("2022-08-23", r"greece|greek|aegean", r"turkey|turkish|turkiye|erdogan", r"radar|missile|s-?300|jets?|lock"),
    "T12": ("2026-08-15", r"greece|greek|aegean", r"turkey|turkish|turkiye|erdogan", r"marine|parks?|maritime"),
    "T13": ("2026-10-20", r"greece|greek|cyprus", r"turkey|turkish|turkiye|libya|libyan", r"maritime|memorandum|deal|accord|ratif"),
    "R01": ("2025-09-19", r"estonia|estonian", r"russia|russian|putin|kremlin|nato", r"airspace|jets?|migs?|violat|incursion"),
    "R02": ("2025-10-23", r"lithuania|lithuanian", r"russia|russian|putin|kremlin|nato", r"airspace|jets?|violat|incursion"),
    "R03": ("2026-03-18", r"estonia|estonian", r"russia|russian|putin|kremlin|nato", r"airspace|jets?|violat|incursion"),
    "R04": ("2025-09-10", r"poland|polish", r"russia|russian|putin|kremlin|nato", r"drones?|airspace|violat|incursion|shot|shoot"),
    "R05": ("2025-09-13", r"romania|romanian", r"russia|russian|putin|kremlin|nato", r"drones?|airspace|violat|incursion"),
    "R06": ("2025-09-22", r"denmark|danish|copenhagen", r"russia|russian|drones?|nato|hybrid", r"drones?|airport|airspace|attack"),
    "R07": ("2024-12-25", r"finland|finnish|estonia|estonian|baltic", r"russia|russian|shadow|tanker|nato", r"cables?|sabotage|tanker|undersea"),
    "R08": ("2025-01-20", r"britain|british|uk", r"russia|russian|yantar", r"spy|ship|yantar|cables?|undersea"),
    "R09": ("2022-01-24", r"ireland|irish", r"russia|russian", r"naval|navy|exercises?|drills?"),
    "R10": ("2025-01-15", r"france|french", r"russia|russian", r"radar|s-?400|aircraft|plane|baltic"),
    "R14": ("2025-10-04", r"lithuania|lithuanian|vilnius", r"belarus|belarusian|lukashenko|russia", r"balloons?|airport|border"),
    "T15": ("2020-06-24", r"greece|greek|aegean", r"turkey|turkish|turkiye|erdogan", r"airspace|overflight|jets?|violat|incursion"),
}
# a second argument names the incidents to (re)count, comma-separated; the others keep their saved rows
ONLY = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
if ONLY:
    INC = {k: v for k, v in INC.items() if k in ONLY}
cache = {}


def day_items(d):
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
        time.sleep(0.6)
        cache[d] = [u for u in items if re.search(r"/%d/%d/%d/" % (d.year, d.month, d.day), u)]
    return cache[d]


rows, items = [], []
for inc, (first, tw, aw, cw) in INC.items():
    d0 = datetime.date.fromisoformat(first)
    n_days = min(30, (TODAY - d0).days)
    total = both = act = 0
    days_hit = set()
    for k in range(n_days + 1):
        d = d0 + datetime.timedelta(days=k)
        urls = day_items(d)
        total += len(urls)
        for u in urls:
            slug = u.rsplit("/", 1)[1].lower()
            w = lambda pat: re.search(r"(?:^|-)(?:%s)(?:-|$)" % pat, slug)
            if w(tw) and w(aw):
                both += 1
                days_hit.add(k)
                is_act = bool(w(cw))
                act += is_act
                items.append(dict(incident_id=inc, date=d.isoformat(), days_after=k, names_the_act=int(is_act), headline=slug.replace("-", " "), url=u))
    rows.append(dict(incident_id=inc, first_day=first, window_days=n_days + 1, articles_published_by_outlet=total, headlines_naming_target_and_actor=both,
                     of_which_naming_the_act=act, days_with_such_a_headline=len(days_hit), last_day_with_such_a_headline=max(days_hit) if days_hit else ""))
    print("%s %s days %2d | outlet articles %5d | target and actor %3d | naming the act %3d | days %2d | last day %s"
          % (inc, first, n_days + 1, total, both, act, len(days_hit), max(days_hit) if days_hit else "-"), flush=True)
for name, data in (("media_headlines_aljazeera.csv", rows), ("media_headlines_aljazeera_items.csv", items)):
    path = os.path.join(P, "data", name)
    if ONLY and os.path.exists(path):  # keep the saved rows of the incidents not recounted
        data = [r for r in csv.DictReader(open(path, encoding="utf-8-sig", newline="")) if r["incident_id"] not in ONLY] + data
    if not data:
        continue
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
        w.writeheader()
        w.writerows(data)
    print("wrote", name, len(data))
