"""Media attention after each incident, from the GDELT news index (free, no account).

Usage: python -I media_attention.py <project_dir> [seconds_between_requests] [seconds_to_wait_first]

For each incident the script asks GDELT how many indexed articles matched a keyword query on each of the
30 days from the incident's first day: once across all English-language sources, once across Reuters, AP and
the BBC. Queries name the target, the actor and the act, in the same pattern for every incident, and are
kept short because GDELT rejects long ones. GDELT allows one request every five seconds and keeps refusing
a client for a while after a burst; the script waits 25 seconds by default and stops after six refusals.
It can be run again: questions already answered are skipped.

Written to data/media_attention_gdelt.csv (one row per incident and scope) and
data/media_attention_gdelt_daily.csv (the daily counts). Counts are articles GDELT indexed, not all
articles published, and GDELT's coverage changes over time: never read the numbers as exact.
"""
import csv
import datetime
import os
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
WAIT = float(sys.argv[2]) if len(sys.argv) > 2 else 25
time.sleep(float(sys.argv[3]) if len(sys.argv) > 3 else 0)
UA = {"User-Agent": "python-requests (academic source reader)"}
API = "https://api.gdeltproject.org/api/v2/doc/doc"
SCOPES = [("all English-language sources", "sourcelang:english"),
          ("Reuters, AP and BBC", "(domainis:reuters.com OR domainis:apnews.com OR domainis:bbc.com)")]
Q = {  # incident: (first day, query)
    "T01": ("2022-04-27", "(greece OR greek) (turkey OR turkish) (airspace OR overflights)"),
    "R01": ("2025-09-19", "(estonia OR estonian) (russia OR russian) (airspace OR jets)"),
    "R04": ("2025-09-10", "(poland OR polish) (russia OR russian) drones airspace"),
    "T06": ("2024-07-22", "(greece OR cyprus) (turkey OR turkish) (kasos OR interconnector)"),
    "R07": ("2024-12-25", "(finland OR estonia) cable (tanker OR sabotage)"),
    "T13": ("2026-10-20", "(greece OR cyprus) (turkey OR turkish) libya memorandum"),
    "R02": ("2025-10-23", "(lithuania OR lithuanian) (russia OR russian) airspace"),
    "T03": ("2026-09-18", "(greece OR greek) (turkey OR turkish) (airspace OR overflights)"),
    "T02": ("2026-11-17", "(greece OR greek) (turkey OR turkish) (airspace OR drones)"),
    "T15": ("2020-06-24", "(greece OR greek) (turkey OR turkish) (airspace OR overflights)"),
    "R06": ("2025-09-22", "(denmark OR copenhagen) drones airport"),
    "R05": ("2025-09-13", "(romania OR romanian) (russia OR russian) drone airspace"),
    "T10": ("2022-08-23", "(greece OR greek) (turkey OR turkish) (radar OR \"S-300\")"),
    "R10": ("2025-01-15", "(france OR french) (russia OR russian) radar baltic"),
    "T12": ("2026-08-15", "(greece OR greek) (turkey OR turkish) \"marine parks\""),
    "T08": ("2022-01-15", "(cyprus OR cypriot) (turkey OR turkish) \"nautical geo\""),
    "R09": ("2022-01-24", "(ireland OR irish) (russia OR russian) naval exercises"),
    "R08": ("2025-01-20", "yantar (britain OR british)"),
    "R14": ("2025-10-04", "(lithuania OR vilnius) balloons belarus"),
    "R03": ("2026-03-18", "(estonia OR estonian) (russia OR russian) (airspace OR jets)"),
}
TODAY = datetime.date(2026, 11, 30)
F1, F2 = os.path.join(P, "data", "media_attention_gdelt.csv"), os.path.join(P, "data", "media_attention_gdelt_daily.csv")
K1 = ["incident_id", "scope", "first_day", "last_day", "window_days", "articles", "articles_days_0_to_2", "days_with_coverage", "last_day_with_coverage", "query"]
K2 = ["incident_id", "scope", "date", "days_after", "articles"]
have = set()
if os.path.exists(F1) and open(F1, encoding="utf-8-sig").readline().strip().split(",") == K1:
    have = {(r["incident_id"], r["scope"]) for r in csv.DictReader(open(F1, encoding="utf-8-sig", newline=""))}
else:
    for path, keys in ((F1, K1), (F2, K2)):
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerow(keys)
refused = 0
for scope, tail in SCOPES:
    for inc, (first, q) in Q.items():
        if (inc, scope) in have or refused >= 6:
            continue
        d0 = datetime.date.fromisoformat(first)
        d1 = min(d0 + datetime.timedelta(days=30), TODAY)
        query, j = q + " " + tail, None
        for attempt in range(3):
            time.sleep(WAIT)
            try:
                r = requests.get(API, headers=UA, timeout=90, params=dict(query=query, mode="timelinevolraw", format="json", timelinesmooth="0",
                                                                        startdatetime=d0.strftime("%Y%m%d000000"), enddatetime=d1.strftime("%Y%m%d235959")))
            except Exception as e:
                print(inc, "request failed:", str(e)[:80], flush=True)
                continue
            if r.status_code == 429:
                refused += 1
                print(inc, scope, "refused (too many requests), try", attempt + 1, flush=True)
                time.sleep(WAIT * 3)
                if refused >= 6:
                    break
                continue
            try:
                j = r.json()
                refused = 0
            except Exception:
                print(inc, scope, "unreadable answer:", r.text[:100].replace("\n", " "), flush=True)
            break
        if not j or not j.get("timeline"):
            continue
        per = {}
        for p in j["timeline"][0]["data"]:
            day = datetime.datetime.strptime(p["date"][:8], "%Y%m%d").date()
            per[day] = per.get(day, 0) + int(p["value"])
        hit = [d for d in sorted(per) if per[d] > 0]
        row = [inc, scope, first, d1.isoformat(), (d1 - d0).days + 1, sum(per.values()), sum(v for d, v in per.items() if (d - d0).days <= 2),
               len(hit), (hit[-1] - d0).days if hit else "", query]
        with open(F1, "a", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerow(row)
        with open(F2, "a", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            for day in sorted(per):
                w.writerow([inc, scope, day.isoformat(), (day - d0).days, per[day]])
        print("%s %-28s articles %6d | first three days %5d | days with coverage %2d | last day %s" % (inc, scope, row[5], row[6], row[7], row[8]), flush=True)
if refused >= 6:
    print("GDELT keeps refusing; stopped. Run again later to continue.", flush=True)
print("done; questions answered so far:", len(list(csv.DictReader(open(F1, encoding="utf-8-sig", newline="")))), "of", len(Q) * len(SCOPES))
