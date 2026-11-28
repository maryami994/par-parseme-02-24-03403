"""Check that the loader reads the real files correctly. Run it after inspect_data.py.
Usage:  python scripts/check_data.py
Good output: every language has records, an idiom for (almost) every record, and a paraphrase."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg  # noqa: E402
from src.data import load_language  # noqa: E402

cfg = load_cfg()
print(f"{'lang':5}{'records':>9}{'idiom':>8}{'minimal':>9}{'creative':>10}{'tagged!=raw':>13}")
problems = []
for lang in cfg["languages"]:
    rows = load_language(lang, "train", cfg)
    if not rows:
        problems.append(f"{lang}: no training records found")
        print(f"{lang:5}{0:>9}")
        continue
    n = len(rows)
    idi = sum(bool(r["idiom"]) for r in rows)
    mini = sum(bool(r["minimal"]) for r in rows)
    cre = sum(bool(r["creative"]) for r in rows)
    diff = sum(bool(r["tagged"]) and r["tagged"] != r["text"] for r in rows)
    print(f"{lang:5}{n:>9}{idi:>8}{mini:>9}{cre:>10}{diff:>13}")
    if idi < 0.9 * n:
        problems.append(f"{lang}: idiom found for only {idi}/{n} records (fix FIELDS or TAG_PATTERNS in src/data.py)")
    if mini + cre == 0:
        problems.append(f"{lang}: no paraphrase fields found (fix FIELDS in src/data.py)")

first = next((load_language(l, "train", cfg) for l in cfg["languages"] if load_language(l, "train", cfg)), [])
if first:
    r = first[0]
    print("\nExample record")
    for k in ("id", "lang", "text", "tagged", "idiom", "minimal", "creative"):
        print(f"  {k:9}: {r[k]}")
print("\nPROBLEMS:" if problems else "\nNo problems found.")
for p in problems:
    print(" -", p)
