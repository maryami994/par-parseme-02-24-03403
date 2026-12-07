"""Diversity of one dev variant, using the official changed-token definition.

This is the diversity block of the organizers' ``evaluate.py`` (Entropy, Variety,
Balance over the tokens a system changed), with the same ``diversutils`` calls.
The official evaluator is still the source of the automatic performance score;
this script exists because ``evaluate.py`` skips diversity when it crashes and
because M4 needs the numbers in ``results/log.csv``.

Output: prints per language plus the macro average, writes
results/preds/<variant>/<LANG>/diversity.json, and logs (member M4 by default)
diversity_entropy, diversity_variety and diversity_balance for the system,
the minimal reference and the creative reference.

Usage:
  python scripts/score_diversity.py --variant m4_rerank_s11 --member M4 --seed 11
  python scripts/score_diversity.py --variant smoke_dry --no-log
"""
import argparse
import difflib
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.common import load_cfg, log_result  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--variant", required=True)
ap.add_argument("--langs", nargs="*")
ap.add_argument("--member", default="M4")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--no-log", action="store_true")
a = ap.parse_args()
cfg = load_cfg()


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def references(gold):
    """(minimal, creative) from the official label list."""
    labels = gold.get("label") or gold.get("labels") or []
    minimal = creative = None
    for label in labels:
        if not isinstance(label, str):
            continue
        if label.startswith("Creative:"):
            creative = label[len("Creative:"):].strip() or None
        elif label.startswith("Minimal:"):
            minimal = label[len("Minimal:"):].strip() or None
    if not minimal and creative:
        minimal = creative
    if not creative and minimal:
        creative = minimal
    return minimal, creative


def pure_measures(token_counter):
    """Same three quantities as diversutils, computed directly from token counts.

    Shannon entropy uses natural log (as in diversutils): H = -sum p*ln(p).
    Variety is richness (number of distinct tokens); balance is H/ln(variety).
    Used only when the compiled diversutils extension is unavailable (e.g. Windows,
    where its C flags do not build with MSVC). Kaggle keeps using diversutils.
    """
    import math
    total = sum(token_counter.values())
    if not total:
        return 0.0, 0.0, 0.0
    entropy = -sum((c / total) * math.log(c / total) for c in token_counter.values())
    variety = len(token_counter)
    balance = entropy / math.log(variety) if variety > 1 else 0.0
    return float(entropy), float(variety), float(balance)


def compute_diversities(texts, originals, diversutils):
    """Copy of compute_diversities() in the official tools/evaluate.py."""
    token_counter = Counter()
    for text, original in zip(texts, originals):
        original_tokens = original.split()
        text_tokens = text.split()
        matcher = difflib.SequenceMatcher(None, original_tokens, text_tokens)
        for tag, _, _, j1, j2 in matcher.get_opcodes():
            if tag != "equal":
                token_counter.update(text_tokens[j1:j2])
    if not token_counter:
        # evaluate.py crashes when nothing changed; the honest value is no diversity.
        return 0.0, 0.0, 0.0
    if diversutils is None:
        return pure_measures(token_counter)

    graph_index = diversutils.create_empty_graph(0, 0)
    for element_count in token_counter.values():
        diversutils.add_node(graph_index, element_count)
    diversutils.compute_relative_proportion(graph_index)

    entropy, _ = diversutils.individual_measure(graph_index, diversutils.DF_ENTROPY_SHANNON_WEAVER)
    variety = diversutils.individual_measure(graph_index, diversutils.DF_INDEX_RICHNESS)[0]
    balance = diversutils.individual_measure(graph_index, diversutils.DF_INDEX_SHANNON_EVENNESS)[0]
    return float(entropy), float(variety), float(balance)


try:
    import diversutils
except ImportError:
    diversutils = None

