"""Check that the loader reads the real files correctly. Run it after inspect_data.py.
Usage:  python scripts/check_data.py
Good output: every language has records, one idiom per record, paraphrases, unique ids,
blind records equal to train records, and baseline predictions that match the train ids."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg  # noqa: E402
from src.data import load_baseline_predictions, load_language  # noqa: E402

cfg = load_cfg()
print(f"{'lang':5}{'train':>7}{'uniq':>6}{'idiom':>7}{'minim':>7}{'creat':>7}{'blind':>7}{'base':>6}{'match':>7}")
problems, first = [], None
for lang in cfg["languages"]:
    rows = load_language(lang, "train", cfg)
    blind = load_language(lang, "train", cfg, blind=True)
    base = load_baseline_predictions(lang, cfg)
    if not rows:
        problems.append(f"{lang}: no training records found")
        print(f"{lang:5}{0:>7}")
        continue
    first = first or rows[0]
    n = len(rows)
    ids = {r["id"] for r in rows}
    idi = sum(bool(r["idiom"]) for r in rows)
    mini = sum(bool(r["minimal"]) for r in rows)
    cre = sum(bool(r["creative"]) for r in rows)
    match = len(ids & set(base))
    print(f"{lang:5}{n:>7}{len(ids):>6}{idi:>7}{mini:>7}{cre:>7}{len(blind):>7}{len(base):>6}{match:>7}")
    if len(ids) != n:
        problems.append(f"{lang}: {n - len(ids)} duplicate ids (splitting by id would leak, tell M1)")
    if idi < 0.98 * n:
        problems.append(f"{lang}: idiom found for only {idi}/{n} records (fix TAG_PATTERNS in src/data.py)")
    if mini + cre == 0:
        problems.append(f"{lang}: no paraphrases found (fix parse_labels in src/data.py)")
    if len(blind) != n:
        problems.append(f"{lang}: {len(blind)} blind records vs {n} train records")
    if base and match != len(base):
        problems.append(f"{lang}: only {match}/{len(base)} baseline ids match the training ids")

if first:
    print("\nExample record")
    for k in ("id", "lang", "text", "tagged", "idiom", "idiom_spans", "mwe_type", "minimal", "creative"):
        print(f"  {k:11}: {first[k]}")
print("\nPROBLEMS:" if problems else "\nNo problems found.")
for p in problems:
    print(" -", p)
