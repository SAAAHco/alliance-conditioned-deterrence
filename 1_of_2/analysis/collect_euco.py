"""Collect every European Council text of a year range from the Council's public document register.

Usage: python -I collect_euco.py <project_dir> <first_year> <last_year>

European Council documents carry low numbers in the register (EUCO 24/22 is served as ST-24-2022-INIT).
The script asks for numbers 1 to 50 of each year, keeps the documents whose first lines say "European
Council", converts them to text and writes them to <project_dir>/sources_web/euco/ with the usual header.
Agendas and procedural notes are kept out by a look at the first lines. Only the text is kept, not the PDF.
An index of what was kept goes to <project_dir>/data/euco_texts_index.csv.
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

sys.stdout.reconfigure(encoding="utf-8")
P, Y1, Y2 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
OUT = os.path.join(P, "sources_web", "euco")
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "python-requests (academic source reader)"}
MONTHS = "January February March April May June July August September October November December".split()
rows = []
for year in range(Y1, Y2 + 1):
    kept = 0
    for n in range(1, 51):
        url = "https://data.consilium.europa.eu/doc/document/ST-%d-%d-INIT/en/pdf" % (n, year)
        name = "euco_%d_%02d.txt" % (year, n)
        path = os.path.join(OUT, name)
        if os.path.exists(path):
            text = open(path, encoding="utf-8").read().split("-" * 70, 1)[1]
        else:
            try:
                r = requests.get(url, headers=UA, timeout=60)
            except Exception:
                time.sleep(2)
                continue
            time.sleep(0.4)
            if r.status_code != 200 or r.content[:5] != b"%PDF-":
                continue
            with tempfile.TemporaryDirectory() as td:
                pdf, txt = os.path.join(td, "d.pdf"), os.path.join(td, "d.txt")
                open(pdf, "wb").write(r.content)
                subprocess.run(["pdftotext", "-enc", "UTF-8", pdf, txt], check=False)
                text = open(txt, encoding="utf-8", errors="replace").read() if os.path.exists(txt) else ""
        head = re.sub(r"\s+", " ", text[:1500])
        if "European Council" not in head[:400] or re.search(r"agenda|Agenda|Rules of Procedure|Draft guidelines", head[:900]):
            continue
        kind = "conclusions" if re.search(r"[Cc]onclusions", head) else ("statement" if re.search(r"[Ss]tatement|[Dd]eclaration", head) else "other")
        m = re.search(r"Brussels, (\d{1,2}) (%s) (\d{4})" % "|".join(MONTHS), head)
        date = "%s-%02d-%02d" % (m.group(3), MONTHS.index(m.group(2)) + 1, int(m.group(1))) if m else ""
        doc = re.search(r"EUCO(?: [A-Z]+)? \d+/\d+", head)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as g:
                g.write("SOURCE: %s\nREAD (UTC): %s\nTITLE: European Council, %s, %s\nNOTE: European Council text from the Council document register\nHOW: request, pdf to text\n%s\n"
                        % (url, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), doc.group(0) if doc else "", date, "-" * 70))
                g.write(text)
        rows.append(dict(file="sources_web/euco/" + name, year=year, number=n, document=doc.group(0) if doc else "", date=date, kind=kind,
                         chars=len(text), first_line=head[:160]))
        kept += 1
    print(year, "kept", kept, flush=True)
with open(os.path.join(P, "data", "euco_texts_index.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("done:", len(rows), "texts;", sum(1 for r in rows if r["kind"] == "conclusions"), "conclusions")
