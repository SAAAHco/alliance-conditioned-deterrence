"""Figures for Manuscript_V2 and SupplementMaterial_V2, to the artwork rules of Taylor & Francis.

Usage: python make_figures_v2.py <project_dir>

Main-text figures are written to paper/Figures_V2/ as "Figure 1.tif" to "Figure 6.tif": RGB TIFF without an alpha
channel, LZW compression, 600 dpi, Arial throughout, no caption or title inside the image (the manuscript carries
the captions). A PNG copy of each at 200 dpi is written to paper/Figures_V2/preview/ for the reading copy of the
manuscript and for checking by eye; only the TIFF files are uploaded to the journal. Four figures of the supplement
(S1, S3, S5 and S6) are written to paper/Figures_V2/supplement/ as PNG at 300 dpi, named by their number there. The
other two are drawn by the scripts that fit the models behind them, called with the file to write:
    python analysis/its_regression.py <project_dir> paper/Figures_V2/supplement/figure_s2_break_profile.png
    python analysis/euco_text_model.py <project_dir> paper/Figures_V2/supplement/figure_s4_euco_words.png

The drawing code is the project's own: analysis/make_paper_figures.py (imported), analysis/make_fig1.py and
analysis/make_fig2.py (run as they are). This file adds two figures (the timeline and the vocabulary) and changes how every
figure is saved. Nothing in the data is touched.

Figure 1  matched incidents and collective responses on one timeline
Figure 2  conditions and collective responses in the 31 matched incidents
Figure 3  vocabulary of European Council paragraphs, six word groups
Figure 4  Russian violations of Estonian airspace, minutes inside
Figure 5  monthly air and sea counts in the Greek record
Figure 6  recorded activity after February 2023 as a percentage of the earlier seasonal pattern
"""
import io
import os
import runpy
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.text
import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
P = os.path.abspath(sys.argv[1])
A, D = os.path.join(P, "analysis"), os.path.join(P, "data")
OUT = os.path.join(P, "paper", "Figures_V2")
SUP, PRE = os.path.join(OUT, "supplement"), os.path.join(OUT, "preview")
os.makedirs(SUP, exist_ok=True)
os.makedirs(PRE, exist_ok=True)
FONT, SCALE = "Arial", 1.1  # Arial is narrower than the font the figures were laid out in, so a larger size keeps the layout
STATE = dict(name=None, kind=None)
_savefig = Figure.savefig


def savefig(self, fname, *args, **kwargs):
    """Every figure of this run is saved here, whatever name its drawing function asks for."""
    for t in self.findobj(matplotlib.text.Text):
        t.set_fontfamily(FONT)
        t.set_fontsize(t.get_fontsize() * SCALE)
    buf = io.BytesIO()
    dpi = 600 if STATE["kind"] == "main" else 300
    _savefig(self, buf, format="png", dpi=dpi, facecolor="white")
    img = Image.open(buf).convert("RGB")  # no alpha channel, no layers
    w, h = self.get_size_inches()
    if STATE["kind"] == "main":
        img.save(os.path.join(OUT, STATE["name"] + ".tif"), compression="tiff_lzw", dpi=(dpi, dpi))
        small = img.resize((int(w * 200), int(h * 200)), Image.LANCZOS)
        small.save(os.path.join(PRE, STATE["name"] + ".png"), dpi=(200, 200))
        print("saved %s.tif  %d x %d px at %d dpi (%.2f x %.2f in)" % (STATE["name"], img.width, img.height, dpi, w, h))
    else:
        img.save(os.path.join(SUP, STATE["name"] + ".png"), dpi=(dpi, dpi))
        print("saved supplement/%s.png  %d x %d px at %d dpi" % (STATE["name"], img.width, img.height, dpi))


Figure.savefig = savefig
sys.argv = [os.path.join(A, "make_paper_figures.py"), P]
sys.path.insert(0, A)
import make_paper_figures as mpf  # noqa: E402  (its own run is behind a __main__ guard)

mpf.save = lambda fig, name: (fig.savefig(name), plt.close(fig))
INK, INK2, MUTED, GRID, BASE = mpf.INK, mpf.INK2, mpf.MUTED, mpf.GRID, mpf.BASE
YELLOW, VIOLET = mpf.YELLOW, mpf.VIOLET
read, num, ax_in, clean = mpf.read, mpf.num, mpf.ax_in, mpf.clean


def incident_day(r):
    """The first day of an incident; its last day where the first is not on file; mid-month for a month-only date."""
    for s in (r.date_start, r.date_end):
        s = "" if pd.isna(s) else str(s)
        if len(s) == 10:
            return pd.Timestamp(s)
        if len(s) == 7:
            return pd.Timestamp(s + "-15")
    raise ValueError(r.incident_id)


