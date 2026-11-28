"""Zero-shot paraphrasing with a local open model on the dev split (no training, no examples).
The model sees ONLY the plain sentence (no idiom span, no labels), both on dev and at test time.
Output: results/preds/<variant>/<LANG>/test.system.json  (official prediction format)

Usage:
  python scripts/run_zero_shot.py --variant 1_zero_shot                       # row 1: prompt v1
  python scripts/run_zero_shot.py --variant 2_zs_prompt_v2 --prompt v2        # prompt v2
  python scripts/run_zero_shot.py --variant 3_zs_v2_retry --prompt v2 --retry # v2 + copy-retry
  options: [--langs FR PT] [--limit 20] [--batch 8] [--dry]

--prompt v1  original instruction ("replace the idiom by a literal wording").
--prompt v2  says the expression may be nominal/adjectival and may LOOK literal, and that its
             words must be replaced. Motivation: on FR dev, v1 copied 18/19 sentences unchanged,
             mostly nominal expressions such as "familles nobles" that the model did not see as idioms.
--retry      if an output equals the input (after whitespace normalisation) the idiom is certainly
             still there (score 0), so ask again in the same chat, saying the answer was unchanged.
             Uses no gold information, so it is allowed at test time.
--dry        no GPU: the first pass copies the input; the retry pass drops the first word.
             Tests the plumbing only.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.common import load_cfg, load_seeds, set_seed  # noqa: E402

NAMES = {"FR": "French", "KA": "Georgian", "EL": "Greek", "HE": "Hebrew", "JA": "Japanese",
         "LV": "Latvian", "FA": "Persian", "PL": "Polish", "PT": "Portuguese", "RO": "Romanian",
         "SL": "Slovenian", "SV": "Swedish", "UK": "Ukrainian", "EN": "English", "IT": "Italian"}
PROMPTS = {
    "v1": ("The following {lang} sentence contains exactly one idiomatic expression. "
           "Rewrite the sentence in {lang} so that the idiom is replaced by a literal, non-idiomatic "
           "wording with the same meaning. Keep the rest of the sentence unchanged. "
           "Output only the rewritten sentence.\n\nSentence: {text}"),
    "v2": ("The following {lang} sentence contains exactly one idiomatic multiword expression: a fixed "
           "combination of words used as a unit. It can be verbal (like \"kick the bucket\"), nominal "
           "(like \"red tape\" or \"high school\") or adjectival, and it may look literal.\n"
           "Rewrite the sentence in {lang} so that this expression no longer occurs: replace its words "
           "with different words that keep the same meaning. Do not reuse the words of the expression. "
           "Keep the rest of the sentence as it is. Output only the rewritten sentence, with no "
           "explanation.\n\nSentence: {text}"),
}
RETRY = ("Your sentence is identical to the original, so the multiword expression is still there. "
         "Find the expression and rewrite the sentence again, replacing the words of the expression "
         "with other {lang} words that keep the meaning. Output only the rewritten sentence.")

ap = argparse.ArgumentParser()
ap.add_argument("--variant", default="1_zero_shot")
ap.add_argument("--prompt", choices=sorted(PROMPTS), default="v1")
ap.add_argument("--retry", action="store_true")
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


def same(x, y):
    return " ".join(x.split()) == " ".join(y.split())


def chat(text, lang, previous=None):
    """The conversation for one sentence; with `previous`, adds the retry turn."""
    msgs = [{"role": "user", "content": PROMPTS[a.prompt].format(lang=NAMES[lang], text=text)}]
    if previous is not None:
        msgs += [{"role": "assistant", "content": previous},
                 {"role": "user", "content": RETRY.format(lang=NAMES[lang])}]
    return msgs


def generate(convs, dry_out):
    if a.dry:
        return dry_out
    prompts = [tok.apply_chat_template(c, tokenize=False, add_generation_prompt=True) for c in convs]
    enc = tok(prompts, return_tensors="pt", padding=True).to(model.device)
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
    texts = [r["text"] for r in dev]

    outs = []
    for i in range(0, len(texts), a.batch):
        chunk = texts[i:i + a.batch]
        outs += generate([chat(t, lang) for t in chunk], dry_out=list(chunk))
    outs = [y or t for y, t in zip(outs, texts)]          # empty output -> copy (scores 0)

    copied = [k for k, (y, t) in enumerate(zip(outs, texts)) if same(y, t)]
    n_copied, n_fixed = len(copied), 0
    if a.retry and copied:
        for i in range(0, len(copied), a.batch):
            ks = copied[i:i + a.batch]
            new = generate([chat(texts[k], lang, previous=outs[k]) for k in ks],
                           dry_out=[" ".join(texts[k].split()[1:]) for k in ks])
            for k, y in zip(ks, new):
                if y and not same(y, texts[k]):
                    outs[k], n_fixed = y, n_fixed + 1

    preds = [{"source_sent_id": r["raw"]["source_sent_id"], "prediction": y} for r, y in zip(dev, outs)]
    path = f"results/preds/{a.variant}/{lang}/test.system.json"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(preds, f, ensure_ascii=False, indent=1)
    print(f"{lang} {len(preds)} predictions -> {path}  (prompt {a.prompt}; copied input: {n_copied}"
          + (f", fixed by retry: {n_fixed}, still copied: {n_copied - n_fixed})" if a.retry else ")"))
    for t, y in list(zip(texts, outs))[:3]:      # eyeball check: does the idiom disappear?
        print("   IN :", t)
        print("   OUT:", y)
