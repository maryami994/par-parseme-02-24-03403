"""Score one variant on the dev split with the OFFICIAL evaluate.py and log it.
Usage: python scripts/score_dev.py --variant 1_zero_shot [--langs FR PT] [--no-log]
Reads results/preds/<variant>/<LANG>/test.system.json and results/gold_dev/<LANG>/test.json.
Logs auto_bertscore and zero_rate per language to results/log.csv, prints the macro-average.

Why the gold is cut: evaluate.py merges gold and predictions by source_sent_id and then reads
item["prediction"] for EVERY gold sentence, so a gold sentence with no prediction crashes it
(KeyError: 'prediction'). We therefore score only the predicted sentences, against a gold file cut
to exactly those ids, and say so when the run is partial (e.g. --limit).

Format check first: every prediction file is validated against the official schema
(tools/test.system.schema.json) with the json-spec CLI, exactly as tools/evaluate-system.sh does on
Codabench. A file that fails is not scored. If the CLI is not installed (pip install "json-spec[cli]"),
a built-in check of the same schema is used and the output says so."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.common import load_cfg, log_result  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--variant", required=True)
ap.add_argument("--langs", nargs="*")
ap.add_argument("--member", default="M1")
ap.add_argument("--seed", type=int, default=0, help="seed written to the log")
ap.add_argument("--no-log", action="store_true", help="print scores but do not write results/log.csv")
ap.add_argument("--evaluator", help="path to evaluate.py (default: the official one in data_dir/tools)")
a = ap.parse_args()
cfg = load_cfg()
evaluator = os.path.abspath(a.evaluator or os.path.join(cfg["data_dir"], "tools", "evaluate.py"))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


SCHEMA = os.path.join(os.path.dirname(evaluator), "test.system.schema.json")
if not os.path.exists(SCHEMA):
    SCHEMA = os.path.join(ROOT, cfg["data_dir"], "tools", "test.system.schema.json")


def validate(path):
    """(ok, checker, message). Official schema via the json-spec CLI; built-in check of the same schema
    (array of objects with string source_sent_id and string prediction, both required) otherwise."""
    cli = shutil.which("json")
    if cli and os.path.exists(SCHEMA):
        r = subprocess.run([cli, "validate", "--schema-file", SCHEMA, "--document-file", path],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode == 0, "official schema (json-spec)", (r.stderr or r.stdout).strip()[-300:]
    try:
        data = load(path)
    except Exception as e:  # noqa: BLE001
        return False, "built-in schema check", f"not valid JSON: {e}"
    if not isinstance(data, list):
        return False, "built-in schema check", "top level is not an array"
    for i, x in enumerate(data):
        if not isinstance(x, dict) or not all(isinstance(x.get(k), str) for k in ("source_sent_id", "prediction")):
            return False, "built-in schema check", f"record {i} needs string 'source_sent_id' and 'prediction': {str(x)[:120]}"
    return True, "built-in schema check (json-spec CLI not installed)", ""


def show(label, s, n=1500):
    s = s or ""
    if len(s) > 2 * n:
        s = s[:n] + "\n   [...]\n" + s[-n:]
    print(f"   --- {label} ---\n{s}")


scores, failed = {}, []
for lang in a.langs or cfg["languages"]:
    gold_p = os.path.join(ROOT, f"results/gold_dev/{lang}/test.json")
    pred_p = os.path.join(ROOT, f"results/preds/{a.variant}/{lang}/test.system.json")
    if not (os.path.exists(gold_p) and os.path.exists(pred_p)):
        print(lang, "missing gold or prediction file, skipped")
        failed.append(lang)
        continue

    ok, checker, msg = validate(pred_p)
    if not ok:
        print(f"{lang} format check FAILED ({checker}): {msg}")
        failed.append(lang)
        continue
    if lang == (a.langs or cfg["languages"])[0]:
        print(f"format check: {checker}")
    gold, pred = load(gold_p), load(pred_p)
    pred_ids = [str(p["source_sent_id"]) for p in pred]
    gold_by_id = {str(g["source_sent_id"]): g for g in gold}
    unknown = [i for i in pred_ids if i not in gold_by_id]
    dupes = len(pred_ids) - len(set(pred_ids))
    if unknown or dupes or any("prediction" not in p for p in pred):
        print(f"{lang} bad prediction file: {len(unknown)} ids not in dev gold, {dupes} duplicate ids"
              f"{', some records lack a prediction key' if any('prediction' not in p for p in pred) else ''}")
        failed.append(lang)
        continue
    if len(pred_ids) < len(gold):
        print(f"{lang} NOTE partial run: scoring {len(pred_ids)} of {len(gold)} dev sentences")

    # Gold cut to the predicted sentences, in prediction order. Kept next to the predictions.
    cut_p = os.path.join(os.path.dirname(pred_p), "gold_cut.json")
    with open(cut_p, "w", encoding="utf-8") as f:
        json.dump([gold_by_id[i] for i in pred_ids], f, ensure_ascii=False, indent=1)

    ja = ["--is_JA"] if lang == "JA" else []
    r = subprocess.run([sys.executable, evaluator] + ja + [cut_p, pred_p], cwd=os.path.dirname(evaluator),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    note = ""
    err = (r.stderr.strip().splitlines() or ["no output"])[-1]
    if r.returncode != 0 and "Average f-bertscore" in r.stdout:
        # evaluate.py printed the official performance block and crashed afterwards, in its diversity
        # part (diversutils IndexError when almost no word changed): keep its official scores.
        note = f"  (evaluate.py printed its scores, then crashed in the diversity part: {err[:70]})"
    elif r.returncode != 0 or "Average f-bertscore" not in r.stdout:
        # evaluate.py crashed before printing the scores, e.g. no sentence passes the gate (empty
        # BERTScore input); eval_fallback.py reruns the official gate + BERTScore functions.
        fb = subprocess.run([sys.executable, os.path.join(ROOT, "scripts/eval_fallback.py"), evaluator, cut_p, pred_p] + ja,
                            cwd=os.path.dirname(evaluator), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if fb.returncode == 0 and "Average f-bertscore" in fb.stdout:
            note = f"  (evaluate.py crashed: {err[:90]}; scored by the official gate + BERTScore functions, no diversity)"
            r = fb
        else:
            print(f"{lang} evaluate.py failed (exit code {r.returncode}), and so did the fallback")
            show("stdout", r.stdout)
            show("stderr", r.stderr)
            show("fallback stderr", fb.stderr)
            failed.append(lang)
            continue
    m = re.search(r"Average f-bertscore for the current system:\s*([\d.]+)", r.stdout)
    n = re.search(r"Number of evaluated elements:\s*(\d+)", r.stdout)
    z = re.search(r"Number of elements with a 0 score \(MWE not deleted\):\s*(\d+)", r.stdout)
    if not (m and n and z):
        print(f"{lang} could not read the scores from the evaluator output")
        show("stdout", r.stdout)
        failed.append(lang)
        continue

    with open(os.path.join(os.path.dirname(pred_p), "results.txt"), "w", encoding="utf-8") as f:
        f.write(r.stdout)
    # "evaluated elements" counts only sentences whose idiom was removed; the zeros are the rest.
    total = int(n.group(1)) + int(z.group(1))
    auto, zero = float(m.group(1)), int(z.group(1)) / total
    scores[lang] = auto
    if not a.no_log:
        log_result(a.member, a.variant, lang, a.seed, "dev", "auto_bertscore", round(auto, 2))
        log_result(a.member, a.variant, lang, a.seed, "dev", "zero_rate", round(zero, 3))
    print(f"{lang}: auto={auto:.2f} zero_rate={zero:.2f} n={total}{note}")

if scores:
    print(f"macro auto over {len(scores)} languages: {sum(scores.values()) / len(scores):.2f}")
if failed:
    print("FAILED or skipped:", " ".join(failed))
    sys.exit(1)
