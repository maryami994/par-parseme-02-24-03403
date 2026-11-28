"""How well did the model FIND the expression? (prompt v3 only; analysis, uses the dev gold)
Compares results/preds/<variant>/<LANG>/expressions.json with the gold [[...]] spans.
  exact   : same words as the gold expression (case, punctuation and tokenizer spaces ignored)
  overlap : shares at least one word with the gold expression
Usage: python scripts/check_expressions.py --variant 4_zs_v3_verify [--langs FR] [--show]
--show prints the misses (gold vs named) for error analysis.
This reads gold spans, so it is an evaluation tool only, never part of the system."""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg  # noqa: E402


def words(s):
    s = re.sub(r"\s+(?=-)|(?<=['’])\s+", "", s or "")
    return [w for w in (re.sub(r"[^\w'’-]+", "", t).lower() for t in s.split()) if w]


ap = argparse.ArgumentParser()
ap.add_argument("--variant", required=True)
ap.add_argument("--langs", nargs="*")
ap.add_argument("--show", action="store_true")
a = ap.parse_args()
cfg = load_cfg()
for lang in a.langs or cfg["languages"]:
    p = f"results/preds/{a.variant}/{lang}/expressions.json"
    if not os.path.exists(p):
        continue
    gold = {g["source_sent_id"]: g for g in json.load(open(f"results/gold_dev/{lang}/test.json", encoding="utf-8"))}
    named = json.load(open(p, encoding="utf-8"))
    ex = ov = 0
    for r in named:
        g = " ".join(re.findall(r"\[\[(.*?)\]\]", gold[r["source_sent_id"]]["text"]))
        if lang == "JA":                       # no spaces: compare strings, overlap = a shared 2-char piece
            gs, ns = g.replace(" ", ""), (r["expression"] or "").replace(" ", "")
            e = gs == ns
            o = bool(ns) and any(gs[i:i + 2] in ns for i in range(max(len(gs) - 1, 1)))
        else:
            gw, nw = words(g), words(r["expression"])
            e, o = sorted(gw) == sorted(nw), bool(set(gw) & set(nw))
        ex, ov = ex + e, ov + o
        if a.show and not e:
            print(f"   {lang} gold: {g!r:45} named: {r['expression']!r}")
    n = len(named)
    print(f"{lang}: found exactly {ex}/{n} ({ex / n:.0%}), overlapping {ov}/{n} ({ov / n:.0%})")
