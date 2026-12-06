"""The larger event set: recorded Russian violations of allied airspace, 2014 to 2026, with what followed.

Usage: python -I build_event_set.py <project_dir>

Three sources are joined into data/events_russian_airspace.csv, one row per event:
  1. Estonia, 2014 to 2026: the Estonian Defence Forces' own notices (collect_estonia_official.py).
  2. All neighbours of Russia and Ukraine, 24 February 2022 to 17 May 2026: Heiko Pleines' open dataset
     (doi:10.5281/zenodo.20284154, ODC-BY), kept for NATO members and for objects of Russian or unclear origin.
  3. A few events from the matched incident set that neither source holds (Turkey 2015, Romania May 2026).
For every event the script then looks up, in the complete records built earlier, whether a NATO Council
statement named the target afterwards, whether Article 4 was invoked, and whether a European Council text
condemned airspace violations within 90 days.

Coverage is uneven and is written to data/events_coverage.csv: complete or near-complete for Estonia over
the whole period and for Russia's and Ukraine's neighbours in wartime; missing for Sweden and Denmark, and
for Finland, Poland and others before 2022. The set is not "every violation"; it is every violation these
sources record.
"""
import csv
import datetime
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
rd = lambda path: list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
iso = datetime.date.fromisoformat
GEN = "jaanuari veebruari märtsi aprilli mai juuni juuli augusti septembri oktoobri novembri detsembri".split()
EVENTS = []

# ------------------------------------------------------------------ 1. Estonia, official notices
DATE_FIX = {"2022-01-31": "2022-01-29"}  # notice of Monday 31 January speaks of "Saturday morning"
for r in rd(os.path.join(D, "estonia_official_violation_notices.csv")):
    if r["language"] != "et" or r["date"] < "2014" or "Šveitsi" in r["title"] or "Eesti õhuväe" in r["title"]:
        continue
    raw = open(os.path.join(P, r["file"]), encoding="utf-8").read().split("-" * 70, 1)[1]
    flat = re.sub(r"\s+", " ", raw)
    body = flat.split("Share on Email", 1)[-1][:1600]
    notice = iso(r["date"])
    m = re.search(r"\b(\d{1,2})\. (%s)\b(?! \d{4})" % "|".join(GEN), body)
    if r["date"] in DATE_FIX:
        when = iso(DATE_FIX[r["date"]])
    elif m:
        when = datetime.date(notice.year, GEN.index(m.group(2)) + 1, int(m.group(1)))
    elif re.search(r"\bEile\b", body):
        when = notice - datetime.timedelta(days=1)
    else:
        when = notice
    title = r["title"].lower()
    low = (title + " " + body).lower()
    # number and kind come from the title and from the Russian aircraft's own description, never from words about NATO's interceptors or about minutes
    if re.search(r"\bkolm venemaa|\bkolm\b[^.]{0,30}hävitus", low):
        n = 3
    elif title.startswith("kaks") or re.search(r"lennukid rikkusid|lennuvahendid rikkusid", title) or "mõlemad lennukid" in low or re.search(r"\bkaks venemaa", low):
        n = 2
    else:
        n = 1
    if re.search(r"kopter|helikopter", title) or re.search(r"\bmi-?8\b", low):
        kind = "helicopter"
    elif "hävitaja" in title or re.search(r"\b(su-?27|su-?35s?|su-?30|mig-?31)\b", low):
        kind = "fighter"
    elif re.search(r"\b(il-?96|tu-?204|a50|il-?76)\b|transpordilennuk", low):
        kind = "transport or special aircraft"
    elif "piirivalve" in title:
        kind = "border guard aircraft"
    elif "sõjalennuk" in title:
        kind = "military aircraft, type not given"
    else:
        kind = "aircraft, type not given"
    typ = re.search(r"\b(su-?\d{2}s?|mig-?\d{2}|il-?\d{2}|tu-?\d{3}|a50|mi-?8)\b", low)
    dur = ""
    for pat, val in ((r"kaksteist minut", 12), (r"neli minut|4 minut", 4), (r"kaks minut", 2), (r"poolteist minut", 1.5), (r"pool minut", 0.5),
                     (r"umbes (?:ühe )?minuti|ligi (?:ühe )?minuti", 1), (r"alla (?:ühe )?minuti|vähem kui minuti", 0.75)):
        if re.search(pat, low):
            dur = val
            break
    trans = "on" if re.search(r"transpond\w+ ol\w+ sisse lülitatud|sisselülitatud transpond", low) else ("off" if re.search(r"transpond\w+ ol\w+ välja lülitatud|väljalülitatud transpond", low) else "not stated")
    plan = "not filed" if re.search(r"ei olnud[^.]{0,60}lennuplaan|lennuplaan\w* (?:oli|olid) (?:aga )?esitamata|lennuplaan\w* ei ol\w+ esitatud|lennuplaan\w* puudus", low) else (
        "filed" if re.search(r"oli esitatud lennuplaan|lennuplaan oli (?:esitatud|olemas)", low) else "not stated")
    place = next((p for p in ("Vaindloo", "Hiiumaa", "Koidula", "Juminda") if p.lower() in flat.lower()), "not stated")
    EVENTS.append(dict(date=when.isoformat(), target="Estonia", object_class="crewed aircraft", object_kind=kind, object_type=typ.group(1).upper() if typ else "",
                       amount=n, origin="Russia", duration_minutes=dur, transponder=trans, flight_plan=plan, place=place, over_land="no" if place in ("Vaindloo", "Juminda", "Hiiumaa") else ("yes" if place == "Koidula" else "not stated"),
                       physical_impact="none", national_protest_in_notice=int(bool(re.search(r"protestinoodi|noodi|välisministeerium kutsu", low))),
                       political_reaction_pleines="", source_set="Estonian Defence Forces notice", source=r["file"], note=""))
