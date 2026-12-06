"""List the Estonian Defence Forces' own notices of airspace violations and save them as text.

Usage: python -I collect_estonia_official.py <project_dir>

The Defence Forces (mil.ee) announce each violation of the Estonian air border in a short notice, in
Estonian and often in English. The site's search pages are read for several words; every notice whose
address speaks of the air border or airspace being violated is kept, read once, saved under
sources_web/mil_ee/ and listed in data/estonia_official_violation_notices.csv with the details a pattern
search can find. The patterns only suggest values: events are confirmed by reading the saved text.
"""
import csv
import datetime
import os
import re
import sys
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
OUT = os.path.join(P, "sources_web", "mil_ee")
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "python-requests (academic source reader)"}
QUERIES = [("", "õhupiiri"), ("", "õhuruumi"), ("", "rikkus Eesti õhupiiri"), ("", "õhupiiririkkumine"), ("en/", "airspace"), ("en/", "violated Estonian airspace"),
           ("en/", "air border")]
links = {}
for lang, q in QUERIES:
    for page in range(1, 60):
        url = "https://mil.ee/%s%s?s=%s" % (lang, "" if page == 1 else "page/%d/" % page, urllib.parse.quote(q))
        try:
            r = requests.get(url, headers=UA, timeout=60)
        except Exception:
            break
        time.sleep(0.4)
        got = set(re.findall(r'href="(https://mil\.ee/(?:en/)?(?:news|uudised)/[^"]+)"', r.text)) if r.status_code == 200 else set()
        new = [u for u in got if u not in links]
        for u in got:
            links[u] = q
        if r.status_code != 200 or not got or (page > 1 and not new):
            break
    print("%-4s %-28s pages read %2d | links so far %d" % (lang or "et", q, page, len(links)), flush=True)
KEEP = re.compile(r"ohupiiri|ohuruumi|airspace|air-border", re.I)
VIOL = re.compile(r"rikkus|rikkusid|rikkumi|violat|breach|incursion", re.I)
cand = sorted(u for u in links if KEEP.search(u) and VIOL.search(u))
print("notices whose address speaks of a violation:", len(cand))
ET = "jaanuar veebruar märts aprill mai juuni juuli august september oktoober november detsember".split()
EN = "january february march april may june july august september october november december".split()
rows = []
for u in cand:
    slug = u.rstrip("/").rsplit("/", 1)[1]
    path = os.path.join(OUT, slug[:120] + ".txt")
    if os.path.exists(path):
        raw = open(path, encoding="utf-8").read()
        title = re.search(r"TITLE: (.*)", raw).group(1)
        text = raw.split("-" * 70, 1)[1]
    else:
        try:
            r = requests.get(u, headers=UA, timeout=60)
        except Exception:
            continue
        time.sleep(0.4)
        if r.status_code != 200:
            continue
        soup = BeautifulSoup(r.text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else slug
        for t in soup(["script", "style", "noscript", "svg"]):
            t.decompose()
        main = soup.find("main") or soup.find("article") or soup.body or soup
        text = re.sub(r"\n{3,}", "\n\n", main.get_text("\n", strip=True))
        with open(path, "w", encoding="utf-8") as g:
            g.write("SOURCE: %s\nREAD (UTC): %s\nTITLE: %s\nNOTE: Estonian Defence Forces notice of an airspace violation\nHOW: request, html\n%s\n"
                    % (u, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), title, "-" * 70))
            g.write(text + "\n")
    flat = re.sub(r"\s+", " ", text)
    m = re.search(r"\b(\d{1,2})\.\s*(%s)\s*(\d{4})" % "|".join(ET + EN), flat, re.I)
    date = ""
    if m:
        mon = m.group(2).lower()
        date = "%s-%02d-%02d" % (m.group(3), (ET.index(mon) if mon in ET else EN.index(mon)) + 1, int(m.group(1)))
    body = flat[:1800]
    ac = sorted(set(x.upper().replace(" ", "-") for x in re.findall(r"\b(?:Il|IL|An|AN|Su|SU|Tu|TU|Mi|MI|MiG|MIG|Be|BE)[- ]?\d{1,3}[A-Z]?\b", body)))
    dur = re.search(r"(alla (?:ühe )?minuti|vähem kui minuti|umbes (?:ühe |\w+ )?minuti|ligi(?:kaudu)? (?:ühe |\w+ )?minuti|\d+ minuti\w*|\w+ minutit|less than (?:a|one) minute|under a minute|"
                    r"(?:approximately|about|around|nearly)?\s*(?:one|two|three|four|five|\d+)\s*minutes?|\d+ seconds?|\d+ sekundi\w*)", body, re.I)
    rows.append(dict(date=date, language="en" if "/en/" in u else "et", title=title.split(" – ")[0].split(" | ")[0][:110], aircraft="; ".join(ac),
                     duration_phrase=dur.group(0).strip() if dur else "", plural=int(bool(re.search(r"rikkusid|lennukid|hävitajad|aircrafts?\b.*\bviolated|fighters|jets", slug + " " + body[:300], re.I))),
                     vaindloo=int("vaindloo" in flat.lower()), no_flight_plan=int(bool(re.search(r"lennuplaan\w* puudus|ei olnud lennuplaani|did not have flight plans?|no flight plan", flat, re.I))),
                     transponder_off=int(bool(re.search(r"transpond\w+ (?:oli|olid)?\s*välja lülitatud|väljalülitatud transpond|transponders? (?:was|were) (?:switched|turned) off", flat, re.I))),
                     summoned=int(bool(re.search(r"välisministeerium|summon|Ministry of Foreign Affairs", flat, re.I))),
                     russia=int(bool(re.search(r"Venemaa|Vene |Russia", flat))), file="sources_web/mil_ee/" + slug[:120] + ".txt", url=u))
rows.sort(key=lambda r: (r["date"], r["language"]))
with open(os.path.join(P, "data", "estonia_official_violation_notices.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("notices saved:", len(rows), "| naming Russia:", sum(r["russia"] for r in rows))
print("by year and language:", {y: (sum(1 for r in rows if r["date"][:4] == y and r["language"] == "et"), sum(1 for r in rows if r["date"][:4] == y and r["language"] == "en"))
                                for y in sorted({r["date"][:4] for r in rows})})
