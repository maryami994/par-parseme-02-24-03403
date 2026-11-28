"""Row 1: zero-shot paraphrasing with a local open model on the dev split.
The model sees ONLY the plain sentence (no idiom span, no labels).
Output: results/preds/<variant>/<LANG>/test.system.json  (official prediction format)
Usage:  python scripts/run_zero_shot.py --variant 1_zero_shot [--langs FR PT] [--limit 20] [--dry]
--dry copies the input as the prediction (tests the pipeline without a GPU)."""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg, load_seeds, set_seed  # noqa: E402

NAMES = {"FR": "French", "KA": "Georgian", "EL": "Greek", "HE": "Hebrew", "JA": "Japanese",
         "LV": "Latvian", "FA": "Persian", "PL": "Polish", "PT": "Portuguese", "RO": "Romanian",
         "SL": "Slovenian", "SV": "Swedish", "UK": "Ukrainian"}
PROMPT = ("The following {lang} sentence contains exactly one idiomatic expression. "
          "Rewrite the sentence in {lang} so that the idiom is replaced by a literal, non-idiomatic "
          "wording with the same meaning. Keep the rest of the sentence unchanged. "
          "Output only the rewritten sentence.\n\nSentence: {text}")

ap = argparse.ArgumentParser()
ap.add_argument("--variant", default="1_zero_shot")
ap.add_argument("--langs", nargs="*")
ap.add_argument("--limit", type=int)
ap.add_argument("--batch", type=int, default=8)
ap.add_argument("--dry", action="store_true")
a = ap.parse_args()

cfg = load_cfg()
set_seed(load_seeds()["seeds"][0])
langs = a.langs or cfg["languages"]

if not a.dry:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    name = cfg["model_name"]
    tok = AutoTokenizer.from_pretrained(name, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(
        name, device_map="auto",
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
                                               bnb_4bit_quant_type="nf4"))
    model.eval()


def clean(s):
    """Keep the first non-empty line, drop an answer prefix and surrounding quotes."""
    lines = [ln.strip() for ln in s.strip().split("\n") if ln.strip()]
    s = lines[0] if lines else ""
    s = re.sub(r"^(rewritten sentence|sentence|output|answer)\s*:\s*", "", s, flags=re.I)
    return s.strip('"“”«»„').strip()


def generate(texts, lang):
    if a.dry:
        return list(texts)
    msgs = [tok.apply_chat_template([{"role": "user", "content": PROMPT.format(lang=NAMES[lang], text=t)}],
                                    tokenize=False, add_generation_prompt=True) for t in texts]
    enc = tok(msgs, return_tensors="pt", padding=True).to(model.device)
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=cfg["max_new_tokens"] * 2, do_sample=False)
    return [clean(tok.decode(o[enc["input_ids"].shape[1]:], skip_special_tokens=True)) for o in out]


for lang in langs:
    p = f"data/splits/{lang}.dev.json"
    if not os.path.exists(p):
        print(lang, "no dev split, skipped")
        continue
    with open(p, encoding="utf-8") as f:
        dev = json.load(f)[: a.limit]
    preds = []
    for i in range(0, len(dev), a.batch):
        chunk = dev[i:i + a.batch]
        for r, y in zip(chunk, generate([r["text"] for r in chunk], lang)):
            preds.append({"source_sent_id": r["raw"]["source_sent_id"], "prediction": y or r["text"]})
    path = f"results/preds/{a.variant}/{lang}/test.system.json"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(preds, f, ensure_ascii=False, indent=1)
    print(lang, len(preds), "predictions ->", path)
    for r, p_ in list(zip(dev, preds))[:3]:      # eyeball check: does the idiom disappear?
        print("   IN :", r["text"])
        print("   OUT:", p_["prediction"])
