"""Models on the larger event set: which Russian violations drew a collective step, and which drew attention.

Usage: python -I model_events.py <project_dir>

1. What followed, by period and kind of object (data/events_summary_by_period.csv).
2. The Estonian record over twelve years: how unusual the events that drew a collective step were.
3. Attention: whether an event drew a headline within eight days (data/events_headlines_aljazeera.csv, if it
   exists). A logistic regression and a gradient-boosting classifier are tested by leaving each event out in
   turn; coefficients come with bootstrap ranges (data/events_model_attention.csv).
4. Actor: Russian crewed-aircraft events set beside the 19 worst Turkish overflight days.

A collective political step followed two events out of about a hundred, so that outcome cannot be modelled;
it can only be described. Attention varies enough to model, with one outlet as a thin measure.
"""
import csv
import os
import re
import sys
import warnings

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D = os.path.join(P, "data")
ev = pd.read_csv(D + "/events_russian_airspace.csv", encoding="utf-8-sig")
ev["date"] = pd.to_datetime(ev.date)
ev["period"] = np.select([ev.date < "2022-02-24", ev.date < "2025-01-01", ev.date < "2026-01-01"], ["2014 to Feb 2022", "Feb 2022 to 2024", "2025"], "2026")
ev["amount_n"] = pd.to_numeric(ev.amount, errors="coerce").fillna(1)
ev["collective_step"] = ((ev.article_4_invoked == 1) | (ev.political_reaction_beyond_protest == 1)).astype(int)

# ------------------------------------------------------------------ 1. what followed
g = ev.groupby(["period", "object_class"]).agg(events=("event_id", "size"), article_4=("article_4_invoked", "sum"), collective_step=("collective_step", "sum"),
                                              named_in_council_statement=("nato_council_statement_names_target_180d", "sum"),
                                              european_council_text_within_90_days=("european_council_condemns_airspace_violations_90d", "sum")).reset_index()
g.to_csv(D + "/events_summary_by_period.csv", index=False, encoding="utf-8-sig")
print("1. WHAT FOLLOWED, BY PERIOD AND OBJECT")
print(g.to_string(index=False))
tot = ev.groupby("period").agg(events=("event_id", "size"), collective_step=("collective_step", "sum"), named=("nato_council_statement_names_target_180d", "sum"),
                               euco=("european_council_condemns_airspace_violations_90d", "sum"))
print(tot.to_string())
print("events with a collective political step:", ev.collective_step.sum(), "of", len(ev))
for r in ev[ev.collective_step == 1].itertuples():
    print("   ", r.date.date(), r.target, r.object_kind, "x", r.amount, "| minutes:", r.duration_minutes, "| other events in the 14 days before:", r.other_events_previous_14_days)
print("named in a Council statement:", ev.nato_council_statement_names_target_180d.sum(), "events, by target:",
      ev[ev.nato_council_statement_names_target_180d == 1].target.value_counts().to_dict(), "| earliest", ev[ev.nato_council_statement_names_target_180d == 1].date.min().date())

# ------------------------------------------------------------------ 2. Estonia, twelve years
es = ev[ev.target == "Estonia"].copy()
es["minutes"] = pd.to_numeric(es.duration_minutes, errors="coerce")
print("\n2. ESTONIA: %d events | by year: %s" % (len(es), es.date.dt.year.value_counts().sort_index().to_dict()))
print("   minutes inside: median %.2f | share under two minutes %.0f%% | longest %.0f, next longest %.0f"
      % (es.minutes.median(), 100 * (es.minutes < 2).mean(), es.minutes.max(), es.minutes.nlargest(2).iloc[-1]))
for lab, sub in (("2014 to Feb 2022", es[es.date < "2022-02-24"]), ("since Feb 2022", es[es.date >= "2022-02-24"])):
    print("   %-17s events %2d | fighters or helicopters %2d | transponder off %2d | no flight plan %2d | more than one aircraft %2d | national protest noted %2d"
          % (lab, len(sub), sub.object_kind.isin(["fighter", "helicopter"]).sum(), (sub.transponder == "off").sum(), (sub.flight_plan == "not filed").sum(), (sub.amount_n > 1).sum(),
             pd.to_numeric(sub.national_protest_in_notice, errors="coerce").fillna(0).astype(int).sum()))
