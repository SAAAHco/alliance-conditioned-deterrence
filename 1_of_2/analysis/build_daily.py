"""Stage 2: day-level and month-level files from the captured GEETHA tables.

Usage: python -I build_daily.py <data_dir>
Reads  <data_dir>/geetha_raw_tables.json, geetha_air_monthly.csv, geetha_sea_monthly.csv
Writes geetha_air_daily.csv, geetha_air_events_2009_2015.csv, geetha_air_monthly_all.csv,
       geetha_air_monthly_new.csv, geetha_sea_monthly_all.csv
"""
import collections
import csv
import json
import re
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]
raw = json.load(open(D + "/geetha_raw_tables.json", encoding="utf-8"))
raw.pop("__queue", None)

EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
      "november", "december"]
EL = ["ianoyarios", "fevroyarios", "martios", "aprilios", "maios", "ioynios", "ioylios", "aygoystos",
      "septemvrios", "oktovrios", "noemvrios", "dekemvrios"]
STEMS = [("ιουν", 6), ("ιουλ", 7), ("ιαν", 1), ("φεβ", 2), ("μαρ", 3), ("απρ", 4), ("μαι", 5), ("αυγ", 8),
         ("σεπ", 9), ("οκτ", 10), ("νοε", 11), ("δεκ", 12), ("jan", 1), ("feb", 2), ("mar", 3), ("apr", 4),
         ("may", 5), ("jun", 6), ("jul", 7), ("aug", 8), ("sep", 9), ("oct", 10), ("nov", 11), ("dec", 12)]


def plain(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


LATIN_TO_GREEK = str.maketrans("abehikmnoptyxz", "αβεηικμνορτυχζ")


def month_word(w):
    w = plain(w)
    for stem, m in STEMS:
        if w.startswith(stem):
            return m
    g = w.translate(LATIN_TO_GREEK)  # some Greek tables spell a month with Latin look-alike letters
    for stem, m in STEMS[:12]:
        if g.startswith(stem):
            return m
    return None


def lead_int(s):
    m = re.match(r"\D{0,2}(\d+)", (s or "").strip())
    return int(m.group(1)) if m else 0


def parse_date(s):
    t = plain(s).strip().rstrip(",.")
    m = re.match(r"^(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{2,4})$", t)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
    else:
        m = re.match(r"^(\d{1,2})\s+(\S+)\s+(\d{4})$", t)
        if not m:
            return None
        d, mo, y = int(m.group(1)), month_word(m.group(2)), int(m.group(3))
    if mo and 1 <= mo <= 12 and 1 <= d <= 31 and 2008 <= y <= 2027:
        return (y, mo, d)
    return None


def classify(path):
    lang = "en" if path.startswith("/en/") else "el"
    slug = path.strip("/").split("/")[-1]
    ym = re.search(r"(19|20)\d\d", slug)
    year = int(ym.group(0)) if ym else 0
    month = 0
    for i, name in enumerate(EN if lang == "en" else EL):
        if re.search(r"(^|-)" + name + r"(-|$)", slug):
            month = i + 1
    if "daily-incidents" in slug or "ana-imera" in slug:
        kind = "air"
    elif "territorial-waters" in slug or "chorikon-ydaton" in slug or "sygkentrotika-stoicheia" in slug:
        kind = "sea"
    else:
        kind = "other"
    return lang, kind, year, month


WORDNUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
           "eight": 8, "nine": 9, "ten": 10, "μια": 1, "μία": 1, "ενα": 1, "δυο": 2, "δύο": 2, "τρεις": 3,
           "τρια": 3, "τεσσερις": 4, "πεντε": 5}
KEYS = {"icao": r"(?:infringements?|παραβασ\w*)", "viol": r"(?:violations?|παραβιασ\w*)",
        "eng": r"(?:engagements?|εμπλοκ\w*)", "ovf": r"(?:overflights?|υπερπτησ\w*)"}


def from_text(text):
    t = plain(text)
    out, miss = {}, []
    for k, pat in KEYS.items():
        tot = 0
        for m in re.finditer(r"(\d+|\b(?:" + "|".join(WORDNUM) + r")\b)\s+" + pat, t):
            g = m.group(1)
            tot += int(g) if g.isdigit() else WORDNUM[g]
        out[k] = tot
        if tot == 0 and re.search(pat, t):
            miss.append(k)
    return out, miss


