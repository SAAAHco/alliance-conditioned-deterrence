"""Code what each official response says about the act, with fixed lists of terms.

Usage: python code_responses.py <project_dir> [characters of text on each side of the passage]

data/responses.csv lists the 85 responses to the matched incidents: who responded, when, at what level, the
passage that documents the response, and the saved source it comes from. For every response that is a statement
about the act, this script opens the saved source, takes the passage with the text around it (1,000 characters
on each side unless another number is given), and searches that text for the terms in analysis/coding_terms.csv.

  names_actor            yes when a term for a state that carried out the act occurs; both when the actor and
                         the target are named and addressed together and no label of wrongdoing is applied;
                         no otherwise
  calls_it_a_violation   yes when a legal label, a label of hostile wrongdoing, or a word of condemnation occurs
  frame_bilateral        yes when a term occurs that presents the matter as a difference between two states
  frame_law              yes when a term of law or of legal entitlement occurs
  frame_security         yes when a term of security, stability, or collective defence occurs
  security_wording       which of the two lists behind frame_security produced it: danger or stability,
                         collective defence, both kinds, or none

A phrase listed as "exclude" is taken out of the text before the search for that variable. A term with an entry
under applies_to counts only for responders of that scope. In a pattern, ACTOR and TARGET stand for the terms of
the states of the incident. A response that is not a statement about the act (a step, a legal act, a statement
by the actor itself) gets na on the first two variables and no on the three frames. The search is
case-insensitive and whole-word. The lines that head a saved source (its address, the date it was read, a
title, and a note) are not part of the text searched.

A list of terms cannot tell who is speaking or what a term refers to. The terms that produced each value are
written beside it, so that every value can be checked against the source, and coding_sensitivity.py repeats the
coding with less and with more text around the passage and with each term left out in turn.

The saved sources are pages and articles of third parties and are not part of the deposited files. For that
reason the text that is searched is itself stored: data/response_texts.csv holds, for every statement, the
passage and the 1,000 characters of the source on each side. Where a saved source is at hand the text is taken
from it; where it is not, the text is taken from that table, and the values come out the same.

Writes data/responses_coded.csv and, when every saved source is at hand, data/response_texts.csv.
"""
import csv
import os
import re
import sys

VARS = ["names_actor", "calls_it_a_violation", "frame_bilateral", "frame_law", "frame_security"]
FRAMES = ["frame_bilateral", "frame_law", "frame_security"]
CODED = VARS + ["security_wording"]
SPAN = 1000
STORED = 1000  # characters on each side of the passage that data/response_texts.csv holds


class TextNotStored(Exception):
    """More text was asked for than data/response_texts.csv holds, and the saved source is not at hand."""


def norm(s):
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("‐", "-"), ("‑", "-"), (" ", " "), ("­", "")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))


def load_terms(project):
    """The state terms, and for every variable its terms to search for and its phrases to leave out."""
    terms = read(os.path.join(project, "analysis", "coding_terms.csv"))
    states = {t["list"]: t["pattern"] for t in terms if t["variable"] == "state"}
    lists = {}
    for t in terms:
        if t["variable"] != "state":
            lists.setdefault((t["variable"], "exclude" if t["list"] == "exclude" else "include"), []).append((t["pattern"], t["applies_to"], t["list"]))
    return states, lists


def states_in(field, states):
    """The states named in an actor or target field of the incident table; words in brackets are not part of the name."""
    field = re.sub(r"\([^)]*\)", " ", field)
    return [s for s in states if re.search(r"\b%s\b" % re.escape(s), field)]


def find(patterns, text, scope=""):
    """The terms found, each with the name of the list it belongs to."""
    hits = {}
    for pat, applies_to, name in patterns:
        if applies_to and applies_to != scope:
            continue
        for m in re.finditer(r"\b(?:%s)\b" % pat, text, flags=re.I):
            hits.setdefault(m.group(0).lower(), name)
    return hits


def strip(patterns, text):
    for pat, applies_to, name in patterns:
        text = re.sub(r"\b(?:%s)\b" % pat, " ", text, flags=re.I)
    return text


def source_text(project, cache, path):
    if path not in cache:
        raw = open(os.path.join(project, path), encoding="utf-8", errors="replace").read()
        if raw.startswith("SOURCE:"):  # the heading written when the page was saved ends with a line of dashes
            m = re.search(r"^-{20,}\s*$", raw, flags=re.M)
            if m:
                raw = raw[m.end():]
        cache[path] = norm(raw)
    return cache[path]


def passage_in_source(project, cache, r):
    """The saved source of a response, where its passage begins, and how long it is; None when the source is not at hand."""
    if not os.path.exists(os.path.join(project, r["source_file"])):
        return None
    text, q = source_text(project, cache, r["source_file"]), norm(r["quote"])
    i = text.find(q)
    if i < 0:
        raise SystemExit("passage not found in %s: %s" % (r["source_file"], r["quote"][:60]))
    return text, i, len(q)


def stored_texts(project, cache):
    """data/response_texts.csv by response; empty when the table is not there."""
    if "response_texts.csv" not in cache:
        path = os.path.join(project, "data", "response_texts.csv")
        cache["response_texts.csv"] = {t["response_id"]: t for t in read(path)} if os.path.exists(path) else {}
    return cache["response_texts.csv"]


