"""Score one variant on the dev split with the OFFICIAL evaluate.py and log it.
Usage: python scripts/score_dev.py --variant 1_zero_shot [--langs FR PT]
Reads results/preds/<variant>/<LANG>/test.system.json and results/gold_dev/<LANG>/test.json.
Logs auto_bertscore and zero_rate per language to results/log.csv, prints the macro-average."""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg, log_result  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--variant", required=True)
ap.add_argument("--langs", nargs="*")
ap.add_argument("--member", default="M1")
a = ap.parse_args()
cfg = load_cfg()
tools = os.path.join(cfg["data_dir"], "tools")
scores = {}
for lang in a.langs or cfg["languages"]:
    gold = os.path.abspath(f"results/gold_dev/{lang}/test.json")
    pred = os.path.abspath(f"results/preds/{a.variant}/{lang}/test.system.json")
    if not (os.path.exists(gold) and os.path.exists(pred)):
        print(lang, "missing gold or prediction, skipped")
        continue
    cmd = [sys.executable, "evaluate.py"] + (["--is_JA"] if lang == "JA" else []) + [gold, pred]
    r = subprocess.run(cmd, cwd=tools, capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"Average f-bertscore.*?:\s*([\d.]+)", r.stdout)
    n = re.search(r"Number of evaluated elements:\s*(\d+)", r.stdout)
    z = re.search(r"0 score \(MWE not deleted\):\s*(\d+)", r.stdout)
    if r.returncode != 0 or not (m and n and z):
        print(lang, "evaluate.py failed:\n", r.stdout[-800:], r.stderr[-800:])
        continue
    auto, zero = float(m.group(1)), int(z.group(1)) / int(n.group(1))
    scores[lang] = auto
    log_result(a.member, a.variant, lang, 0, "dev", "auto_bertscore", round(auto, 2))
    log_result(a.member, a.variant, lang, 0, "dev", "zero_rate", round(zero, 3))
    print(f"{lang}: auto={auto:.2f} zero_rate={zero:.2f} n={n.group(1)}")
if scores:
    print(f"macro auto over {len(scores)} languages: {sum(scores.values())/len(scores):.2f}")
