"""M1 error analysis: one sheet per dev sentence comparing the finder and rows 1, 3, 4, plus a small
sample to rate by hand on the organizers' manual scale.

Reads (all local, no GPU): data/splits/<LANG>.dev.json, results/spans/xlmr_base/<LANG>/expressions.json,
results/preds/<variant>/<LANG>/test.system.json for 2_zs_prompt_v2 (row 1), 3_v2_predhint (row 3),
8_v2_goldhint (row 4).

Writes results/error_analysis/:
  m1_all_dev.csv        all 315 dev sentences: gold and predicted expression, finder outcome,
                        each row's output and whether it passes the official gate, and an
                        automatic error category for row 3
  m1_rating_sample.csv  20 sentences to rate by hand (seeded; covers every language and every
                        category); empty columns I, S, G (0 to 3, as the organizers' manual score),
                        error_type and notes
  m1_error_counts.md    counts per category and per language, ready for the paper

Gate: the same test as has_mwe_been_deleted() in tools/evaluate.py (space tokens, punctuation
stripped, d'/hyphen merging). Japanese uses a substring approximation because the official gate
tokenises with spaCy; Japanese gate values are marked approximate.

Usage: python scripts/export_error_analysis.py [--finder xlmr_base] [--sample 20]
"""
import argparse
import collections
import csv
import difflib
import json
import os
import random
import re
import sys

import regex

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.common import load_cfg, load_seeds  # noqa: E402

ROWS = {"row1": "2_zs_prompt_v2", "row3": "3_v2_predhint", "row4": "8_v2_goldhint"}
PUNCT = r"[^\p{L}\p{N}\p{M}\p{Join_Control}'’`\-‐-‒–—―־]+"     # as in evaluate.py
CATEGORIES = {
    "pass": "passes the gate",
    "finder_miss": "finder found no gold word, generator changed other words",
    "finder_partial": "finder found part of the expression, generator changed the wrong part",
    "generator_kept": "finder found the expression, generator still kept all its words",
}


def merge_special_case(tokens):          # copied from evaluate.py
    merged, i = [], 0
    while i < len(tokens):
        if i + 1 < len(tokens) and (tokens[i] == "d'" or tokens[i + 1].startswith("-")):
            merged.append(tokens[i] + tokens[i + 1]); i += 2
        else:
            merged.append(tokens[i]); i += 1
    return merged


def gold_tokens(tagged):
    toks = []
    for m in re.findall(r"\[\[(.*?)\]\]", tagged):
        toks.extend(m.strip().split())
    return merge_special_case(toks)


def gate_pass(tagged, raw, pred, lang):
    """Official MWE-deletion test (approximate for Japanese)."""
    if lang == "JA":
        return not all(seg.replace(" ", "") in pred for seg in re.findall(r"\[\[(.*?)\]\]", tagged))
    mwe = gold_tokens(tagged)
    src, hyp = raw.split(), pred.split()
    removed = [regex.sub(PUNCT, "", t) for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, src, hyp).get_opcodes()
               if tag in ("delete", "replace") for t in src[i1:i2]]
    return any(t in mwe for t in removed)


def words(s):
    s = re.sub(r"\s+(?=-)|(?<=['’])\s+", "", s or "")
    return [w for w in (re.sub(r"[^\w'’-]+", "", t).lower() for t in s.split()) if w]


def finder_outcome(gold, named, lang):
    if lang == "JA":
        g, n = gold.replace(" ", ""), (named or "").replace(" ", "")
        if g == n:
            return "exact"
        return "partial" if n and any(g[i:i + 2] in n for i in range(max(len(g) - 1, 1))) else "miss"
    g, n = words(gold), words(named)
    if sorted(g) == sorted(n):
        return "exact"
    return "partial" if set(g) & set(n) else "miss"