scores = {}
failed = []
for lang in a.langs or cfg["languages"]:
    pred_path = os.path.join(ROOT, f"results/preds/{a.variant}/{lang}/test.system.json")
    gold_path = os.path.join(ROOT, f"results/preds/{a.variant}/{lang}/gold_cut.json")
    if not os.path.exists(gold_path):
        gold_path = os.path.join(ROOT, f"results/gold_dev/{lang}/test.json")
    if not (os.path.exists(pred_path) and os.path.exists(gold_path)):
        print(lang, "missing gold or prediction file, skipped")
        failed.append(lang)
        continue

    pred = load(pred_path)
    gold_rows = load(gold_path)
    pred_ids = [str(item["source_sent_id"]) for item in pred]
    gold_by_id = {str(item["source_sent_id"]): item for item in gold_rows}
    unknown = [i for i in pred_ids if i not in gold_by_id]
    dupes = len(pred_ids) - len(set(pred_ids))
    if unknown or dupes:
        print(f"{lang} bad prediction file: {len(unknown)} ids not in dev gold, {dupes} duplicate ids")
        failed.append(lang)
        continue
    if len(pred_ids) < len(gold_rows):
        print(f"{lang} NOTE partial run: scoring {len(pred_ids)} of {len(gold_rows)} dev sentences")
    gold = [gold_by_id[i] for i in pred_ids]

    system = [str(item["prediction"]) for item in pred]
    originals, minimal, creative = [], [], []
    bad_labels = 0
    for item in gold:
        original = item.get("raw_text") or item.get("text") or ""
        ref_min, ref_cre = references(item)
        if not original or not ref_min or not ref_cre:
            bad_labels += 1
            continue
        originals.append(original)
        minimal.append(ref_min)
        creative.append(ref_cre)
    if bad_labels:
        print(f"{lang} {bad_labels} sentences without usable labels, skipped")
        system = [text for text, item in zip(system, gold)
                  if (item.get("raw_text") or item.get("text")) and all(references(item))]
    if not system:
        print(f"{lang} no usable sentences, skipped")
        failed.append(lang)
        continue

    entropy, variety, balance = compute_diversities(system, originals, diversutils)
    entropy_min, variety_min, balance_min = compute_diversities(minimal, originals, diversutils)
    entropy_cre, variety_cre, balance_cre = compute_diversities(creative, originals, diversutils)
    scores[lang] = entropy

    out = {
        "system": {"entropy": round(entropy, 3), "variety": round(variety, 3), "balance": round(balance, 3)},
        "minimal": {"entropy": round(entropy_min, 3), "variety": round(variety_min, 3), "balance": round(balance_min, 3)},
        "creative": {"entropy": round(entropy_cre, 3), "variety": round(variety_cre, 3), "balance": round(balance_cre, 3)},
    }
    with open(os.path.join(os.path.dirname(pred_path), "diversity.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    if not a.no_log:
        for metric, value in (
            ("diversity_entropy", entropy),
            ("diversity_variety", variety),
            ("diversity_balance", balance),
            ("diversity_entropy_minimal", entropy_min),
            ("diversity_variety_minimal", variety_min),
            ("diversity_balance_minimal", balance_min),
            ("diversity_entropy_creative", entropy_cre),
            ("diversity_variety_creative", variety_cre),
            ("diversity_balance_creative", balance_cre),
        ):
            log_result(a.member, a.variant, lang, a.seed, "dev", metric, round(value, 3))
    print(f"{lang}: entropy={entropy:.3f} variety={variety:.0f} balance={balance:.3f} "
          f"(minimal {entropy_min:.3f}/{variety_min:.0f}/{balance_min:.3f}; "
          f"creative {entropy_cre:.3f}/{variety_cre:.0f}/{balance_cre:.3f})")

if scores:
    print(f"macro diversity entropy over {len(scores)} languages: {sum(scores.values()) / len(scores):.3f}")
if failed:
    print("FAILED or skipped:", " ".join(failed))
    sys.exit(1)
