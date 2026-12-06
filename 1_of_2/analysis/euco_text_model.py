"""Does the European Council's wording differ by actor when the words are chosen by the data and not by the authors?

Usage: python -I euco_text_model.py <project_dir> [figure_file]

The paper counts five groups of words that the authors chose (condemnation, sanctions, concern, dialogue,
solidarity). This script checks that result without a chosen list. It takes the same paragraphs of European
Council texts, 2015 to June 2026: those that name Turkey (n = 63) and those that name Russia or Belarus and not
Turkey (n = 265). Names of states, peoples, leaders and places are removed first, so that a paragraph cannot be
recognized by whom or where it is about: every word that is written with a capital letter inside a sentence in
at least 80% of its occurrences is dropped, and so are numbers and words of one or two letters.

Two things are computed.
1. For every remaining word used in at least five paragraphs, the log odds of appearing in a Turkey paragraph
   against a Russia or Belarus paragraph, with the informative Dirichlet prior and z-score of Monroe, Colaresi and
   Quinn (2008). Counts are of paragraphs that contain the word.
2. A logistic regression with an L2 penalty on the presence of the words, scored by ten-fold stratified
   cross-validation repeated ten times (area under the curve), to see how well wording alone tells the two
   sets apart once the names are gone.

Writes data/euco_text_words.csv, data/euco_text_model.csv and paper/figures/figure_s2_euco_words.png. A second
argument gives another file for the figure (the supplementary material numbers it Figure S4).
"""
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold, cross_val_predict

sys.stdout.reconfigure(encoding="utf-8")
P = sys.argv[1]
D, OUT = os.path.join(P, "data"), os.path.join(P, "paper", "figures")
FIG = sys.argv[2] if len(sys.argv) > 2 else os.path.join(OUT, "figure_s2_euco_words.png")
os.makedirs(os.path.dirname(os.path.abspath(FIG)), exist_ok=True)
INK, INK2, MUTED, GRID, BASE, YELLOW, VIOLET = "#0b0b0b", "#52514e", "#898781", "#e7e6e2", "#c3c2b7", "#eda100", "#6250d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white"})
e = pd.read_csv(os.path.join(D, "euco_paragraphs_turkiye_russia.csv"), encoding="utf-8-sig")
tr = e[e.names_turkiye == 1]
ru = e[(e.names_russia_or_belarus == 1) & (e.names_turkiye == 0)]
docs = list(tr.paragraph) + list(ru.paragraph)
y = np.array([1] * len(tr) + [0] * len(ru))
print("paragraphs: Turkey %d | Russia or Belarus and not Turkey %d" % (len(tr), len(ru)))

# ---- proper nouns: capitalized inside a sentence in at least 80% of occurrences
WORD = re.compile(r"[A-Za-zÀ-ÿ'’\-]+")
cap, low = {}, {}
for doc in docs:
    for sent in re.split(r"(?<=[.;:!?])\s+", doc):
        toks = WORD.findall(sent)
        for k, tok in enumerate(toks):
            w = tok.lower().strip("'’-")
            if len(w) < 3 or k == 0:
                continue
            (cap if tok[0].isupper() else low)[w] = (cap if tok[0].isupper() else low).get(w, 0) + 1
proper = {w for w in cap if cap[w] / (cap[w] + low.get(w, 0)) >= 0.8}
KEEP = {"council", "union", "european", "member", "states", "state"}  # institutional words that are capitalized by convention, not names of the parties
proper -= KEEP
print("words dropped as names: %d, for example %s" % (len(proper), sorted(proper, key=lambda w: -cap[w])[:40]))


def tokens(doc):
    return [w for w in (t.lower().strip("'’-") for t in WORD.findall(doc)) if len(w) >= 3 and w not in proper]


vec = CountVectorizer(tokenizer=tokens, lowercase=False, token_pattern=None, binary=True, min_df=5)
X = vec.fit_transform(docs)
words = np.array(vec.get_feature_names_out())
print("words kept (in at least five paragraphs):", len(words))

# ---- Monroe, Colaresi and Quinn (2008): log odds with an informative Dirichlet prior
a = np.asarray(X[y == 1].sum(axis=0)).ravel().astype(float)  # Turkey paragraphs containing the word
b = np.asarray(X[y == 0].sum(axis=0)).ravel().astype(float)
prior = (a + b) / (a + b).sum() * 500.0  # prior worth 500 word occurrences, spread as in the pooled text
na, nb, a0 = a.sum(), b.sum(), prior.sum()
delta = np.log((a + prior) / (na + a0 - a - prior)) - np.log((b + prior) / (nb + a0 - b - prior))
z = delta / np.sqrt(1.0 / (a + prior) + 1.0 / (b + prior))
w = pd.DataFrame(dict(word=words, turkey_paragraphs=a.astype(int), russia_belarus_paragraphs=b.astype(int), turkey_share=np.round(a / len(tr), 3),
                      russia_belarus_share=np.round(b / len(ru), 3), log_odds=np.round(delta, 3), z=np.round(z, 2))).sort_values("z", ascending=False)
