"""Save the text of web pages listed in a file, so nothing has to be fetched twice.

Usage: python -I fetch_pages.py <list.tsv> <out_dir> [--force]

The list has three columns without a header, separated by a tab or by " | ": id, url, note. For every id
not yet saved, the page is requested once, its visible text is written to <out_dir>/<id>.txt under a short
header (address, time read, title), and one line is added to <out_dir>/manifest.csv. PDF files are
converted with pdftotext and only the text is kept.

A site that refuses the request is recorded with its status and left alone: the script does not retry
through another service and never tries to get past a bot check. Pages that were read in a browser or
through an official data service and saved by hand are listed too, as long as they carry the same header.
"""
import csv
import datetime
import os
import re
import subprocess
import sys
import tempfile
import time

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8")
LIST, OUT = sys.argv[1], sys.argv[2]
FORCE = "--force" in sys.argv
MAN = os.path.join(OUT, "manifest.csv")
FIELDS = ["id", "url", "final_url", "status", "content_type", "bytes", "text_chars", "title", "read_utc", "how", "note"]
UA = {"User-Agent": "python-requests (academic source reader)", "Accept-Language": "en"}
BLOCK_PAGES = ("just a moment", "human verification", "confirm you are human", "attention required", "access denied",
               "browser check", "security verification")


def html_to_text(html):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for t in soup(["script", "style", "noscript", "svg", "template", "iframe"]):
        t.decompose()
    body = soup.body or soup
    main = soup.find("main") or soup.find("article")
    if main and len(main.get_text(" ", strip=True)) >= 400:
        body = main
    else:
        for t in body.find_all(["nav", "header", "footer"]):
            t.decompose()
    text = body.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # nato.int puts its account form (with a list of every country) inside <main>; it is not page content
    cut = "log in with your new password.\nCLOSE\n"
    if cut in text and text.startswith("NATO MULTIMEDIA ACCOUNT"):
        text = text.split(cut, 1)[1]
    return title, text


def biggest_html(obj):
    best, stack = "", [obj]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)
        elif isinstance(o, str) and len(o) > len(best):
            best = o
    return best


def find_title(obj):
    stack = [obj]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            for k in ("title", "docuTitle", "headline"):
                if isinstance(o.get(k), str) and o[k].strip():
                    return o[k].strip()
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)
    return ""


def extract(r):
    """Return (title, text, how) for a successful response; empty text if it is a block page."""
    ct = r.headers.get("content-type", "").lower()
    if ct.startswith("application/pdf") or r.content[:5] == b"%PDF-":
        with tempfile.TemporaryDirectory() as td:
            pdf, txt = os.path.join(td, "doc.pdf"), os.path.join(td, "doc.txt")
            with open(pdf, "wb") as g:
                g.write(r.content)
            subprocess.run(["pdftotext", "-enc", "UTF-8", pdf, txt], check=True)
            text = open(txt, encoding="utf-8", errors="replace").read()
        return text.strip().split("\n")[0][:150], text, "pdf to text"
    if "json" in ct:
        obj = r.json()
        return find_title(obj), html_to_text(biggest_html(obj))[1], "json"
    r.encoding = r.apparent_encoding if (r.encoding or "").lower() in ("iso-8859-1", "") else r.encoding
    title, text = html_to_text(r.text)
    if any(b in (title + " " + text[:300]).lower() for b in BLOCK_PAGES) and len(text) < 2500:
        return title, "", "block page"
    return title, text, "html"


done = {}
if os.path.exists(MAN):
    with open(MAN, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            done[row["id"]] = row
rows = []
with open(LIST, encoding="utf-8-sig") as f:
    for line in f:
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        p = re.split(r"\t| \| ", line)
        rows.append((p[0].strip(), p[1].strip(), p[2].strip() if len(p) > 2 else ""))

ONLY = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
for sid, url, note in rows:
    if ONLY is not None and sid not in ONLY:
        continue
    if sid in done and done[sid]["status"] == "200" and int(done[sid]["text_chars"] or 0) > 200 and not FORCE:
        continue
    # an address that refused once is not asked again unless it is named with --only
    if sid in done and ONLY is None and not FORCE and re.match(r"40[1-6]|429|block", done[sid]["status"]):
        continue
    rec = dict(id=sid, url=url, final_url="", status="", content_type="", bytes=0, text_chars=0, title="",
               read_utc=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), how="request", note=note)
    title, text, src = "", "", url
    try:
        r = requests.get(url, headers=UA, timeout=60)
        rec.update(final_url=r.url, status=str(r.status_code), content_type=r.headers.get("content-type", ""), bytes=len(r.content))
        if r.status_code == 200:
            title, text, how = extract(r)
            rec["how"] = "request, " + how
            src = r.url
    except Exception as e:  # recorded, never fatal: the list goes on
        rec["status"] = "error: " + str(e)[:120]
    if rec["status"] == "200" and not text:
        rec["status"] = "block page"
    time.sleep(0.5)
    rec.update(text_chars=len(text), title=title[:200])
    if text:
        with open(os.path.join(OUT, sid + ".txt"), "w", encoding="utf-8") as g:
            g.write("SOURCE: %s\nREAD (UTC): %s\nTITLE: %s\nNOTE: %s\nHOW: %s\n%s\n" % (src, rec["read_utc"], title, note, rec["how"], "-" * 70))
            g.write(text + "\n")
    done[sid] = rec
    print("%-6s %7s chars  %s  | %s | %s" % (rec["status"][:6], rec["text_chars"], sid, rec["how"][:28], rec["title"][:50]))

# pages read in a browser or through a data service and saved by hand carry the same header; list them too
for name in sorted(os.listdir(OUT)):
    sid = name[:-4]
    if not name.endswith(".txt") or (sid in done and done[sid]["status"] == "200"):
        continue
    head = open(os.path.join(OUT, name), encoding="utf-8").read().split("-" * 70, 1)
    meta = dict(line.split(": ", 1) for line in head[0].strip().split("\n") if ": " in line)
    if "SOURCE" in meta:
        done[sid] = dict(id=sid, url=meta["SOURCE"], final_url=meta["SOURCE"], status="200", content_type="text/html", bytes="",
                         text_chars=len(head[1]) if len(head) > 1 else 0, title=meta.get("TITLE", "")[:200],
                         read_utc=meta.get("READ (UTC)", ""), how=meta.get("HOW", "read in a browser and saved by hand"), note=meta.get("NOTE", ""))

with open(MAN, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    for sid in sorted(done):
        w.writerow({k: done[sid].get(k, "") for k in FIELDS})
ok = sum(1 for v in done.values() if v["status"] == "200")
print("manifest: %d addresses, %d saved as text, %d not readable" % (len(done), ok, len(done) - ok))
