"""Read an open research dataset of airspace violations and keep its contents as text.

Usage: python -I fetch_pleines_dataset.py <project_dir>

Dataset: Heiko Pleines, "Violations of non-combatant airspace during the Russo-Ukrainian war. Version 1:
24 Feb. 2022 - 17 May 2026", Zenodo, 2026, doi:10.5281/zenodo.20284154, licence ODC-BY (use with attribution).
The spreadsheet is read in memory and each sheet is written as a CSV text file; the two description PDFs
are converted to text. Nothing but text is kept. Output goes to <project_dir>/sources_text/.
"""
import csv
import io
import os
import subprocess
import sys
import tempfile

import openpyxl
import requests

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
OUT = os.path.join(P, "sources_text")
UA = {"User-Agent": "python-requests (academic source reader)"}
BASE = "https://zenodo.org/api/records/20284154/files/%s/content"
r = requests.get(BASE % "data.xlsx", headers=UA, timeout=120)
r.raise_for_status()
wb = openpyxl.load_workbook(io.BytesIO(r.content), read_only=True, data_only=True)
for ws in wb.worksheets:
    path = os.path.join(OUT, "pleines_airspace_violations_v1_%s.csv" % ws.title.replace(" ", "_"))
    n = 0
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        for row in ws.iter_rows(values_only=True):
            if any(c is not None and str(c).strip() for c in row):
                w.writerow(["" if c is None else str(c).replace("\r", " ").strip() for c in row])
                n += 1
    print("sheet", ws.title, "->", os.path.basename(path), n, "rows")
for name in ("DiscussData-russo-ukrainian-war-airspace-violations-v1.0-description.pdf", "DocuDataCollection.pdf"):
    r = requests.get(BASE % name, headers=UA, timeout=120)
    r.raise_for_status()
    with tempfile.TemporaryDirectory() as td:
        pdf, txt = os.path.join(td, "d.pdf"), os.path.join(td, "d.txt")
        open(pdf, "wb").write(r.content)
        subprocess.run(["pdftotext", "-enc", "UTF-8", pdf, txt], check=True)
        text = open(txt, encoding="utf-8", errors="replace").read()
    path = os.path.join(OUT, "pleines_" + name[:-4].replace(" ", "_") + ".txt")
    with open(path, "w", encoding="utf-8") as g:
        g.write("SOURCE: https://zenodo.org/records/20284154 (file %s)\nCITE AS: Pleines, Heiko (2026). Violations of non-combatant airspace during the Russo-Ukrainian war. Version 1. Zenodo. doi:10.5281/zenodo.20284154. Licence ODC-BY.\n%s\n" % (name, "-" * 70))
        g.write(text)
    print(name, "->", os.path.basename(path), len(text), "chars")
