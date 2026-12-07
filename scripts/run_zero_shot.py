"""Prompted paraphrasing with a local open model on the dev split (no fine-tuning).
The model sees ONLY the plain sentence (no idiom span, no labels). Few-shot examples, when used,
come from the TRAIN split of the same language, never from dev.
Output: results/preds/<variant>/<LANG>/test.system.json  (official prediction format)
        results/preds/<variant>/<LANG>/expressions.json  (v3 only: the expression the model named)
        results/preds/<variant>/run_config.json           (the exact options of the run)

Usage:
  python scripts/run_zero_shot.py --variant 1_zero_shot                              # prompt v1
  python scripts/run_zero_shot.py --variant 2_zs_prompt_v2 --prompt v2               # prompt v2
  python scripts/run_zero_shot.py --variant 4_zs_v3_verify --prompt v3 --retry       # name, rewrite, check
  python scripts/run_zero_shot.py --variant 5_fs3_v3_verify --prompt v3 --retry --shots 3
  python scripts/run_zero_shot.py --variant 7_gemma27b_v2 --prompt v2 --model google/gemma-3-27b-it
  python scripts/run_zero_shot.py --variant 8_v2_goldhint --prompt v2 --retry --hint gold   # dev upper bound
  python scripts/run_zero_shot.py --variant 9_zs_org_prompt --prompt org                    # organizers' prompt
  options: [--langs FR PT] [--limit 20] [--batch 8] [--dry] [--show-prompt] [--quant 4bit|8bit|none]

--prompt v1  "replace the idiom by a literal wording". On FR dev it copied 18/19 sentences.
--prompt v2  says the expression may be nominal/adjectival and may LOOK literal, and that its words
             must be replaced. FR dev: 53.39, but 5 of 8 zeros changed OTHER words of the sentence.
--prompt v3  the model first names the expression, then rewrites it, keeping names, titles, numbers
             and dates unchanged. Answer format: "EXPRESSION: ..." and "SENTENCE: ..." lines.
--prompt org the organizers' baseline prompt (racai-ai/mwe_baseline): their system message and user
             template word for word, LANG filled in. Run it with no --retry, no --shots and no --hint to
             match their setup; it changes only the model compared with row 0 (gpt-oss -> our model).
--retry      ask again in the same chat when the answer certainly scores 0:
             the output equals the input, or (v3) every word of the named expression is still there.
             Uses only the model's own answer, no gold information, so it is allowed at test time.
--shots K    K solved examples from the train split of the same language, as earlier chat turns
             (sentence -> expression + minimal paraphrase). Chosen with the fixed seed, cycling
             through the MWE types so that VID, NID and AdjID all appear. Same examples for every
             sentence of a language. K=0 is zero-shot.
--dry        no GPU: the first answer copies the input, the retry drops the first word.
             Tests the plumbing only.

Model (default: model_name in configs/config.yaml, i.e. the logged runs):
--model NAME     any Hugging Face chat model, e.g. google/gemma-3-27b-it, Qwen/Qwen2.5-14B-Instruct.
                 Gated models (Gemma) need HF_TOKEN in the environment and the license accepted.
--quant Q        4bit (default, fits Kaggle T4s), 8bit, or none (bf16/fp16, needs the most memory).
                 Rough memory for a 27B model: 4bit ~17 GB, 8bit ~29 GB, none ~55 GB.
Newer Qwen models have a "thinking" mode; it is switched off, and any <think>...</think> is removed.

Hint (rows 3 and 4 of the ablation table: does knowing the expression help?):
--hint gold      add the GOLD expression to the prompt. Upper bound, DEV ONLY: it reads the gold span.
--hint pred      add a PREDICTED expression, read from <hint-dir>/<LANG>/expressions.json
                 ([{source_sent_id, expression}], the format check_expressions.py reads; a v3 run
                 writes it, so a v3 run can already serve as a prompted finder).
With a hint, --retry also checks that the hinted expression was changed.
"""
import argparse
import difflib
import json
import os
import random
import re
import sys

