"""Fallback for score_dev.py, used ONLY when the official evaluate.py crashes on a valid file.

It calls the official functions of evaluate.py itself (load, merge by id, label parsing, MWE-deletion
mask, BERTScore), so the automatic score is computed exactly as the official script computes it.
It skips only the diversity part, which is not part of the automatic score.

Why it is needed: evaluate.py crashes when no sentence of a language passes the gate (BERTScore gets
an empty list) and can crash in the diversity part when almost nothing was changed. In the first case
the official formula gives 0 (no sentence scores, all are zeros), which is what this prints.
Data errors (unknown ids, broken labels) still raise, exactly as in evaluate.py.

Usage (by score_dev.py): python eval_fallback.py EVALUATE_PY gold.json pred.json [--is_JA]
"""
import argparse
import runpy

ap = argparse.ArgumentParser()
ap.add_argument("evaluator")
ap.add_argument("gold")
ap.add_argument("pred")
ap.add_argument("--is_JA", action="store_true")
a = ap.parse_args()

ev = runpy.run_path(a.evaluator)            # not run as __main__: only the functions are loaded
merged = ev["merge_gold_and_predictions"](ev["load_json"](a.gold), ev["load_json"](a.pred))
preds, refs_creative, refs_minimal, originals, mask = ev["extract_references_and_predictions"](merged, a.is_JA)
if sum(mask) == 0:
    # official formula: 100 * sum(best_scores) / (len(best_scores) + zeros) with no scored sentence = 0
    print("\n\nPERFORMANCE :")
    print("Average f-bertscore for the current system: 0.00")
    print("Number of evaluated elements: 0")
    print(f"Number of elements with a 0 score (MWE not deleted): {len(mask)}")
else:
    ev["evaluate_performance"](preds, refs_creative, refs_minimal, mask)
print("\nNOTE: fallback scoring (official gate and BERTScore; diversity not computed)")
