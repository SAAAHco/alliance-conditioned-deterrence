"""List every English page of the EU's external action service (EEAS) about Türkiye, Greece or Cyprus,
and read the statements among them, to replace ad hoc searches.

Usage: python -I build_eeas_index.py <project_dir> [--read]

Step 1 reads the EEAS sitemap and keeps the English pages under /eeas/ whose address names Türkiye,
Greece, the Aegean, Cyprus or the Eastern Mediterranean. Written to data/eeas_pages_index.csv.
Step 2 (--read) reads each kept page that is a statement, declaration or set of remarks, saves its text
under sources_web/eeas/ and records its date and what it mentions. Written to
data/eeas_statements_turkiye.csv. Pages are asked for one at a time, three seconds apart.
"""
import csv
import datetime
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
UA = {"User-Agent": "python-requests (academic source reader)"}
IDX = os.path.join(P, "data", "eeas_pages_index.csv")
PAUSE = float(sys.argv[sys.argv.index("--pause") + 1]) if "--pause" in sys.argv else 3  # seconds between pages; the site throttles after about 35 pages at 3
TOPIC = re.compile(r"t(?:u|%C3%BC|ü)rk|greece|greek|aegean|cyprus|cypriot|varosha|eastern-mediterranean|east-med", re.I)
STMT = re.compile(r"statement|declaration|remarks|spokesperson|high-representative|hrvp|press-release|press-statement", re.I)

if not os.path.exists(IDX):
    index = requests.get("https://www.eeas.europa.eu/sitemap.xml", headers=UA, timeout=120).text
    pages = re.findall(r"<loc>([^<]+)</loc>", index)
    rows, total = [], 0
    for pg in pages:
        x = requests.get(pg.replace("&amp;", "&"), headers=UA, timeout=180).text
        for loc, mod in re.findall(r"<url>\s*<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]+)</lastmod>)?", x):
            total += 1
            m = re.match(r"https://www\.eeas\.europa\.eu/eeas/([^/?#]+)_en$", loc)
            if m and TOPIC.search(m.group(1)):
                slug = m.group(1)
                rows.append(dict(url=loc, slug=slug, last_modified=(mod or "")[:10], looks_like_statement=int(bool(STMT.search(slug)))))
        time.sleep(1)
    rows.sort(key=lambda r: r["slug"])
    with open(IDX, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("sitemap addresses:", total, "| English /eeas/ pages on Türkiye, Greece or Cyprus:", len(rows),
          "| of which statements by their address:", sum(r["looks_like_statement"] for r in rows))
rows = list(csv.DictReader(open(IDX, encoding="utf-8-sig", newline="")))
print("index:", len(rows), "pages;", sum(int(r["looks_like_statement"]) for r in rows), "look like statements")

if "--read" in sys.argv:
    OUT = os.path.join(P, "sources_web", "eeas")
    os.makedirs(OUT, exist_ok=True)
    out = []
    for r in rows:
        if r["looks_like_statement"] != "1":
            continue
        name = re.sub(r"[^A-Za-z0-9_-]+", "-", r["slug"])[:110] + ".txt"
        path = os.path.join(OUT, name)
        if os.path.exists(path):
            raw = open(path, encoding="utf-8").read()
            title = re.search(r"TITLE: (.*)", raw).group(1)
            text = raw.split("-" * 70, 1)[1]
        else:
            try:
                resp = requests.get(r["url"], headers=UA, timeout=60)
                if resp.status_code in (429, 503):  # the site asks clients to slow down: wait once, then move on
                    time.sleep(90)
                    resp = requests.get(r["url"], headers=UA, timeout=60)
            except Exception:
                continue
            time.sleep(PAUSE)
            if resp.status_code != 200:
                out.append(dict(url=r["url"], file="", date="", title="", status=resp.status_code))
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else ""
            for t in soup(["script", "style", "noscript", "svg"]):
                t.decompose()
            main = soup.find("main") or soup.body or soup
            text = re.sub(r"\n{3,}", "\n\n", main.get_text("\n", strip=True))
            with open(path, "w", encoding="utf-8") as g:
                g.write("SOURCE: %s\nREAD (UTC): %s\nTITLE: %s\nNOTE: EEAS page on Türkiye, Greece or Cyprus, from the complete listing\nHOW: request, html\n%s\n"
                        % (r["url"], datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), title, "-" * 70))
                g.write(text + "\n")
        m = re.search(r"\b(\d{2})\.(\d{2})\.(\d{4})\b", text[:1500])
        low = text.lower()
        out.append(dict(url=r["url"], file="sources_web/eeas/" + name, date="%s-%s-%s" % (m.group(3), m.group(2), m.group(1)) if m else "", title=title[:160],
                        status=200, mentions_turkiye=int(bool(re.search(r"t[uü]rk", low))), mentions_greece=int(bool(re.search(r"greece|greek|aegean", low))),
                        mentions_cyprus=int("cyprus" in low or "varosha" in low), mentions_airspace=int("airspace" in low or "overflight" in low),
                        mentions_territorial_waters=int("territorial waters" in low or "territorial sea" in low),
                        mentions_sovereignty=int("sovereign" in low), mentions_libya_memorandum=int("libya" in low and "memorandum" in low),
                        mentions_drilling=int("drilling" in low), condemn=int("condemn" in low), concern=int("concern" in low)))
    keys = ["url", "file", "date", "title", "status", "mentions_turkiye", "mentions_greece", "mentions_cyprus", "mentions_airspace",
            "mentions_territorial_waters", "mentions_sovereignty", "mentions_libya_memorandum", "mentions_drilling", "condemn", "concern"]
    out.sort(key=lambda d: d.get("date", ""))
    with open(os.path.join(P, "data", "eeas_statements_turkiye.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for d in out:
            w.writerow({k: d.get(k, "") for k in keys})
    ok = [d for d in out if d["status"] == 200]
    tg = [d for d in ok if d["mentions_turkiye"] and d["mentions_greece"]]
    print("statements read:", len(ok), "of", len(out))
    print("  naming Türkiye and Greece:", len(tg), "| of those mentioning airspace or overflights:", sum(d["mentions_airspace"] for d in tg),
          "| territorial waters:", sum(d["mentions_territorial_waters"] for d in tg))
    for d in ok:
        if d["mentions_airspace"] and d["mentions_turkiye"]:
            print("   airspace:", d["date"], "|", d["title"][:100])