def timeline():
    """Figure 1. The matched incidents of each side and the collective responses, on one time axis."""
    inc = read("incidents.csv", dtype=str)
    inc["day"] = [incident_day(r) for r in inc.itertuples()]
    ally, outside = inc[inc.incident_id.str.startswith("T")], inc[inc.incident_id.str.startswith("R")]
    a4 = read("nato_article4_consultations.csv", parse_dates=["date"])
    a4 = a4[a4.date >= "2014-01-01"]
    nac = read("nato_official_texts_index.csv")
    nac["date"] = pd.to_datetime(nac.date, errors="coerce")
    nac = nac[(nac.is_council_statement == 1) & (nac.date >= "2015-01-01")]
    eu = read("euco_paragraphs_turkiye_russia.csv", parse_dates=["date"])
    air_ru = eu[(eu.airspace == 1) & (eu.names_russia_or_belarus == 1)]
    air_tr = eu[(eu.airspace == 1) & (eu.names_turkiye == 1)]
    nac_ru, nac_gr = nac[nac.mentions_russia == 1], nac[(nac.mentions_greece == 1) | (nac.mentions_cyprus_eastmed == 1)]
    print("  timeline: incidents allied %d, outside %d | council statements %d, naming Russia or Belarus %d, naming Greece or Cyprus %d | airspace paragraphs: "
          "Russia or Belarus %d in %d texts, Turkey %d | Article 4 since 2014: %d" % (len(ally), len(outside), len(nac), len(nac_ru), len(nac_gr), len(air_ru),
                                                                                   air_ru.date.nunique(), len(air_tr), len(a4)))
    blocks = [("Matched incidents", [("Incidents with an allied actor (n = %d)" % len(ally), ally.day, 0.22, YELLOW),
                                     ("Incidents with an actor outside the alliance (n = %d)" % len(outside), outside.day, 0.22, VIOLET)]),
              ("Collective responses", [("Article 4 consultations at NATO, by requesting ally", a4.date, 0.44, INK),
                                        ("North Atlantic Council statements that name Russia or Belarus (%d of %d since 2015)" % (len(nac_ru), len(nac)), nac_ru.date, 0.22, INK),
                                        ("North Atlantic Council statements that name Greece, the Aegean, Cyprus, or the Eastern Mediterranean (%d of %d)" % (len(nac_gr), len(nac)),
                                         nac_gr.date, 0.22, INK),
                                        ("European Council texts with a paragraph on airspace that names Russia or Belarus (%d texts, 2015 to June 2026)" % air_ru.date.nunique(),
                                         air_ru.date.drop_duplicates(), 0.22, INK),
                                        ("European Council texts with a paragraph on airspace that names Turkey (%d texts)" % air_tr.date.nunique(), air_tr.date.drop_duplicates(), 0.22, INK)])]
    W, L, AW, TITLE, HEADER = 8.0, 0.3, 7.5, 0.25, 0.3
    H = 0.08 + sum(HEADER + sum(TITLE + ln[2] + 0.05 for ln in lanes) + 0.16 for _, lanes in blocks) + 0.24
    fig = plt.figure(figsize=(W, H))
    x0, x1 = num(pd.Timestamp("2014-01-01")), num(pd.Timestamp("2027-01-01"))
    mids = [num(pd.Timestamp(year=y, month=7, day=2)) for y in range(2014, 2027)]
    short = {"Türkiye": "Turkey", "Poland": "Poland", "Estonia": "Estonia"}
    top = 0.08
    n_lanes = sum(len(lanes) for _, lanes in blocks)
    k = 0
    for header, lanes in blocks:
        fig.text(L / W, 1 - (top + 0.2) / H, header, fontsize=9.5, fontweight="bold", color=INK)
        top += HEADER
        for title, dates, height, colour in lanes:
            top += TITLE
            ax = ax_in(fig, L, top, AW, height)
            for s in ax.spines.values():
                s.set_visible(False)
            ax.tick_params(length=0)
            ax.set_yticks([])
            ax.set_xlim(x0, x1)
            for y in range(2015, 2027):
                ax.axvline(num(pd.Timestamp(year=y, month=1, day=1)), color=GRID, linewidth=0.8, zorder=0)
            ax.set_xticks(mids)
            ax.set_xticklabels([str(y) for y in range(2014, 2027)] if k == n_lanes - 1 else [])
            first_a4 = title.startswith("Article 4")
            ax.set_ylim(-1, 3.2 if first_a4 else 1)
            ax.axhline(0, color=BASE, linewidth=0.8, zorder=1)
            ax.set_title(title, loc="left", fontsize=8.5, color=INK2, pad=3)
            if len(dates):
                ax.plot([num(d) for d in dates], [0] * len(dates), "o", markersize=6.2, color=colour, markeredgecolor="white", markeredgewidth=0.9, zorder=3, clip_on=False)
            else:
                ax.text((x0 + x1) / 2, 0, "none", ha="center", va="center", fontsize=8, color=MUTED, style="italic", bbox=dict(facecolor="white", edgecolor="none", pad=2), zorder=3)
            if first_a4:  # who asked; the two consultations of September 2025 share one label
                done = False
                for r in a4.itertuples():
                    if r.date >= pd.Timestamp("2025-09-01"):
                        if not done:
                            ax.text(num(pd.Timestamp("2025-09-16")), 0.85, "Poland, Estonia", ha="center", va="bottom", fontsize=7.5, color=INK2)
                        done = True
                    else:
                        ax.text(num(r.date), 0.85, short.get(r.requested_by, "eight allies"), ha="center", va="bottom", fontsize=7.5, color=INK2)
            top += height + 0.05
            k += 1
        top += 0.16
    fig.savefig("timeline")
    plt.close(fig)