import regex  # \p{...} classes, as in evaluate.py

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
    "v2": "",  # loaded from configs/prompts/v2_en.json after cfg is read
    "v3": ("The following {lang} sentence contains exactly one multiword expression: a fixed combination "
           "of words that works as a unit. It can be verbal (like \"take place\" or \"make a decision\"), "
           "nominal (like \"red tape\", \"high school\" or \"stepfather\") or adjectival (like "
           "\"full-time\"). It often looks literal.\n"
           "Step 1: find the expression and copy its words exactly as they appear in the sentence.\n"
           "Step 2: rewrite the sentence in {lang} so that the expression no longer occurs: replace or "
           "remove at least its main word with a paraphrase that keeps the meaning. Change nothing else: "
           "keep names, titles, numbers, dates and all other words exactly as they are.\n"
           "Answer in exactly two lines:\nEXPRESSION: <the expression>\nSENTENCE: <the rewritten sentence>"
           "\n\nSentence: {text}"),
    # The organizers' baseline prompt (racai-ai/mwe_baseline, templates/template_paraphrasing_user.txt),
    # copied word for word; only LANG is filled in, as their README asks. Sent with SYSTEM["org"] below.
    "org": ("Rephrase the following sentence in the {lang} language to remove multiword expressions. "
            "Keep the same meaning without multiword expressions. Preserve as many words as possible. "
            "Do not provide explanations. Respond only with the rephrased sentence. SENTENCE\n```{text}```"),
}
# System messages (only the organizers' prompt has one: templates/template_paraphrasing_system.txt).
SYSTEM = {
    "org": ("You are a linguist specialized in identifying and working with multiword expressions. "
            "Multiword expressions are idiosyncratic interpretations that cross word boundaries. "
            "Named entities are not multiword expressions."),
}
RETRY_COPY = ("Your sentence is identical to the original, so the multiword expression is still there. "
              "Find the expression and rewrite the sentence again, replacing at least its main word with "
              "other {lang} words that keep the meaning. Keep everything else unchanged.")
RETRY_KEPT = ("Your sentence still contains every word of \"{expr}\", so the expression is still there. "
              "Rewrite the sentence again so that at least the main word of \"{expr}\" is replaced by "
              "other {lang} words that keep the meaning. Keep everything else unchanged.")
FORMAT = " Answer in the same two-line format."
# v1/v2 keep the exact retry text of the runs already logged (2_zs_prompt_v2, 3_zs_v2_retry).
RETRY_V2 = ("Your sentence is identical to the original, so the multiword expression is still there. "
            "Find the expression and rewrite the sentence again, replacing the words of the expression "
            "with other {lang} words that keep the meaning. Output only the rewritten sentence.")

ap = argparse.ArgumentParser()
ap.add_argument("--variant", default="1_zero_shot")
ap.add_argument("--prompt", choices=sorted(PROMPTS), default="v1")
ap.add_argument("--retry", action="store_true")
ap.add_argument("--shots", type=int, default=0)
ap.add_argument("--langs", nargs="*")
ap.add_argument("--limit", type=int)
ap.add_argument("--batch", type=int, default=8)
ap.add_argument("--dry", action="store_true")
ap.add_argument("--show-prompt", action="store_true", help="print the first conversation of each language")
ap.add_argument("--model", help="Hugging Face model id (default: model_name in configs/config.yaml)")
ap.add_argument("--quant", choices=["4bit", "8bit", "none"], default="4bit")
ap.add_argument("--hint", choices=["none", "gold", "pred"], default="none")
ap.add_argument("--hint-dir", help="with --hint pred: folder holding <LANG>/expressions.json")
ap.add_argument("--instr", choices=["en", "target"], default="en",
                help="language of the instruction; target reads configs/prompts/v2_target.json")
ap.add_argument("--shot-seed", type=int, help="seed that picks the few-shot examples (default: split_seed)")
a = ap.parse_args()
if a.hint == "pred" and not a.hint_dir:
    ap.error("--hint pred needs --hint-dir")
if a.instr == "target" and (a.prompt != "v2" or a.retry):
    ap.error("--instr target is written for prompt v2 without --retry")

cfg = load_cfg()
with open("configs/prompts/v2_en.json", encoding="utf-8") as f:
    v2_cfg = json.load(f)
PROMPTS["v2"] = v2_cfg["instruction"]
seeds = load_seeds()
set_seed(seeds["seeds"][0])
langs = a.langs or cfg["languages"]
model_name = a.model or cfg["model_name"]
# pinned revision for the config model (the one behind every logged result); other models: latest
model_revision = cfg.get("model_revision") if model_name == cfg["model_name"] else None
HINT_LINE = v2_cfg["hint"]


