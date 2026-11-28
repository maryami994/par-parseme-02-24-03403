"""Write the dev gold files and the organizers' baseline restricted to the same dev sentences,
both in the official format, so evaluate.py can score them on identical data.
Needs: python scripts/make_dev_split.py first.
Output: results/gold_dev/<LANG>/test.json
        results/preds/0_organizer_baseline/<LANG>/test.system.json
Usage:  python scripts/make_dev_gold.py"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg  # noqa: E402
from src.data import load_baseline_predictions  # noqa: E402

cfg = load_cfg()
for lang in cfg["languages"]:
    p = f"data/splits/{lang}.dev.json"
    if not os.path.exists(p):
        print(lang, "no dev split, skipped")
        continue
    with open(p, encoding="utf-8") as f:
        dev = json.load(f)
    gold = [r["raw"] for r in dev]                      # original official rows
    base = load_baseline_predictions(lang, cfg)
    pred = [{"source_sent_id": r["raw"]["source_sent_id"], "prediction": base[str(r["raw"]["source_sent_id"])]}
            for r in dev if str(r["raw"]["source_sent_id"]) in base]
    for path, obj in ((f"results/gold_dev/{lang}/test.json", gold),
                      (f"results/preds/0_organizer_baseline/{lang}/test.system.json", pred)):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
    print(lang, "gold", len(gold), "organizer predictions on dev", len(pred))
