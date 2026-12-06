"""Rerun the analysis and redraw the figures from the files of this repository.

Usage: python reproduce.py

Runs the steps listed in README.md in order. Each step rewrites tables in data/ or figures in paper/Figures_V2/.
What the scripts print goes to reproduce_log.txt. With the package versions of requirements.txt the tables come out
identical to the stored ones; "git status" (or MANIFEST.csv) shows whether anything changed.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
SUPPLEMENT = os.path.join(ROOT, "paper", "Figures_V2", "supplement")
STEPS = [
    ("analysis/build_daily.py", [DATA]),
    ("analysis/audit.py", [DATA]),
    ("analysis/sea_table_audit.py", [ROOT]),
    ("analysis/pressure_by_period.py", [ROOT]),
    ("analysis/its_regression.py", [ROOT, os.path.join(SUPPLEMENT, "figure_s2_break_profile.png")]),
    ("analysis/model_air_series.py", [ROOT]),
    ("analysis/euco_text_model.py", [ROOT, os.path.join(SUPPLEMENT, "figure_s4_euco_words.png")]),
    ("analysis/model_events.py", [ROOT]),
    ("analysis/code_responses.py", [ROOT]),
    ("analysis/conditions_analysis.py", [ROOT]),
    ("analysis/response_patterns.py", [ROOT]),
    ("analysis/response_components.py", [ROOT]),
    ("analysis/coding_sensitivity.py", [ROOT]),
    ("analysis/severe_days_check.py", [ROOT]),
    ("paper/make_figures_v2.py", [ROOT]),
]
failed = []
with open(os.path.join(ROOT, "reproduce_log.txt"), "w", encoding="utf-8") as log:
    for script, args in STEPS:
        start = time.time()
        run = subprocess.run([sys.executable, os.path.join(ROOT, *script.split("/"))] + args, cwd=ROOT, capture_output=True)
        log.write("=" * 100 + "\n" + script + "\n" + run.stdout.decode("utf-8", "replace") + run.stderr.decode("utf-8", "replace") + "\n")
        print("%-34s %s  (%.0f s)" % (script, "ok" if run.returncode == 0 else "FAILED", time.time() - start), flush=True)
        if run.returncode:
            failed.append(script)
print("all steps finished" if not failed else "failed: " + ", ".join(failed) + " (see reproduce_log.txt)")
sys.exit(1 if failed else 0)