print("   events before September 2025 that drew a NATO Council statement or Article 4:", int(es[es.date < "2025-09-01"].collective_step.sum()), "of", int((es.date < "2025-09-01").sum()))

# ------------------------------------------------------------------ 3. attention
hp = D + "/events_headlines_aljazeera.csv"
if not os.path.exists(hp):
    sys.exit("headline counts not ready; rerun when data/events_headlines_aljazeera.csv exists")
hl = pd.read_csv(hp, encoding="utf-8-sig")
# A headline that names the target and the actor is often about something else (migrants at the border, an arms
# sale, a court case). Only headlines about the airspace act count as attention. The word list was set after
# reading every matched headline on 30 November 2026; the three phrases below are the false matches it would let in.
ACT = re.compile(r"(?:^| )(airspace|violat\w*|incursions?|intrusions?|drones?|jets?|warplanes?|missiles?|debris|downs|downed|shot|shoots|breach\w*|strays|helicopter|overflights?)(?: |$)")
NOT_ACT = ("patriot missile systems to poland", "sale of javelin missiles to poland", "jet carrying libyan")
hl["names_the_act"] = hl.headlines.apply(lambda s: sum(1 for h in str(s).split(" || ") if ACT.search(h) and not any(x in h for x in NOT_ACT)))
hl[["unit_id", "date", "target", "actor", "headlines_days_0_to_7", "names_the_act", "headlines"]].to_csv(D + "/events_attention_coded.csv", index=False, encoding="utf-8-sig")
ev = ev.merge(hl[["unit_id", "headlines_days_0_to_7", "names_the_act"]], left_on="event_id", right_on="unit_id", how="left")
ev["any_match"] = (ev.headlines_days_0_to_7 > 0).astype(int)
ev["any_headline"] = (ev.names_the_act > 0).astype(int)
print("\n3. ATTENTION: events with a headline within eight days that names the target and the actor or act: %d of %d; with one about the airspace act itself: %d"
      % (ev.any_match.sum(), len(ev), ev.any_headline.sum()))
print("   (the outcome modelled below is a headline about the act; the window can catch a headline about a later event in the same country)")
print(ev.groupby("period").agg(events=("event_id", "size"), with_headline_about_the_act=("any_headline", "sum"), with_any_matching_headline=("any_match", "sum")).to_string())
print(ev.groupby("object_class").agg(events=("event_id", "size"), with_headline_about_the_act=("any_headline", "sum"), with_any_matching_headline=("any_match", "sum")).to_string())
X = pd.DataFrame({"drone": (ev.object_class == "drone").astype(int), "missile": (ev.object_class == "missile").astype(int), "log_amount": np.log1p(ev.amount_n),
                  "damage": ev.physical_impact.isin(["damage or casualties", "aircraft shot down by Turkey"]).astype(int), "since_2025": (ev.date >= "2025-01-01").astype(int),
                  "wartime": ev.wartime, "log_other_events_14_days": np.log1p(ev.other_events_previous_14_days),
                  "target_poland": (ev.target == "Poland").astype(int), "target_romania": (ev.target == "Romania").astype(int), "target_estonia": (ev.target == "Estonia").astype(int)})
y = ev.any_headline.values
Xs = StandardScaler().fit_transform(X)


def loo(make):
    p = np.zeros(len(y))
    for k in range(len(y)):
        tr = np.arange(len(y)) != k
        p[k] = make().fit(Xs[tr], y[tr]).predict_proba(Xs[[k]])[0, 1]
    return p