w.to_csv(os.path.join(D, "euco_text_words.csv"), index=False, encoding="utf-8-sig")
N = 15
top_t, top_r = w.head(N), w.tail(N).iloc[::-1]
print("\nmost typical of Turkey paragraphs:", ", ".join("%s (%.1f)" % (r.word, r.z) for r in top_t.itertuples()))
print("most typical of Russia or Belarus paragraphs:", ", ".join("%s (%.1f)" % (r.word, r.z) for r in top_r.itertuples()))
for group, pats in (("condemn", ["condemn", "condemns", "condemned", "condemnation"]), ("sanction", ["sanctions", "sanction", "restrictive"]), ("concern", ["concern", "concerns", "concerned"]),
                    ("dialogue", ["dialogue", "negotiations", "negotiation", "talks"]), ("solidarity", ["solidarity"])):
    hit = w[w.word.isin(pats)]
    print("   chosen group %-10s %s" % (group, "; ".join("%s z %.1f (%d against %d paragraphs)" % (r.word, r.z, r.turkey_paragraphs, r.russia_belarus_paragraphs) for r in hit.itertuples())))

# ---- how well does wording alone separate the two sets?
aucs = []
for seed in range(10):
    cv = RepeatedStratifiedKFold(n_splits=10, n_repeats=1, random_state=seed)
    p = cross_val_predict(LogisticRegression(C=0.3, class_weight="balanced", max_iter=2000), X, y, cv=cv, method="predict_proba")[:, 1]
    aucs.append(roc_auc_score(y, p))
rng = np.random.default_rng(0)
perm = []
for k in range(200):  # the same procedure on shuffled labels
    yp = rng.permutation(y)
    cv = RepeatedStratifiedKFold(n_splits=10, n_repeats=1, random_state=k)
    perm.append(roc_auc_score(yp, cross_val_predict(LogisticRegression(C=0.3, class_weight="balanced", max_iter=2000), X, yp, cv=cv, method="predict_proba")[:, 1]))
print("\ncross-validated area under the curve, names removed: mean %.3f (range %.3f to %.3f over ten repeats) | shuffled labels: mean %.3f, 95th percentile %.3f"
      % (np.mean(aucs), min(aucs), max(aucs), np.mean(perm), np.percentile(perm, 95)))
pd.DataFrame([dict(paragraphs_turkey=len(tr), paragraphs_russia_belarus=len(ru), words=len(words), words_dropped_as_names=len(proper), auc_mean=round(float(np.mean(aucs)), 3),
                   auc_min=round(float(min(aucs)), 3), auc_max=round(float(max(aucs)), 3), auc_shuffled_mean=round(float(np.mean(perm)), 3),
                   auc_shuffled_95th=round(float(np.percentile(perm, 95)), 3))]).to_csv(os.path.join(D, "euco_text_model.csv"), index=False, encoding="utf-8-sig")

# ---- figure: the fifteen most typical words on each side
fig, axes = plt.subplots(1, 2, figsize=(7.4, 4.3))
for ax, top, colour, title in ((axes[0], top_t, YELLOW, "Turkey paragraphs (n = %d)" % len(tr)), (axes[1], top_r, VIOLET, "Russia or Belarus paragraphs (n = %d)" % len(ru))):
    vals = np.abs(top.z.values)
    ax.barh(range(N), vals, color=colour, height=0.62)
    ax.set_yticks(range(N))
    ax.set_yticklabels(top.word.values, fontsize=8.5)
    ax.set_ylim(N - 0.4, -0.6)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_xlim(0, max(np.abs(w.z).max() * 1.05, 1))
    ax.text(0.0, 1.02, title, transform=ax.transAxes, fontsize=8.5, fontweight="bold", color=INK, va="bottom")
    ax.set_xlabel("How typical the word is of the set (z-score)")
fig.subplots_adjust(left=0.16, right=0.985, top=0.93, bottom=0.11, wspace=0.55)
fig.savefig(FIG, dpi=250, bbox_inches="tight", pad_inches=0.06)  # the right-hand title is wider than its panel
print("wrote euco_text_words.csv, euco_text_model.csv and %s" % os.path.basename(FIG))
