"""Cut a dev split from the training data, per language, with a fixed seed.
Output: data/splits/<LANG>.train.json and data/splits/<LANG>.dev.json
Usage:  python scripts/make_dev_split.py"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg, load_seeds  # noqa: E402
from src.data import load_language  # noqa: E402

cfg = load_cfg()
seed = load_seeds()["split_seed"]
os.makedirs("data/splits", exist_ok=True)
for lang in cfg["languages"]:
    rows = load_language(lang, "train", cfg)
    if not rows:
        print(lang, "WARNING: no training records, skipped")
        continue
    random.Random(seed).shuffle(rows)
    n_dev = min(max(10, int(len(rows) * cfg["dev_fraction"])), len(rows) // 2)
    for name, part in (("dev", rows[:n_dev]), ("train", rows[n_dev:])):
        with open(f"data/splits/{lang}.{name}.json", "w", encoding="utf-8") as f:
            json.dump(part, f, ensure_ascii=False)
    print(lang, "train", len(rows) - n_dev, "dev", n_dev)