def load_model(name, quant, revision=None):
    """Tokenizer + model. Works for plain causal LMs (Qwen, Llama, Mistral) and for Gemma 3, whose
    27B checkpoint is an image-text model in transformers (we only ever give it text)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    # bf16 only where the GPU supports it natively (A100/H100/RTX 30xx+); T4 and P100 use fp16.
    dtype = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.get_device_capability()[0] >= 8 else torch.float16
    kw = dict(device_map="auto", torch_dtype=dtype)
    rev = dict(revision=revision) if revision else {}
    kw.update(rev)
    if quant == "4bit":
        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=dtype,
                                                       bnb_4bit_quant_type="nf4")
    elif quant == "8bit":
        kw["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
    t = AutoTokenizer.from_pretrained(name, padding_side="left", **rev)
    if t.pad_token is None:
        t.pad_token = t.eos_token
    try:
        m = AutoModelForCausalLM.from_pretrained(name, **kw)
    except ValueError:                       # e.g. Gemma 3 27B: registered as image-text-to-text
        from transformers import AutoModelForImageTextToText
        m = AutoModelForImageTextToText.from_pretrained(name, **kw)
    print(f"loaded {name}{'@' + revision[:7] if revision else ''} ({quant}, compute {str(dtype).replace('torch.', '')}) as {type(m).__name__}")
    if dtype == torch.float16 and "gemma" in name.lower():
        print("WARNING: Gemma in fp16 can overflow on old GPUs (T4/P100). If outputs come back empty or "
              "garbled, use a GPU with bf16 support or another model.")
    return t, m.eval()


if not a.dry:
    import torch
    tok, model = load_model(model_name, a.quant, model_revision)


def clean(s):
    """Keep the first non-empty line, drop an answer prefix and surrounding quotes."""
    lines = [ln.strip() for ln in s.strip().split("\n") if ln.strip()]
    s = lines[0] if lines else ""
    s = re.sub(r"^(rewritten sentence|sentence|output|answer)\s*:\s*", "", s, flags=re.I)
    return s.strip('"“”«»„').strip()


def parse(raw):
    """Model answer -> (expression or None, sentence)."""
    raw = re.sub(r"(?s)<think>.*?(</think>|$)", "", raw)      # thinking models, in case it is still on
    if a.prompt == "org":                    # the prompt wraps the sentence in ```...```; the answer may too
        raw = re.sub(r"```[a-zA-Z]*", "\n", raw)
    if a.prompt != "v3":
        return None, clean(raw)
    e = re.search(r"EXPRESSION\s*:\s*(.+)", raw, flags=re.I)
    s = re.search(r"SENTENCE\s*:\s*(.+)", raw, flags=re.I)
    expr = unwrap(e.group(1)) if e else None
    sent = unwrap(s.group(1)) if s else clean(re.sub(r"(?im)^EXPRESSION\s*:.*$", "", raw))
    return expr or None, sent


def unwrap(s):
    """Remove quotes or <...> only when they wrap the whole string (a sentence may start with a quote)."""
    s = s.strip()
    while len(s) >= 2 and s[0] in '"“”«„<' and s[-1] in '"“”»>':
        s = s[1:-1].strip()
    return s


def same(x, y):
    return " ".join(x.split()) == " ".join(y.split())


PUNCT = r"[^\p{L}\p{N}\p{M}\p{Join_Control}'’`\-‐-‒–—―־]+"   # same cleanup as evaluate.py


def kept(expr, text, out, lang):
    """True if the answer would certainly fail the official gate, judged with the expression the
    MODEL named (no gold). Copies has_mwe_been_deleted() from evaluate.py: split on spaces, diff input
    and output, and pass only if a deleted/replaced input token, punctuation stripped, EQUALS an
    expression token. So in "l'Académie militaire", changing "l'Académie" does not count (the token is
    "l'Académie", not "Académie"); only changing "militaire" does.
    Returns False when the named expression is not in the input (nothing reliable to check)."""
    if not expr:
        return False
    if lang == "JA":                                   # official gate uses spaCy here; approximate
        return expr in text and expr in out
    etoks = [t for t in (regex.sub(PUNCT, "", w) for w in expr.split()) if t and t != "..."]
    in_toks = [regex.sub(PUNCT, "", t) for t in text.split()]
    if not etoks or not any(t in in_toks for t in etoks):
        return False
    src, hyp = text.split(), out.split()
    removed = [regex.sub(PUNCT, "", t) for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, src, hyp).get_opcodes()
               if tag in ("delete", "replace") for t in src[i1:i2]]
    return not any(t in etoks for t in removed)


def example_expr(r):
    """Gold expression of a TRAIN example, with the tokenizer's spaces removed ("d' origine" -> "d'origine")."""
    return re.sub(r"\s+(?=-)|(?<=['’])\s+", "", " ... ".join(r["idiom_spans"]) or r["idiom"] or "")