NUMF = ["formations", "ac", "armed", "indiv_ac", "atr72", "cn235", "uav", "helo", "total", "icao", "viol", "eng",
        "ovf"]
daily, events, odd = [], [], collections.Counter()
page_period = {}
for path, v in raw.items():
    if not isinstance(v, dict):
        continue
    lang, kind, sy, sm = classify(path)
    if kind != "air":
        continue
    allrows = [r for t in v.get("t", []) for r in t]
    hdr = next((r for r in allrows if any(re.search(r"date|ημ/νια|ημερομηνια", plain(c)) for c in r)), [])
    atr = len(hdr) > 5 and "ATR" in hdr[5].upper()
    recs, cur = [], None
    for r in allrows:
        q = list(r)
        while q and q[-1] == "":
            q.pop()
        if q and re.fullmatch(r"\d+", q[0] or ""):
            n = len(q)
            cur = None
            if n in (13, 14, 15):
                if n == 13:
                    f = dict(formations=q[2], ac=q[3], armed=q[4], indiv_ac="", atr72="", cn235=q[5], uav="",
                             helo=q[6])
                elif n == 14:
                    f = dict(formations=q[2], ac=q[3], armed=q[4], indiv_ac=q[5], atr72="", cn235=q[6], uav="",
                             helo=q[7])
                else:
                    f = dict(formations=q[2], ac=q[3], armed=q[4], indiv_ac="" if atr else q[5],
                             atr72=q[5] if atr else "", cn235=q[6], uav=q[7], helo=q[8])
                f.update(total=q[-6], icao=q[-5], viol=q[-4], eng=q[-3], ovf=q[-2], area=q[-1])
                f.update(layout="table", sn=q[0], date=q[1])
                recs.append(f)
            elif 3 <= n <= 5:
                cur = dict(layout="text", sn=q[0], date=q[1], text=q[2], area=q[3] if n > 3 else "",
                           remarks=q[4] if n > 4 else "")
                recs.append(cur)
            else:
                odd[(lang, n)] += 1
        elif cur is not None and len(r) >= 3 and r[0] == "" and r[1] == "" and any(r[2:]):
            cur["text"] += " " + r[2]
            if len(r) > 3 and r[3]:
                cur["area"] = (cur["area"] + "; " + r[3]).strip("; ")
            if len(r) > 4 and r[4]:
                cur["remarks"] = (cur["remarks"] + "; " + r[4]).strip("; ")
    votes = collections.Counter()
    for f in recs:
        f["pd"] = parse_date(f["date"])
        if f["pd"]:
            votes[f["pd"][:2]] += 1
    cy, cm = votes.most_common(1)[0][0] if votes else (sy, sm)
    page_period[path] = (lang, cy, cm, sy, sm)
    for f in recs:
        pd = f["pd"]
        flag = ""
        if pd is None:
            flag = "date not readable"
        elif pd[:2] != (cy, cm):
            flag = "date outside the page's month"
        iso = "%04d-%02d-%02d" % pd if pd else ""
        base = dict(language=lang, year=cy, month=cm, page_path=path, row_no=f["sn"], date_as_printed=f["date"],
                    date_iso=iso, date_flag=flag)
        if f["layout"] == "table":
            row = dict(base)
            for k in NUMF:
                row[k] = "" if f[k] == "" else lead_int(f[k])
            row["overflights_as_printed"] = f["ovf"] if re.search(r"\D", f["ovf"].replace("-", "")) else ""
            row["area"] = f["area"]
            daily.append(row)
        else:
            c, miss = from_text(f["text"])
            row = dict(base, incident_text=f["text"].strip(), area=f["area"], remarks=f["remarks"], icao=c["icao"],
                       viol=c["viol"], eng=c["eng"], ovf=c["ovf"],
                       text_flag=("word without a number: " + ",".join(miss)) if miss else "")
            events.append(row)

RENAME = {"ac": "aircraft_in_formations", "armed": "armed_aircraft", "indiv_ac": "single_aircraft",
          "atr72": "single_atr72", "cn235": "single_cn235", "uav": "single_uav", "helo": "single_helicopters",
          "total": "total_aircraft", "icao": "icao_infringements", "viol": "airspace_violations",
          "eng": "engagements", "ovf": "overflights"}