print("Estonia, official notices of Russian violations since 2014:", len(EVENTS))

# ------------------------------------------------------------------ 2. Pleines dataset, NATO members, Russian or unclear origin
NATO = {"Romania", "Poland", "Estonia", "Finland", "Latvia", "Lithuania", "Norway", "Turkey", "Hungary"}
rows = list(csv.reader(open(os.path.join(P, "sources_text", "pleines_airspace_violations_v1_data.csv"), encoding="utf-8-sig", newline="")))[2:]
kept = dropped = merged = 0
for c in rows:
    if not c[0] or c[0] not in NATO:
        continue
    if c[3] == "Ukraine":
        dropped += 1
        continue
    date = c[4][:10]
    obj = c[1].lower()
    cls = "crewed aircraft" if re.search(r"jet|aircraft|helicopter", obj) else ("missile" if re.search(r"missile|projectile", obj) else "drone")
    dup = [e for e in EVENTS if e["source_set"].startswith("Estonian") and e["target"] == c[0] and abs((iso(e["date"]) - iso(date)).days) <= 1
           and e["object_class"] == cls]
    if dup:
        dup[0]["political_reaction_pleines"] = c[6]
        dup[0]["note"] = "also in the Pleines dataset"
        merged += 1
        continue
    impact = c[5].strip().lower()
    try:
        amount = int(float(c[2]))
    except ValueError:
        amount = ""  # the dataset gives no number for this event
    EVENTS.append(dict(date=date, target=c[0], object_class=cls, object_kind=c[1], object_type="", amount=amount, origin=c[3],
                       duration_minutes="", transponder="not stated", flight_plan="not stated", place="", over_land="yes" if cls != "crewed aircraft" else "not stated",
                       physical_impact="damage or casualties" if impact not in ("none", "transit flight", "incursion", "") else impact or "none",
                       national_protest_in_notice="", political_reaction_pleines=c[6], source_set="Pleines 2026", source=c[8].split()[0] if c[8].strip() else "",
                       note=re.sub(r"\s+", " ", c[7])[:220]))
    kept += 1