def pick_shots(lang):
    if a.shots <= 0:
        return []
    with open(f"data/splits/{lang}.train.json", encoding="utf-8") as f:
        pool = [r for r in json.load(f) if r["text"] and r["minimal"] and (r["idiom_spans"] or r["idiom"])]
    random.Random(seeds["split_seed"] if a.shot_seed is None else a.shot_seed).shuffle(pool)
    by_type = {}
    for r in pool:
        by_type.setdefault(r["mwe_type"], []).append(r)
    order = sorted(by_type, key=lambda t: -len(by_type[t]))   # most frequent type first
    out = []
    while len(out) < min(a.shots, len(pool)):
        for t in order:
            if by_type[t] and len(out) < a.shots:
                out.append(by_type[t].pop(0))
    return out


def chat(text, lang, shots, previous=None, expr=None, hint=None):
    """The conversation for one sentence: few-shot turns, the question, and optionally the retry turn.
    With a hint, every question (examples included) ends with the expression to replace."""
    L = NAMES[lang]
    msgs = [{"role": "system", "content": SYSTEM[a.prompt]}] if a.prompt in SYSTEM else []
    tgt = None
    if a.instr == "target":
        with open("configs/prompts/v2_target.json", encoding="utf-8") as f:
            tgt = json.load(f)[lang]

    def ask(t, h):
        label = tgt["sentence"] if tgt else "Sentence"
        first = not any(m["role"] == "user" for m in msgs)   # a system message does not count
        if not first:
            q = f"{label}: {t}"
        elif tgt:
            q = f"{tgt['instruction']}\n\n{label}: {t}"
        else:
            q = PROMPTS[a.prompt].format(lang=L, text=t)
        line = f"\n{tgt['hint']} \"{h}\"" if tgt else HINT_LINE.format(hint=h)
        return q + (line if a.hint != "none" and h else "")
    # The full instruction goes in the first user turn only; later turns are just "Sentence: ...".
    # With no shots and no hint this is exactly the zero-shot conversation.
    for r in shots:
        ans = f"EXPRESSION: {example_expr(r)}\nSENTENCE: {r['minimal']}" if a.prompt == "v3" else r["minimal"]
        msgs += [{"role": "user", "content": ask(r["text"], example_expr(r))}, {"role": "assistant", "content": ans}]
    msgs.append({"role": "user", "content": ask(text, hint)})
    if previous is not None:
        if a.prompt != "v3" and expr:          # v1/v2 with a hint: the hinted expression survived
            why = RETRY_KEPT.format(expr=expr, lang=L) + " Output only the rewritten sentence."
        elif a.prompt != "v3":
            why = RETRY_V2.format(lang=L)
        else:
            why = (RETRY_KEPT.format(expr=expr, lang=L) if expr else RETRY_COPY.format(lang=L)) + FORMAT
        msgs += [{"role": "assistant", "content": previous}, {"role": "user", "content": why}]
    return msgs


def generate(convs, dry_out):
    if a.dry:
        return dry_out
    # enable_thinking=False switches off the thinking mode of newer Qwen models; other chat templates
    # ignore the extra variable.
    prompts = [tok.apply_chat_template(c, tokenize=False, add_generation_prompt=True, enable_thinking=False)
               for c in convs]
    # add_special_tokens=False: the chat template already starts with <bos> where the model needs one.
    enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=cfg["max_new_tokens"], do_sample=False)
    return [tok.decode(o[enc["input_ids"].shape[1]:], skip_special_tokens=True) for o in out]


def dry_answer(text, drop_first=False):
    s = " ".join(text.split()[1:]) if drop_first else text
    return f"EXPRESSION: {' '.join(text.split()[:2])}\nSENTENCE: {s}" if a.prompt == "v3" else s


os.makedirs(f"results/preds/{a.variant}", exist_ok=True)
with open(f"results/preds/{a.variant}/run_config.json", "w", encoding="utf-8") as f:
    json.dump(dict(vars(a), model=None if a.dry else model_name, model_revision=model_revision,
                   max_new_tokens=cfg["max_new_tokens"],
                   decoding="greedy", quantization=a.quant), f, indent=1)