res, preds = [], {}
for name, make in (("logistic regression", lambda: LogisticRegression(C=1.0, max_iter=2000)),
                   ("gradient boosting", lambda: GradientBoostingClassifier(n_estimators=120, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=1))):
    p = loo(make)
    preds[name] = p
    auc = roc_auc_score(y, p)
    brier, base = np.mean((p - y) ** 2), np.mean((y.mean() - y) ** 2)
    res.append(dict(row="leave-one-out test", model=name, variable="", value=round(auc, 2), low="", high="", note="area under the curve; 0.5 is chance. Brier score %.3f against %.3f for the base rate" % (brier, base)))
    print("   %-20s leave-one-out AUC %.2f | Brier %.3f against %.3f for always giving the base rate" % (name, auc, brier, base))
# the leave-one-out probabilities, kept for the figure of the test in the paper
pd.DataFrame({"event_id": ev.event_id, "headline_about_the_act": y, "logistic_regression": preds["logistic regression"].round(4),
              "gradient_boosting": preds["gradient boosting"].round(4)}).to_csv(D + "/events_model_loo_predictions.csv", index=False, encoding="utf-8-sig")
lr = LogisticRegression(C=1.0, max_iter=2000).fit(Xs, y)
rng = np.random.default_rng(7)
boot = []
for _ in range(1000):
    i = rng.integers(0, len(y), len(y))
    if len(set(y[i])) < 2:
        continue
    boot.append(LogisticRegression(C=1.0, max_iter=2000).fit(Xs[i], y[i]).coef_[0])
boot = np.array(boot)
print("   logistic coefficients per standard deviation (bootstrap 5th to 95th percentile):")
for k, c in sorted(enumerate(X.columns), key=lambda kc: -abs(lr.coef_[0][kc[0]])):
    lo, hi = np.percentile(boot[:, k], [5, 95])
    res.append(dict(row="coefficient", model="logistic regression", variable=c, value=round(lr.coef_[0][k], 2), low=round(lo, 2), high=round(hi, 2),
                    note="per standard deviation; range from 1,000 bootstrap resamples"))
    print("      %-26s %+.2f  (%+.2f to %+.2f)%s" % (c, lr.coef_[0][k], lo, hi, "" if lo < 0 < hi else "  <- range excludes zero"))

# ------------------------------------------------------------------ 4. actor
sev = hl[hl.actor == "Turkey"]
crew = ev[ev.object_class == "crewed aircraft"]
a, b = int((crew.any_headline == 1).sum()), int((crew.any_headline == 0).sum())
c, d = int((sev.names_the_act > 0).sum()), int((sev.names_the_act == 0).sum())
print("\n4. ACTOR: Turkish days with any headline naming Greece and Turkey: %d of %d; with one about the airspace act: %d" % (int((sev.headlines_days_0_to_7 > 0).sum()), len(sev), c))
print("   a headline about the act within eight days followed %d of %d Russian crewed-aircraft events and %d of %d Turkish days with ten or more overflights (Fisher exact p = %.3f)"
      % (a, a + b, c, c + d, stats.fisher_exact([[a, b], [c, d]])[1]))
n1, n0 = int(crew.nato_council_statement_names_target_180d.sum()), int((crew.nato_council_statement_names_target_180d == 0).sum())
print("   a Council statement named the target after %d of %d Russian crewed-aircraft events and 0 of %d Turkish days (Fisher exact p = %.3f)"
      % (n1, n1 + n0, len(sev), stats.fisher_exact([[n1, n0], [0, len(sev)]])[1]))
res.append(dict(row="actor", model="Fisher exact test", variable="headline about the act within eight days", value="%d of %d Russian crewed-aircraft events; %d of %d Turkish severe days" % (a, a + b, c, c + d),
                low="", high="", note="p = %.3f" % stats.fisher_exact([[a, b], [c, d]])[1]))
res.append(dict(row="actor", model="Fisher exact test", variable="Council statement names the target", value="%d of %d Russian crewed-aircraft events; 0 of %d Turkish severe days" % (n1, n1 + n0, len(sev)),
                low="", high="", note="p = %.3f" % stats.fisher_exact([[n1, n0], [0, len(sev)]])[1]))
pd.DataFrame(res).to_csv(D + "/events_model_attention.csv", index=False, encoding="utf-8-sig")
print("wrote events_summary_by_period.csv and events_model_attention.csv")