print("Pleines dataset: kept", kept, "| merged into an Estonian notice", merged, "| left out as of Ukrainian origin", dropped)

# ------------------------------------------------------------------ 3. events from the matched incident set that neither source holds
EXTRA = [("2015-10-03", "Turkey", "crewed aircraft", "fighter", "SU-30; SU-24", 2, "Russia", "yes", "none", "sources_web/nato_2015-10-05_nac_statement_turkey_airspace.txt",
          "Two days of incursions in Hatay, 3 and 4 October 2015", "NATO Council statement two days later"),
         ("2015-11-24", "Turkey", "crewed aircraft", "fighter", "SU-24", 1, "Russia", "yes", "aircraft shot down by Turkey", "sources_web/nato_2015-11-24_sg_statement_extraordinary_nac.txt",
          "Shot down by Turkey; Russia denied entering Turkish airspace", "extraordinary NATO Council meeting the same day"),
         ("2026-05-29", "Romania", "drone", "combat drone", "", 1, "Russia", "yes", "damage or casualties", "sources_web/euco/euco_2026_08.txt",
          "A Russian drone carrying explosives crashed into a residential building in Romania", "none")]
for d, t, cls, kind, typ, n, org, land, imp, src, note, react in EXTRA:
    EVENTS.append(dict(date=d, target=t, object_class=cls, object_kind=kind, object_type=typ, amount=n, origin=org, duration_minutes="", transponder="not stated", flight_plan="not stated",
                       place="", over_land=land, physical_impact=imp, national_protest_in_notice="", political_reaction_pleines=react, source_set="matched incident set", source=src, note=note))
EVENTS.sort(key=lambda e: (e["date"], e["target"]))
for k, e in enumerate(EVENTS, 1):
    e["event_id"] = "E%03d" % k

# ------------------------------------------------------------------ outcomes from the complete records
# Council statements on airspace, with the allies each one names (read from the saved full texts)
COUNCIL = [("2015-10-05", {"Turkey"}, "sources_web/nato_2015-10-05_nac_statement_turkey_airspace.txt"),
           ("2025-09-23", {"Estonia", "Poland", "Finland", "Latvia", "Lithuania", "Norway", "Romania"}, "sources_web/nato_2025-09-23_nac_statement_airspace.txt")]
for d, names, path in COUNCIL:  # the names must really be in the saved text
    txt = open(os.path.join(P, path), encoding="utf-8").read()
    missing = [n for n in names if not re.search({"Poland": "Poland|Polish", "Turkey": "Turkey|Turkish"}.get(n, n), txt)]
    if missing:
        sys.exit("Council statement of %s does not name %s" % (d, missing))
texts = rd(os.path.join(D, "nato_official_texts_index.csv"))
air = [t for t in texts if t["is_council_statement"] == "1" and re.search(r"airspace|air space|incursion", t["title"], re.I)]
print("Council statements whose title speaks of airspace or incursions:", [(t["date"], t["title"][:70]) for t in air])
ART4 = {("2025-09-10", "Poland"), ("2025-09-19", "Estonia")}
euco = [p for p in rd(os.path.join(D, "euco_paragraphs_turkiye_russia.csv")) if p["airspace"] == "1" and p["names_russia_or_belarus"] == "1" and p["date"] >= "2022"]
euco_dates = sorted({p["date"] for p in euco})
for e in EVENTS:
    d0 = iso(e["date"])
    hit = [(iso(d) - d0).days for d, names, _ in COUNCIL if e["target"] in names and 0 <= (iso(d) - d0).days <= 180]
    e["nato_council_statement_names_target_180d"] = int(bool(hit))
    e["days_to_council_statement"] = min(hit) if hit else ""
    e["article_4_invoked"] = int((e["date"], e["target"]) in ART4)
    eh = [(iso(d) - d0).days for d in euco_dates if 0 <= (iso(d) - d0).days <= 90]
    e["european_council_condemns_airspace_violations_90d"] = int(bool(eh))
    e["wartime"] = int(e["date"] >= "2022-02-24")
    e["other_events_previous_14_days"] = sum(1 for o in EVENTS if o is not e and 0 < (d0 - iso(o["date"])).days <= 14)
    e["political_reaction_beyond_protest"] = int(e["political_reaction_pleines"].strip().lower() not in ("", "none", "domestic political accusations",
                                                                                                           "defence minister and later prime minister resign"))