def load_preds(variant, lang):
    p = os.path.join(ROOT, f"results/preds/{variant}/{lang}/test.system.json")
    if not os.path.exists(p):
        return {}
    return {str(x["source_sent_id"]): x["prediction"] for x in json.load(open(p, encoding="utf-8"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--finder", default="xlmr_base")
    ap.add_argument("--sample", type=int, default=20)
    a = ap.parse_args()
    cfg = load_cfg()
    out_dir = os.path.join(ROOT, "results/error_analysis")
    os.makedirs(out_dir, exist_ok=True)
    table, missing = [], set()
    for lang in cfg["languages"]:
        dev = json.load(open(os.path.join(ROOT, f"data/splits/{lang}.dev.json"), encoding="utf-8"))
        sp = os.path.join(ROOT, f"results/spans/{a.finder}/{lang}/expressions.json")
        named = {str(x["source_sent_id"]): x["expression"] for x in json.load(open(sp, encoding="utf-8"))} if os.path.exists(sp) else {}
        preds = {k: load_preds(v, lang) for k, v in ROWS.items()}
        for k, v in preds.items():
            if not v:
                missing.add(f"{ROWS[k]}/{lang}")
        for r in dev:
            sid, raw, tagged = str(r["raw"]["source_sent_id"]), r["text"], r["tagged"]
            gold = " ... ".join(re.findall(r"\[\[(.*?)\]\]", tagged))
            row = dict(lang=lang, source_sent_id=sid, mwe_type=r["mwe_type"], gold_expression=gold,
                       finder_expression=named.get(sid, ""),
                       finder=finder_outcome(gold, named.get(sid), lang) if sid in named else "",
                       input=raw, minimal_ref=r.get("minimal") or "", creative_ref=r.get("creative") or "")
            for k in ROWS:
                out = preds[k].get(sid, "")
                row[f"{k}_output"] = out
                row[f"{k}_gate"] = ("pass" if gate_pass(tagged, raw, out, lang) else "zero") if out else ""
            g3, f = row["row3_gate"], row["finder"]
            row["row3_category"] = ("" if not g3 else "pass" if g3 == "pass" else
                                    "generator_kept" if f == "exact" else
                                    "finder_partial" if f == "partial" else "finder_miss")
            row["gate_approximate"] = "yes" if lang == "JA" else ""
            table.append(row)
    if missing:
        print("WARNING: missing predictions for", ", ".join(sorted(missing)))

    cols = list(table[0].keys())
    with open(os.path.join(out_dir, "m1_all_dev.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(table)

    # rating sample: seeded, at least one sentence per language, every row-3 category represented
    rng = random.Random(load_seeds()["split_seed"])
    pool = [t for t in table if t["row3_output"]]
    rng.shuffle(pool)
    sample, seen_lang, seen_cat = [], set(), set()
    for t in pool:                                   # first pass: cover languages and categories
        if (t["lang"] not in seen_lang or t["row3_category"] not in seen_cat) and len(sample) < a.sample:
            sample.append(t); seen_lang.add(t["lang"]); seen_cat.add(t["row3_category"])
    for t in pool:                                   # fill up
        if len(sample) >= a.sample:
            break
        if t not in sample:
            sample.append(t)
    sample.sort(key=lambda t: (t["lang"], t["source_sent_id"]))
    rate_cols = ["lang", "source_sent_id", "mwe_type", "gold_expression", "finder_expression", "finder", "input",
                 "row3_output", "row3_gate", "row3_category", "minimal_ref", "creative_ref",
                 "I_idiom_sense_0to3", "S_sentence_sense_0to3", "G_grammar_0to3", "error_type", "notes"]
    with open(os.path.join(out_dir, "m1_rating_sample.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rate_cols, extrasaction="ignore"); w.writeheader(); w.writerows(sample)

    # counts for the paper
    langs = cfg["languages"]
    lines = ["# M1 error analysis: automatic counts (dev, 315 sentences)", "",
             f"Finder: `{a.finder}`. Row 3 = generator with the finder's expression. Gate = official MWE-deletion test "
             "(Japanese approximate).", "", "## Finder outcome per language", "",
             "| | " + " | ".join(langs) + " | all |", "|" + "---|" * (len(langs) + 2)]
    for oc in ("exact", "partial", "miss"):
        c = [sum(1 for t in table if t["lang"] == L and t["finder"] == oc) for L in langs]
        lines.append(f"| {oc} | " + " | ".join(map(str, c)) + f" | {sum(c)} |")
    lines += ["", "## Row 3 outcome per language", "", "| | " + " | ".join(langs) + " | all |",
              "|" + "---|" * (len(langs) + 2)]
    for cat, desc in CATEGORIES.items():
        c = [sum(1 for t in table if t["lang"] == L and t["row3_category"] == cat) for L in langs]
        lines.append(f"| {cat} ({desc}) | " + " | ".join(map(str, c)) + f" | {sum(c)} |")
    lines += ["", "## Gate pass rate per row (all languages)", ""]
    for k, v in ROWS.items():
        g = [t[f"{k}_gate"] for t in table if t[f"{k}_gate"]]
        lines.append(f"- {k} (`{v}`): {sum(x == 'pass' for x in g)}/{len(g)} pass")
    lines += ["", "## Row 3 outcome by MWE type", ""]
    for ty in ("VID", "NID", "AdjID"):
        sub = [t for t in table if t["mwe_type"] == ty and t["row3_category"]]
        cnt = collections.Counter(t["row3_category"] for t in sub)
        lines.append(f"- {ty} (n={len(sub)}): " + ", ".join(f"{k} {cnt.get(k, 0)}" for k in CATEGORIES))
    open(os.path.join(out_dir, "m1_error_counts.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {out_dir}/m1_all_dev.csv ({len(table)} rows), m1_rating_sample.csv ({len(sample)} rows), m1_error_counts.md")


if __name__ == "__main__":
    main()
