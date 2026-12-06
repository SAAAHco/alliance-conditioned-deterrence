"""List every ERR News report of a Russian violation of Estonian airspace, and save the reports as text.

Usage: python -I collect_estonia_events.py <project_dir>

ERR is Estonia's public broadcaster. The listing service behind its own search page is asked for several
phrases; every report whose headline is about an airspace violation is kept, its page is read once and saved
under sources_web/err/, and one line per report goes to data/err_airspace_reports.csv with the details a
pattern search can find (aircraft, number, duration, place, summons, the running count for the year).
The patterns only suggest values: events are confirmed by reading the saved text.
"""
import csv
import datetime
import json
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
OUT = os.path.join(P, "sources_web", "err")
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "python-requests (academic source reader)"}
API = "https://news.err.ee/api/search/getContents/"
PHRASES = ["airspace violated", "violated Estonian airspace", "violates Estonian airspace", "airspace violation", "breaches Estonia's airspace",
           "breached Estonian airspace", "violation of Estonian airspace", "Vaindloo", "entered Estonian airspace", "airspace incursion"]
found = {}
for ph in PHRASES:
    offset = 0
    while True:
        opts = dict(total=0, page=offset // 50 + 1, limit=50, offset=offset, phrase=ph, publicStart="", publicEnd="", timeFromSchedule=False, types=[])
        try:
            j = requests.get(API, headers=UA, params={"options": json.dumps(opts)}, timeout=60).json()
        except Exception as e:
            print("listing failed for", ph, str(e)[:60])
            break
        cs = j.get("contents", [])
        for c in cs:
            found[c["id"]] = c
        offset += 50
        time.sleep(0.5)
        if not cs or offset >= min(j.get("totalFound", 0), 400):
            break
    print("%-32s total %5s | collected so far %d" % (ph, j.get("totalFound"), len(found)), flush=True)
one = next(iter(found.values()))
print("fields of a listing entry:", sorted(one.keys())[:40])

HEAD = re.compile(r"airspace|air space|vaindloo|air border|incursion", re.I)
rows = []
for cid, c in sorted(found.items(), key=lambda kv: kv[1].get("publicStart", 0)):
    head = c.get("heading", "")
    if not HEAD.search(head):
        continue
    when = datetime.datetime.fromtimestamp(int(c.get("publicStart", 0)), datetime.timezone.utc)
    url = c.get("canonicalUrl") or c.get("url") or "https://news.err.ee/%s" % cid
    if url.startswith("//"):
        url = "https:" + url
    path = os.path.join(OUT, "%s.txt" % cid)
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read().split("-" * 70, 1)[1]
    else:
        try:
            r = requests.get(url, headers=UA, timeout=60)
        except Exception:
            continue
        time.sleep(0.5)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        for t in soup(["script", "style", "noscript", "svg"]):
            t.decompose()
        main = soup.find("article") or soup.find("main") or soup.body or soup
        text = re.sub(r"\n{3,}", "\n\n", main.get_text("\n", strip=True))
        with open(path, "w", encoding="utf-8") as g:
            g.write("SOURCE: %s\nREAD (UTC): %s\nTITLE: %s\nNOTE: ERR News report on an airspace violation, published %s\nHOW: request, html\n%s\n"
                    % (r.url, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), head, when.strftime("%Y-%m-%d"), "-" * 70))
            g.write(text + "\n")
    flat = re.sub(r"\s+", " ", text)
    body = flat[:2500]
    ac = sorted(set(m.upper().replace(" ", "-") for m in re.findall(r"\b(?:Il|IL|An|AN|Su|SU|Tu|TU|Mi|MI|MiG|MIG|Be|BE)[- ]?\d{1,3}[A-Z]?\b", body)))
    num = re.search(r"\b(one|two|three|four|five|six|a pair of|pair of)\b[^.]{0,40}(?:aircraft|planes?|jets?|fighters?|helicopters?)", body, re.I)
    dur = re.search(r"(less than (?:a|one) minute|under a minute|(?:about|approximately|around|nearly|almost|for|some)?\s*(?:a|one|two|three|four|five|\d+)(?:\.\d+)?\s*(?:minutes?|seconds?)|for a total of \d+ minutes)", body, re.I)
    nth = re.search(r"(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th))\s+(?:such\s+)?(?:airspace\s+)?(?:violation|incursion|breach)[^.]{0,60}(?:this year|of the year|in \d{4})", body, re.I)
    rows.append(dict(published=when.strftime("%Y-%m-%d"), id=cid, heading=head, aircraft="; ".join(ac), number_phrase=num.group(0)[:60] if num else "",
                     duration_phrase=dur.group(0).strip()[:40] if dur else "", vaindloo=int("vaindloo" in flat.lower()),
                     transponder_off=int(bool(re.search(r"transponders? (?:was|were)?\s*(?:switched |turned )?off|without[^.]{0,30}transponder", flat, re.I))),
                     no_flight_plan=int(bool(re.search(r"no flight plan|without a flight plan|not (?:filed|presented|submitted) a flight plan|flight plan had not", flat, re.I))),
                     summoned=int(bool(re.search(r"summon", flat, re.I))), running_count_phrase=nth.group(0)[:70] if nth else "",
                     names_russia=int(bool(re.search(r"russia", flat, re.I))), file="sources_web/err/%s.txt" % cid, url=url))
with open(os.path.join(P, "data", "err_airspace_reports.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("reports with an airspace headline:", len(rows), "| by year:", {y: sum(1 for r in rows if r["published"][:4] == y) for y in sorted({r["published"][:4] for r in rows})})