def vocabulary():
    """Figure 3. European Council paragraphs: share that contain a word of each group, by whom the paragraph names."""
    e = read("euco_paragraphs_turkiye_russia.csv")
    tr, ru = e[e.names_turkiye == 1], e[(e.names_russia_or_belarus == 1) & (e.names_turkiye == 0)]  # as in analyze_euco.py: a paragraph that names both counts as Turkish
    groups = [("Condemnation", "condemns"), ("Sanctions or restrictive measures", "sanctions"), ("Concern", "concern"), ("Dialogue or negotiation", "dialogue"),
              ("De-escalation", "de_escalation"), ("Solidarity", "solidarity")]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    clean(ax, grid="x")
    ax.spines["bottom"].set_visible(False)
    for k, (label, col) in enumerate(groups):
        a, b = 100 * tr[col].mean(), 100 * ru[col].mean()
        print("  vocabulary: %-34s Turkey %4.1f%% (%d of %d) | Russia or Belarus %4.1f%% (%d of %d)" % (label, a, tr[col].sum(), len(tr), b, ru[col].sum(), len(ru)))
        ax.plot([a, b], [k, k], color=BASE, linewidth=2.2, zorder=1, solid_capstyle="round")
        ax.plot([a], [k], "o", markersize=9, color=YELLOW, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
        ax.plot([b], [k], "o", markersize=9, color=VIOLET, markeredgecolor="white", markeredgewidth=1.2, zorder=3)
        for v, other in ((a, b), (b, a)):
            ax.text(v + (1.1 if v > other else -1.1), k, "%.0f%%" % v, ha="left" if v > other else "right", va="center", fontsize=8.5, color=INK2)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([g[0] for g in groups], fontsize=8.5)
    ax.set_ylim(len(groups) - 0.5, -0.6)
    ax.set_xlim(-3.2, 31)
    ax.set_xticks([0, 10, 20, 30])
    ax.set_xticklabels(["0%", "10%", "20%", "30%"])
    ax.set_xlabel("Share of paragraphs that contain a word of the group")
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=8, color=YELLOW, label="Paragraphs that name Turkey (n = %d)" % len(tr)),
                        Line2D([], [], marker="o", linestyle="", markersize=8, color=VIOLET, label="Paragraphs that name Russia or Belarus (n = %d)" % len(ru))],
               loc="upper left", bbox_to_anchor=(0.01, 1.0), ncol=2, frameon=False, fontsize=8.5, labelcolor=INK2, handletextpad=0.3, columnspacing=1.6)
    fig.subplots_adjust(left=0.27, right=0.985, top=0.9, bottom=0.15)
    fig.savefig("vocabulary")
    plt.close(fig)


def run_script(script, name):
    """Run one of the two stand-alone figure scripts in its manuscript mode; its savefig call lands in savefig() above."""
    argv = sys.argv
    sys.argv = [script, D, name, "manuscript"]
    try:
        runpy.run_path(script, run_name="__main__")
    finally:
        sys.argv = argv
    plt.close("all")


MAIN = [("Figure 1", timeline), ("Figure 2", mpf.matrix), ("Figure 3", vocabulary), ("Figure 4", mpf.estonia),
        ("Figure 5", lambda: run_script(os.path.join(A, "make_fig1.py"), "monthly")), ("Figure 6", lambda: run_script(os.path.join(A, "make_fig2.py"), "return"))]
SUPPLEMENT = [("figure_s1_platforms", mpf.platforms), ("figure_s3_statements", mpf.statements), ("figure_s5_forecast", mpf.forecast), ("figure_s6_attention", mpf.attention)]
for name, draw in MAIN:
    STATE.update(name=name, kind="main")
    draw()
for name, draw in SUPPLEMENT:
    STATE.update(name=name, kind="supplement")
    draw()
print("figures written to", OUT)