def window(project, cache, r, span):
    """The passage of a response with `span` characters of its source on each side."""
    found = passage_in_source(project, cache, r)
    if found:
        text, i, n = found
        return text[max(0, i - span): i + n + span]
    t = stored_texts(project, cache).get(r["response_id"])
    if t is None:
        raise SystemExit("response %s: neither the saved source (%s) nor a text in data/response_texts.csv" % (r["response_id"], r["source_file"]))
    if t["passage"] != norm(r["quote"]):
        raise SystemExit("response %s: the passage in data/response_texts.csv is not the one in data/responses.csv" % r["response_id"])
    if span > STORED:
        raise TextNotStored("%d characters on each side need the saved sources; data/response_texts.csv holds %d" % (span, STORED))
    return (t["text_before"][-span:] if span else "") + t["passage"] + t["text_after"][:span]


def text_units(project, cache):
    """For every statement, the passage and the STORED characters of its source on each side; None when a saved source is not at hand."""
    out = []
    for r in read(os.path.join(project, "data", "responses.csv")):
        if r["statement_about_the_act"] != "yes":
            continue
        found = passage_in_source(project, cache, r)
        if not found:
            return None
        text, i, n = found
        out.append(dict(response_id=r["response_id"], source_file=r["source_file"], text_before=text[max(0, i - STORED): i], passage=text[i: i + n],
                        text_after=text[i + n: i + n + STORED]))
    return out


def code_text(text, scope, actors, targets, states, lists):
    """The values for one text, and the terms that produced them."""
    val, found = {}, {}
    a = "|".join(states[s] for s in actors) or "(?!)"  # (?!) matches nothing: no state of that kind in the incident
    t = "|".join(states[s] for s in targets) or "(?!)"
    lists = {k: [(p.replace("ACTOR", a).replace("TARGET", t), s, n) for p, s, n in v] for k, v in lists.items()}
    for v in ["calls_it_a_violation"] + FRAMES:
        found[v] = find(lists.get((v, "include"), []), strip(lists.get((v, "exclude"), []), text), scope)
        val[v] = "yes" if found[v] else "no"
    kinds = set(found["frame_security"].values())
    val["security_wording"] = "both kinds" if len(kinds) > 1 else (kinds.pop() if kinds else "none")
    named, named_target = find([(a, "", "actor")], text), find([(t, "", "target")], text)
    even = find(lists.get(("names_actor", "include"), []), text, scope)
    if even and named and named_target and val["calls_it_a_violation"] == "no":
        val["names_actor"], found["names_actor"] = "both", even
    elif named:
        val["names_actor"], found["names_actor"] = "yes", named
    else:
        val["names_actor"], found["names_actor"] = "no", {}
    return val, found


def code_all(project, span=SPAN, leave_out=None, cache=None):
    """Code every response. leave_out is a (variable, pattern) pair to drop from the lists."""
    states, lists = load_terms(project)
    if leave_out:
        key = (leave_out[0], "include")
        lists[key] = [x for x in lists[key] if x[0] != leave_out[1]]
    inc = {r["incident_id"]: r for r in read(os.path.join(project, "data", "incidents.csv"))}
    cache, out = {} if cache is None else cache, []
    for r in read(os.path.join(project, "data", "responses.csv")):
        row = dict(r)
        if r["statement_about_the_act"] != "yes":
            row.update(names_actor="na", calls_it_a_violation="na", frame_bilateral="no", frame_law="no", frame_security="no", security_wording="none", terms_found="")
            out.append(row)
            continue
        text = window(project, cache, r, span)
        ids = [i.strip() for i in r["incident_id"].split(";")]
        actors = sorted({s for i in ids for s in states_in(inc[i]["actor"], states)})
        targets = sorted({s for i in ids for s in states_in(inc[i]["target"], states)} - set(actors))
        val, found = code_text(text, r["scope"], actors, targets, states, lists)
        row.update(val)
        row["terms_found"] = " | ".join("%s: %s" % (v, "; ".join(sorted(found[v]))) for v in VARS if found[v])
        out.append(row)
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    P = sys.argv[1]
    span = int(sys.argv[2]) if len(sys.argv) > 2 else SPAN
    cache = {}
    try:
        rows = code_all(P, span, cache=cache)
    except TextNotStored as e:
        raise SystemExit(str(e))
    units = text_units(P, cache)
    if units is None:
        print("saved sources not at hand: the text was taken from data/response_texts.csv")
    else:
        with open(os.path.join(P, "data", "response_texts.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(units[0].keys()))
            w.writeheader()
            w.writerows(units)
        print("wrote data/response_texts.csv: %d statements, the passage and up to %s characters on each side" % (len(units), format(STORED, ",")))
    cols = [c for c in rows[0] if c not in CODED + ["terms_found"]]
    k = cols.index("statement_about_the_act") + 1
    cols = cols[:k] + CODED + cols[k:] + ["terms_found"]
    with open(os.path.join(P, "data", "responses_coded.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    st = [r for r in rows if r["statement_about_the_act"] == "yes"]
    print("responses: %d, of which statements about the act: %d | text on each side of the passage: %d characters" % (len(rows), len(st), span))
    for v in CODED:
        vals = sorted({r[v] for r in st})
        print("  %-22s %s" % (v, ", ".join("%s %d" % (x, sum(1 for r in st if r[v] == x)) for x in vals)))
    print("wrote data/responses_coded.csv")
