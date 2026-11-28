"""Score ANY idiom finder's predicted expressions with the same span metrics as find_spans.py, so the
finder variants of the plan (prompted zero-shot, prompted few-shot, lexicon, fine-tuned tagger) are
compared on equal terms over all languages.

Input: <dir>/<LANG>/expressions.json  ([{source_sent_id, expression}], as written by
       run_zero_shot.py --prompt v3, find_spans.py and lexicon_baseline.py). Parts of a
       discontinuous expression are separated by " ... ".
The predicted expression is located in the plain dev sentence (each part searched in order,
case-insensitive); its characters form the predicted mask. Gold: the [[...]] span mapped onto the
plain sentence (find_spans.gold_char_mask). Metrics (find_spans.span_scores):
  span_f1     word-level F1 (characters for Japanese)
  span_exact  share of sentences whose predicted words equal the gold words
  located     share of predicted expressions found in the sentence (a prompted model may name
              words that are not in the sentence; those count as an empty prediction)

Usage: python scripts/score_spans.py --dir results/preds/4_zs_v3 --name prompted_zs_v3 [--langs FR] [--no-log]
Logs variant finder_<name> (span_f1, span_exact, located), split dev.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from src.common import load_cfg, log_result  # noqa: E402
from find_spans import gold_char_mask, load_split, span_scores  # noqa: E402


def find_part(low, part, start):
    """Position of part in low from start, preferring a whole-word match (no letter glued on either
    side) over a match inside a longer word; -1 if absent."""
    first, k = -1, low.find(part, start)
    while k >= 0:
        before = low[k - 1] if k > 0 else " "
        after = low[k + len(part)] if k + len(part) < len(low) else " "
        if not (before.isalnum() or after.isalnum()):
            return k
        first = k if first < 0 else first
        k = low.find(part, k + 1)
    return first


def locate(raw, expression):
    """Character mask of the expression in raw, parts searched left to right; None if not found.
    Limitation: text loses the position, so a very short part that occurs several times (an elided
    "d") can be placed on the wrong occurrence."""
    if not expression:
        return None
    mask, low, pos, found = [False] * len(raw), raw.lower(), 0, False
    for part in (p.strip() for p in expression.split("...")):
        if not part:
            continue
        k = find_part(low, part.lower(), pos)
        if k < 0:
            k = find_part(low, part.lower(), 0)  # out of order: search the whole sentence
        if k < 0:
            continue
        for i in range(k, k + len(part)):
            mask[i] = not raw[i].isspace()
        pos, found = k + len(part), True
    return mask if found else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="folder holding <LANG>/expressions.json")
    ap.add_argument("--name", required=True, help="logged as variant finder_<name>")
    ap.add_argument("--langs", nargs="*")
    ap.add_argument("--member", default="M1")
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    cfg = load_cfg()
    macro = []
    for lang in a.langs or cfg["languages"]:
        p = os.path.join(a.dir, lang, "expressions.json")
        if not os.path.exists(p):
            print(lang, "no expressions.json, skipped")
            continue
        named = {str(x["source_sent_id"]): x.get("expression") for x in json.load(open(p, encoding="utf-8"))}
        dev = [r for r in load_split(lang, "dev") if r["id"] in named]
        tp = fp = fn = exact = located = 0
        for r in dev:
            gold = gold_char_mask(r["tagged"], r["raw"])
            m = locate(r["raw"], named[r["id"]])
            located += m is not None
            pred = m if m is not None else [False] * len(r["raw"])
            a_, b_, c_, d_ = span_scores(r["raw"], gold, pred, lang)
            tp, fp, fn, exact = tp + a_, fp + b_, fn + c_, exact + (d_ and m is not None)
        if not dev:
            continue
        f1, ex, loc = 2 * tp / max(2 * tp + fp + fn, 1), exact / len(dev), located / len(dev)
        macro.append((f1, ex, loc))
        if not a.no_log:
            for metric, val in (("span_f1", f1), ("span_exact", ex), ("located", loc)):
                log_result(a.member, f"finder_{a.name}", lang, 0, "dev", metric, round(100 * val, 2))
        print(f"{lang}: span_f1={100 * f1:5.1f} exact={100 * ex:5.1f} located={100 * loc:5.1f} n={len(dev)}")
    if macro:
        n = len(macro)
        print(f"macro over {n} languages: span_f1={100 * sum(m[0] for m in macro) / n:.1f} "
              f"exact={100 * sum(m[1] for m in macro) / n:.1f} located={100 * sum(m[2] for m in macro) / n:.1f}")


if __name__ == "__main__":
    main()