FIELDS = ["event_id", "date", "target", "object_class", "object_kind", "object_type", "amount", "origin", "duration_minutes", "transponder", "flight_plan", "place", "over_land",
          "physical_impact", "national_protest_in_notice", "wartime", "other_events_previous_14_days", "nato_council_statement_names_target_180d", "days_to_council_statement",
          "article_4_invoked", "european_council_condemns_airspace_violations_90d", "political_reaction", "political_reaction_beyond_protest", "source_set", "source", "note"]
for e in EVENTS:  # the reaction column holds Pleines' wording for his rows and ours for the three added events
    e["political_reaction"] = e.pop("political_reaction_pleines")
with open(os.path.join(D, "events_russian_airspace.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(EVENTS)
cov = [("Estonia", "2014 to November 2026", "Estonian Defence Forces notices", "38 notices found; the air force speaks of more than 40, so a few are missing, mostly from 2016"),
       ("Romania, Poland, Finland, Latvia, Lithuania, Norway, Turkey, Hungary", "24 February 2022 to 17 May 2026", "Pleines 2026",
        "confirmed incursions by military objects of Russian or unclear origin; Belarus-origin balloons and unattributed drones are outside the dataset by design"),
       ("Turkey", "October and November 2015", "NATO texts", "two events; a third reported for January 2016 is not on file"),
       ("Romania", "29 May 2026", "European Council conclusions of June 2026", "one event after the Pleines dataset ends"),
       ("Sweden, Denmark, Germany, Belgium", "whole period", "none", "not covered"),
       ("Finland, Poland, Norway, Latvia, Lithuania", "2014 to 23 February 2022", "none", "not covered"),
       ("all except Estonia", "18 May to November 2026", "none", "not covered apart from the one Romanian event")]
with open(os.path.join(D, "events_coverage.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["targets", "period", "source", "coverage"])
    w.writerows(cov)
print("events:", len(EVENTS), "| by target:", {t: sum(1 for e in EVENTS if e["target"] == t) for t in sorted({e["target"] for e in EVENTS})})
print("by class:", {c: sum(1 for e in EVENTS if e["object_class"] == c) for c in sorted({e["object_class"] for e in EVENTS})},
      "| wartime:", sum(e["wartime"] for e in EVENTS), "| before:", sum(1 - e["wartime"] for e in EVENTS))
print("named in a Council statement within 180 days:", sum(e["nato_council_statement_names_target_180d"] for e in EVENTS),
      "| Article 4:", sum(e["article_4_invoked"] for e in EVENTS), "| European Council text within 90 days:", sum(e["european_council_condemns_airspace_violations_90d"] for e in EVENTS),
      "| political reaction beyond protest (Pleines):", sum(e["political_reaction_beyond_protest"] for e in EVENTS))
print("\nEstonian events as parsed (date | kind | type | n | minutes | transponder | flight plan | place | protest):")
for e in EVENTS:
    if e["source_set"].startswith("Estonian"):
        print("  %s | %-34s | %-7s | %d | %-4s | %-10s | %-10s | %-10s | %s" % (e["date"], e["object_kind"], e["object_type"], e["amount"], e["duration_minutes"], e["transponder"],
                                                                             e["flight_plan"], e["place"], e["national_protest_in_notice"]))