key = lambda r: (r["language"], r["year"], r["month"], r["page_path"], r["date_iso"], int(r["row_no"]))
daily.sort(key=key)
events.sort(key=key)
cols = ["language", "year", "month", "date_iso", "date_as_printed", "date_flag", "row_no"] + \
       [RENAME.get(k, k) for k in NUMF] + ["overflights_as_printed", "area", "page_path"]
with open(D + "/geetha_air_daily.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(cols)
    for r in daily:
        w.writerow([r["language"], r["year"], r["month"], r["date_iso"], r["date_as_printed"], r["date_flag"],
                    r["row_no"]] + [r[k] for k in NUMF] + [r["overflights_as_printed"], r["area"], r["page_path"]])
ecols = ["language", "year", "month", "date_iso", "date_as_printed", "date_flag", "row_no", "incident_text", "area",
         "remarks", "icao_infringements_from_text", "airspace_violations_from_text", "engagements_from_text",
         "overflights_from_text", "text_flag", "page_path"]
with open(D + "/geetha_air_events_2009_2015.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(ecols)
    for r in events:
        w.writerow([r["language"], r["year"], r["month"], r["date_iso"], r["date_as_printed"], r["date_flag"],
                    r["row_no"], r["incident_text"], r["area"], r["remarks"], r["icao"], r["viol"], r["eng"],
                    "", r["text_flag"].replace("ovf", "overflight"), r["page_path"]])
print("daily table rows", len(daily), "| text event rows", len(events), "| rows with other cell counts", dict(odd))
print("date flags (table):", collections.Counter(r["date_flag"] for r in daily if r["date_flag"]))
print("date flags (text):", collections.Counter(r["date_flag"] for r in events if r["date_flag"]))
tf = [r for r in events if r["text_flag"]]
print("text rows where a keyword has no number:", len(tf))
for r in tf[:6]:
    print("   ", r["language"], r["date_as_printed"], r["text_flag"], "|", r["incident_text"][:150])
bad = sum(1 for r in daily if r["total"] != (r["ac"] or 0) + sum((r[k] or 0) for k in ("indiv_ac", "atr72", "cn235", "uav", "helo")))
print("table rows where total aircraft != formation aircraft + single aircraft:", bad, "of", len(daily))

# ---- monthly sums per page
SUMK = ["total", "icao", "viol", "eng", "ovf", "formations", "armed", "uav"]
pm = {}
for r in daily:
    k = (r["language"], r["year"], r["month"], r["page_path"], "table")
    a = pm.setdefault(k, collections.Counter())
    a["days"] += 1
    for s in SUMK:
        a[s] += r[s] or 0
    a["has_uav"] += 1 if r["uav"] != "" else 0
for r in events:
    k = (r["language"], r["year"], r["month"], r["page_path"], "text")
    a = pm.setdefault(k, collections.Counter())
    a["days"] += 1
    for s in ("icao", "viol", "eng"):
        a[s] += r[s]
best = {}
for (lang, y, m, path, layout), a in pm.items():
    sy, sm = page_period[path][3], page_period[path][4]
    match = (sy, sm) == (y, m)
    cur = best.get((lang, y, m))
    if cur is None or (match and not cur[3]):
        if cur is not None and any(cur[2][s] != a[s] for s in ("viol", "icao")):
            print("two pages for", lang, y, m, "differ:", cur[0][-40:], dict(cur[2]), "vs", path[-40:], dict(a))
        best[(lang, y, m)] = (path, layout, a, match)
with open(D + "/geetha_air_monthly_all.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["language", "year", "month", "read_from", "rows_listed", "total_aircraft", "icao_infringements",
                "airspace_violations", "engagements", "overflights", "formations", "armed_aircraft", "uav",
                "page_name_matches_content", "page_path"])
    for (lang, y, m), (path, layout, a, match) in sorted(best.items()):
        t = layout == "table"
        w.writerow([lang, y, m, "table columns" if t else "sentences (pattern match)", a["days"],
                    a["total"] if t else "", a["icao"], a["viol"], a["eng"], a["ovf"] if t else "",
                    a["formations"] if t else "",
                    a["armed"] if t else "", a["uav"] if (t and a["has_uav"]) else "", "yes" if match else "no", path])

# ---- compare with the monthly file made earlier (Greek pages, read on 29 Nov 2026)
old = {(int(r["year"]), int(r["month"])): r for r in csv.DictReader(open(D + "/geetha_air_monthly.csv", encoding="utf-8"))}
OLDK = [("total", "total_aircraft"), ("icao", "icao_infringements"), ("viol", "airspace_violations"),
        ("eng", "engagements"), ("ovf", "overflights"), ("formations", "formations"), ("armed", "armed_aircraft")]
diffs = []
for (y, m), o in sorted(old.items()):
    b = best.get(("el", y, m))
    if o["airspace_violations"] == "":
        continue
    if b is None:
        diffs.append("%d-%02d: no Greek page now" % (y, m))
        continue
    d = ["%s %s->%s" % (ok, o[ok], b[2][nk]) for nk, ok in OLDK if o[ok] != "" and int(o[ok]) != b[2][nk]]
    if d:
        diffs.append("%d-%02d: %s" % (y, m, "; ".join(d)))
print("EARLIER FILE vs GREEK PAGES NOW: months compared", len(old), "| months that differ", len(diffs))
for x in diffs[:30]:
    print("   ", x)

# ---- Greek vs English
both = sorted(set((y, m) for (l, y, m) in best))
dd, nboth = [], 0
for (y, m) in both:
    a, b = best.get(("el", y, m)), best.get(("en", y, m))
    if a and b:
        nboth += 1
        d = ["%s el %s en %s" % (s, a[2][s], b[2][s]) for s in ("viol", "icao", "eng", "ovf") if a[2][s] != b[2][s]]
        if d:
            dd.append("%d-%02d [%s/%s]: %s" % (y, m, a[1], b[1], "; ".join(d)))
print("GREEK vs ENGLISH: months with both", nboth, "| months that differ", len(dd))
for x in dd[:45]:
    print("   ", x)
only_en = [(y, m) for (y, m) in both if ("el", y, m) not in best]
only_el = [(y, m) for (y, m) in both if ("en", y, m) not in best]
print("months only in English:", only_en)
print("months only in Greek:", only_el)

# ---- consolidated monthly series, 2015 onward: Greek table where it exists, else English
F = ["year", "month", "total_aircraft", "icao_infringements", "airspace_violations", "engagements", "overflights",
     "formations", "armed_aircraft", "uav", "days_listed", "coverage", "flag"]
rows = []
for (y, m) in both:
    if y < 2015:
        continue
    c = best.get(("el", y, m)) or best.get(("en", y, m))
    lang = "el" if ("el", y, m) in best else "en"
    path, layout, a, match = c
    t = layout == "table"
    notes = []
    if lang == "en":
        notes.append("from the English page; the Greek site has no valid page for this month")
    if not t:
        notes.append("counts read from the page's sentences by pattern, not from table columns")
    cov = "full"
    if (y, m) == max(both):
        cov = "days listed so far: %d" % a["days"]
        notes.append("current month, read 29 Nov 2026; excluded from annual sums")
    if (y, m) == (2019, 12):
        rows.append(dict(year=y, month=m, total_aircraft="", icao_infringements="", airspace_violations="",
                         engagements="", overflights="", formations="", armed_aircraft="", uav="",
                         days_listed=a["days"], coverage="unusable",
                         flag="the December 2019 pages in both languages show October 2019's table under December dates"))
        continue
    rows.append(dict(year=y, month=m, total_aircraft=a["total"] if t else "", icao_infringements=a["icao"],
                     airspace_violations=a["viol"], engagements=a["eng"], overflights=a["ovf"] if t else "",
                     formations=a["formations"] if t else "", armed_aircraft=a["armed"] if t else "",
                     uav=a["uav"] if (t and a["has_uav"]) else "", days_listed=a["days"], coverage=cov,
                     flag="; ".join(notes)))
with open(D + "/geetha_air_monthly_new.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=F)
    w.writeheader()
    w.writerows(rows)

print("ANNUAL (best page per month) year: months | violations | icao | engagements | overflights")
for lang in ("el", "en"):
    yr = collections.defaultdict(collections.Counter)
    for (l, y, m), c in best.items():
        if l == lang:
            yr[y]["n"] += 1
            for s in ("viol", "icao", "eng", "ovf"):
                yr[y][s] += c[2][s]
    print(lang, " ".join("%d:%d|%d|%d|%d|%d" % (y, a["n"], a["viol"], a["icao"], a["eng"], a["ovf"]) for y, a in sorted(yr.items())))

# ---- validity checks: cloned tables, and the weekend pattern (Turkish flights drop on weekends)
import datetime

vec = collections.defaultdict(dict)
wk = collections.defaultdict(lambda: [0, 0])
for r in daily + events:
    k = (r["language"], r["year"], r["month"])
    if k not in best or best[k][0] != r["page_path"] or not r["date_iso"] or r["date_flag"]:
        continue
    d = int(r["date_iso"][8:])
    v = r["viol"] or 0
    vec[k][d] = vec[k].get(d, 0) + v
    try:
        wd = datetime.date(r["year"], r["month"], d).weekday()
    except ValueError:
        continue
    wk[k][0] += v
    wk[k][1] += v if wd >= 5 else 0
groups = collections.defaultdict(list)
for k, v in vec.items():
    if sum(v.values()) >= 50:
        groups[tuple(sorted(v.items()))].append(k)
print("IDENTICAL DAY-BY-DAY TABLES UNDER DIFFERENT MONTHS:",
      [g for g in groups.values() if len(set((y, m) for _, y, m in g)) > 1])
tot = [sum(a for a, b in wk.values()), sum(b for a, b in wk.values())]
print("weekend share of all violations: %.3f" % (tot[1] / tot[0]))
byyear = collections.defaultdict(lambda: [0, 0])
for (l, y, m), (a, b) in wk.items():
    byyear[(l, y)][0] += a
    byyear[(l, y)][1] += b
print("weekend share by year:", " ".join("%s%d:%.2f" % (l, y, b / a) for (l, y), (a, b) in sorted(byyear.items()) if a))
print("MONTHS WITH 100+ VIOLATIONS AND 25%+ ON WEEKENDS:",
      sorted(("%s %d-%02d" % k, round(b / a, 2)) for k, (a, b) in wk.items() if a >= 100 and b / a >= 0.25))

# ---- sea tables
sea = {}
for path, v in raw.items():
    if not isinstance(v, dict):
        continue
    lang, kind, sy, sm = classify(path)
    if kind != "sea":
        continue
    ty = re.search(r"(20\d\d)", v.get("h", ""))
    year = int(ty.group(1)) if ty else sy
    for t in v.get("t", []):
        for r in t:
            q = [c for c in r if c != ""]
            if len(q) >= 2 and re.fullmatch(r"[\d.,]+|[-–]", q[-1]):
                lab = plain(q[0])
                mo = month_word(lab)
                val = int(re.sub(r"\D", "", q[-1])) if re.search(r"\d", q[-1]) else ""
                if mo:
                    sea[(lang, year, mo)] = (val, path)
                elif lab.startswith(("total", "συνολο")):
                    sea[(lang, year, 13)] = (val, path)
with open(D + "/geetha_sea_monthly_all.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["language", "year", "month", "territorial_water_violations", "page_path"])
    for (lang, y, m), (val, path) in sorted(sea.items()):
        w.writerow([lang, y, "TOTAL" if m == 13 else m, val, path])
olds = {(int(r["year"]), int(r["month"])): int(r["territorial_water_violations"])
        for r in csv.DictReader(open(D + "/geetha_sea_monthly.csv", encoding="utf-8"))}
sd = ["%d-%02d old %d now %d" % (y, m, v, sea[("el", y, m)][0]) for (y, m), v in sorted(olds.items())
      if ("el", y, m) in sea and sea[("el", y, m)][0] != v]
sm_ = [(y, m) for (y, m) in olds if ("el", y, m) not in sea]
print("SEA: earlier file vs Greek tables now: differ", sd[:10], "| missing now", sm_[:10])
se = ["%d-%s el %d en %d" % (y, m, sea[("el", y, m)][0], sea[("en", y, m)][0]) for (l, y, m) in sorted(sea)
      if l == "el" and ("en", y, m) in sea and sea[("en", y, m)][0] != sea[("el", y, m)][0]]
print("SEA: Greek vs English differ:", se[:12])
for lang in ("el", "en"):
    ys = sorted(set(y for (l, y, m) in sea if l == lang))
    print("SEA", lang, " ".join("%d:%s(sum %d, n%d)" % (
        y, sea.get((lang, y, 13), ("-",))[0], sum(sea[(lang, y, m)][0] or 0 for m in range(1, 13) if (lang, y, m) in sea),
        sum(1 for m in range(1, 13) if (lang, y, m) in sea)) for y in ys))