def load_hints(lang, dev):
    """One hint per dev sentence (None = no hint for that sentence)."""
    if a.hint == "gold":                   # UPPER BOUND, dev only: reads the gold span
        # Leak guard (plan risk "gold hint leaks into the real system"): the gold hint exists only for
        # labelled dev sentences. Refuse to run if any sentence has no gold span (e.g. blind test data).
        if any(not (r.get("idiom_spans") or r.get("idiom")) for r in dev):
            sys.exit(f"--hint gold needs gold spans for every sentence ({lang}): it is a dev-only upper "
                     "bound and must never be used on test or blind data; use --hint pred for a real system")
        return [example_expr(r) or None for r in dev]
    if a.hint == "pred":
        p = os.path.join(a.hint_dir, lang, "expressions.json")
        if not os.path.exists(p):
            print(f"{lang} WARNING: no {p}, running without hints")
            return [None] * len(dev)
        found = {str(x["source_sent_id"]): x["expression"] for x in json.load(open(p, encoding="utf-8"))}
        return [found.get(str(r["raw"]["source_sent_id"])) for r in dev]
    return [None] * len(dev)

for lang in langs:
    p = f"data/splits/{lang}.dev.json"
    if not os.path.exists(p):
        print(lang, "no dev split, skipped")
        continue
    with open(p, encoding="utf-8") as f:
        dev = json.load(f)[: a.limit]
    shots = pick_shots(lang)
    dev_ids = {r["id"] for r in dev}
    assert not any(r["id"] in dev_ids for r in shots), "few-shot example taken from dev"
    texts = [r["text"] for r in dev]
    hints = load_hints(lang, dev)
    if a.show_prompt and texts:
        for m in chat(texts[0], lang, shots, hint=hints[0]):
            print(f"[{m['role']}]\n{m['content']}\n")

    raws = []
    for i in range(0, len(texts), a.batch):
        idx = range(i, min(i + a.batch, len(texts)))
        raws += generate([chat(texts[k], lang, shots, hint=hints[k]) for k in idx],
                         dry_out=[dry_answer(texts[k]) for k in idx])
    exprs, outs = map(list, zip(*[parse(r) for r in raws])) if raws else ([], [])
    if a.instr == "target":                                 # drop a translated "Sentence:" prefix
        with open("configs/prompts/v2_target.json", encoding="utf-8") as f:
            label = json.load(f)[lang]["sentence"]
        outs = [re.sub(rf"^{re.escape(label)}\s*[:：]\s*", "", y or "") for y in outs]
    outs = [y or t for y, t in zip(outs, texts)]          # empty output -> copy (scores 0)
    if a.prompt != "v3":                                    # v1/v2 name nothing: check the hint, if any
        exprs = list(hints)

    bad = [k for k in range(len(texts)) if same(outs[k], texts[k]) or kept(exprs[k], texts[k], outs[k], lang)]
    n_bad, n_fixed = len(bad), 0
    if a.retry and bad:
        for i in range(0, len(bad), a.batch):
            ks = bad[i:i + a.batch]
            new = generate([chat(texts[k], lang, shots, previous=raws[k], hint=hints[k],
                                 expr=exprs[k] if kept(exprs[k], texts[k], outs[k], lang) else None) for k in ks],
                           dry_out=[dry_answer(texts[k], drop_first=True) for k in ks])
            for k, r in zip(ks, new):
                e, y = parse(r)
                if y and not same(y, texts[k]) and not kept(e or exprs[k], texts[k], y, lang):
                    outs[k], exprs[k], n_fixed = y, e or exprs[k], n_fixed + 1

    d = f"results/preds/{a.variant}/{lang}"
    os.makedirs(d, exist_ok=True)
    with open(f"{d}/test.system.json", "w", encoding="utf-8") as f:
        json.dump([{"source_sent_id": r["raw"]["source_sent_id"], "prediction": y} for r, y in zip(dev, outs)],
                  f, ensure_ascii=False, indent=1)
    if a.prompt == "v3":
        with open(f"{d}/expressions.json", "w", encoding="utf-8") as f:
            json.dump([{"source_sent_id": r["raw"]["source_sent_id"], "expression": e} for r, e in zip(dev, exprs)],
                      f, ensure_ascii=False, indent=1)
    print(f"{lang} {len(outs)} predictions -> {d}/test.system.json  (prompt {a.prompt}, shots {len(shots)}; "
          f"sure zeros: {n_bad}" + (f", fixed by retry: {n_fixed}, left: {n_bad - n_fixed})" if a.retry else ")"))
    for t, e, y in list(zip(texts, exprs, outs))[:3]:      # eyeball check: does the idiom disappear?
        print("   IN :", t)
        if e:
            print("   MWE:", e)
        print("   OUT:", y)
