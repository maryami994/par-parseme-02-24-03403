"""Log the organizers' baseline as row 0, read from baseline-results/<LANG>/<LANG>.csv.
Usage: python scripts/log_baseline.py
Logs the mean automatic score (MWE-gated BERTScore) per language, plus the share of zero scores
(idiom not removed) and the manual I/S/G/Total means that the organizers published.
"""
import csv
import glob
import os
import sys

sys.path.insert(0, ".")
from src.common import load_cfg, log_result

cfg = load_cfg()
base = os.path.join(cfg["data_dir"], "baseline-results")
means = {}
for path in sorted(glob.glob(os.path.join(base, "*", "*.csv"))):
    lang = os.path.basename(os.path.dirname(path))
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    col = {k: k for k in rows[0]}
    def mean(prefix):
        key = next(k for k in col if k.startswith(prefix))
        vals = [float(r[key]) for r in rows if r[key] not in ("", None)]
        return sum(vals) / len(vals), vals
    auto, vals = mean("score_auto_")
    zero = sum(v == 0 for v in vals) / len(vals)
    means[lang] = auto
    log_result("M1", "0_organizer_baseline", lang, 0, "train_all", "auto_bertscore", round(auto, 2))
    log_result("M1", "0_organizer_baseline", lang, 0, "train_all", "zero_rate", round(zero, 3))
    for p, name in [("I_score_", "I"), ("S_score_", "S"), ("G_score_", "G"), ("Total_", "manual_total")]:
        try:
            log_result("M1", "0_organizer_baseline", lang, 0, "train_all", name, round(mean(p)[0], 2))
        except StopIteration:
            pass
    print(f"{lang}: auto={auto:.2f} zero_rate={zero:.2f} n={len(rows)}")
print(f"macro auto over {len(means)} languages: {sum(means.values())/len(means):.2f}")
