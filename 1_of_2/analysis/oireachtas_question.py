"""Save one Irish parliamentary question and its answer through the Oireachtas open data service.

Usage: python -I oireachtas_question.py <date YYYY-MM-DD> <question number> <out_file>

The service (api.oireachtas.ie) is the parliament's own interface for programs. The question is found in
the day's list, and the answer is read from the debate record the list points to.
"""
import datetime
import re
import sys

import requests
from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8")
DAY, NUM, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
UA = {"User-Agent": "python-requests (academic source reader)"}
res, skip = [], 0
while True:
    j = requests.get("https://api.oireachtas.ie/v1/questions", headers=UA, timeout=60,
                     params={"date_start": DAY, "date_end": DAY, "limit": 500, "skip": skip}).json()
    res += j["results"]
    skip += 500
    if skip >= j["head"]["counts"]["questionCount"]:
        break
hit = [q["question"] for q in res if re.match(r"\s*%s\.\s" % NUM, q["question"].get("showAs", ""))]
print("questions that day:", len(res), "| matching number", NUM, ":", len(hit))
for q in hit:
    print(" ", q.get("questionType"), "|", q["showAs"][:160])
    print("  debateSection:", (q.get("debateSection") or {}).get("uri"), "|", ((q.get("debateSection") or {}).get("formats") or {}))
if len(hit) != 1:
    sys.exit("expected exactly one question with that number")
q = hit[0]
xml_uri = ((q.get("debateSection") or {}).get("formats") or {}).get("xml", {}).get("uri") or q["debateSection"]["uri"]
r = requests.get(xml_uri, headers=UA, timeout=60)
print("record:", r.status_code, r.headers.get("content-type"), len(r.content), xml_uri)
soup = BeautifulSoup(r.content, "html.parser")
text = re.sub(r"\n{3,}", "\n\n", soup.get_text("\n", strip=True))
with open(OUT, "w", encoding="utf-8") as g:
    g.write("SOURCE: %s\nREAD (UTC): %s\nTITLE: Dáil Éireann, %s, Question %s\nNOTE: Irish parliamentary question and answer on the Russian naval exercise\n"
            "HOW: Oireachtas open data service (api.oireachtas.ie), debate record XML\n%s\n"
            % (xml_uri, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), DAY, NUM, "-" * 70))
    g.write("QUESTION AS LISTED: " + q["showAs"].strip() + "\n\n" + text + "\n")
print("saved", OUT, len(text), "chars")
