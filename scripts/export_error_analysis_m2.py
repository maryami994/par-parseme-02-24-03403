"""M2 error analysis: the prompted generator on the dev split (no GPU needed).

Reads data/splits/<LANG>.dev.json, results/spans/xlmr_base/<LANG>/expressions.json and
results/preds/<variant>/<LANG>/test.system.json for the M2 runs below.

Writes results/error_analysis/:
  m2_all_dev.csv       every dev sentence: each run's output and gate result, and automatic flags
                       for the main run (m2_fs1_hint_retry)
  m2_sample.csv        20 sentences of the main run to read one by one (seeded; covers every language)
  m2_error_counts.md   counts per language

The gate and the finder outcome are the functions of export_error_analysis.py (M1).

Usage: python scripts/export_error_analysis_m2.py
"""
import csv
import json
import os
import random
import re
import sys

import regex

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from export_error_analysis import finder_outcome, gate_pass, load_preds  # noqa: E402
from src.common import load_cfg, load_seeds  # noqa: E402

RUNS = ["m2_fs1", "m2_fs1_hint", "m2_fs1_hint_tgt", "m2_fs1_hint_retry"]
MAIN = "m2_fs1_hint_retry"
SCRIPTS = ["Latin", "Cyrillic", "Greek", "Hebrew", "Arabic", "Georgian", "Han"]
FLAGS = ["zero_finder_miss", "zero_finder_partial", "zero_finder_exact", "unchanged", "cut_off", "new_script"]


def scripts_in(s):
    return {n for n in SCRIPTS if regex.search(rf"\p{{Script={n}}}", s)}


def flags(raw, out, gate, finder):
    f = []
    if gate == "zero":
        f.append(f"zero_finder_{finder}")
    if " ".join(raw.split()) == " ".join(out.split()):
        f.append("unchanged")
    # cut off: the output is an unfinished beginning of a long input
    if len(out) < 0.8 * len(raw) and raw.startswith(out[:-3]) and not re.search(r"[.!?。…\"”»]$", out):
        f.append("cut_off")
    if scripts_in(out) - scripts_in(raw):       # a writing system that the input does not use
        f.append("new_script")
    return f


def main():
    cfg = load_cfg()
    langs = cfg["languages"]
    out_dir = os.path.join(ROOT, "results/error_analysis")
    table = []
    for lang in langs:
        dev = json.load(open(os.path.join(ROOT, f"data/splits/{lang}.dev.json"), encoding="utf-8"))
        sp = os.path.join(ROOT, f"results/spans/xlmr_base/{lang}/expressions.json")
        named = {str(x["source_sent_id"]): x["expression"] for x in json.load(open(sp, encoding="utf-8"))}
        preds = {v: load_preds(v, lang) for v in RUNS}
        for r in dev:
            sid, raw, tagged = str(r["raw"]["source_sent_id"]), r["text"], r["tagged"]
            gold = " ... ".join(re.findall(r"\[\[(.*?)\]\]", tagged))
            row = dict(lang=lang, source_sent_id=sid, mwe_type=r["mwe_type"], gold_expression=gold,
                       finder_expression=named.get(sid, ""), finder=finder_outcome(gold, named.get(sid), lang),
                       input=raw, minimal_ref=r.get("minimal") or "", creative_ref=r.get("creative") or "")
            for v in RUNS:
                if sid not in preds[v]:
                    sys.exit(f"missing prediction: {v} {lang} (run the M2 experiments first)")
                row[f"{v}_output"] = preds[v][sid]
                row[f"{v}_gate"] = "pass" if gate_pass(tagged, raw, preds[v][sid], lang) else "zero"
            row["flags"] = " ".join(flags(raw, row[f"{MAIN}_output"], row[f"{MAIN}_gate"], row["finder"]))
            table.append(row)

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "m2_all_dev.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0])); w.writeheader(); w.writerows(table)

    # sample: one random sentence per language, then more from the flagged ones, 20 in total
    pool = list(table)
    random.Random(load_seeds()["split_seed"]).shuffle(pool)
    sample = [next(t for t in pool if t["lang"] == L) for L in langs]
    for t in pool:
        if len(sample) < 20 and t["flags"] and t not in sample:
            sample.append(t)
    sample.sort(key=lambda t: (t["lang"], t["source_sent_id"]))
    cols = ["lang", "source_sent_id", "mwe_type", "gold_expression", "finder_expression", "finder", "input",
            f"{MAIN}_output", f"{MAIN}_gate", "flags", "minimal_ref", "creative_ref"]
    with open(os.path.join(out_dir, "m2_sample.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(sample)

    head = ["", "| | " + " | ".join(langs) + " | all |", "|" + "---|" * (len(langs) + 2)]
    line = lambda name, c: f"| {name} | " + " | ".join(map(str, c)) + f" | {sum(c)} |"
    lines = [f"# M2 error analysis: automatic counts (dev, {len(table)} sentences)", "",
             "Gate = official MWE-deletion test (Japanese approximate).", "", "## Zeros per language and run"] + head
    for v in RUNS:
        lines.append(line(f"`{v}`", [sum(t["lang"] == L and t[f"{v}_gate"] == "zero" for t in table) for L in langs]))
    lines += ["", f"## Flags of `{MAIN}` (one sentence can have several)"] + head
    for fl in FLAGS:
        lines.append(line(fl, [sum(t["lang"] == L and fl in t["flags"].split() for t in table) for L in langs]))
    lines += ["", f"## `{MAIN}` zeros by MWE type", ""]
    for ty in ("VID", "NID", "AdjID"):
        sub = [t for t in table if t["mwe_type"] == ty]
        lines.append(f"- {ty}: {sum(t[f'{MAIN}_gate'] == 'zero' for t in sub)} of {len(sub)}")
    open(os.path.join(out_dir, "m2_error_counts.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
