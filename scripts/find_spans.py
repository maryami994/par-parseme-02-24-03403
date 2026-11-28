"""M1 idiom finder: a token tagger that marks the multiword expression in a PLAIN sentence.

Why: with the gold expression in the prompt the generator scores 90.43 on FR dev, without it 53.39,
and a prompted 7B model finds the expression in only 2/19 sentences. This tagger learns the
annotation convention from the [[...]] spans of the training split.

How it works
  1. Gold labels on the raw sentence. The tagged text ("de les [[étudiants ...]]") is tokenised
     differently from raw_text ("des étudiants ..."), so marked characters are mapped onto raw_text
     with a character alignment (difflib). Works the same for Japanese (no spaces).
  2. XLM-RoBERTa token classification, one model for all 13 languages, label 1 = subword inside the
     expression. Trained on the 80% train split only.
  3. Decoding: subwords with p >= --threshold; a partly marked word is widened to its letter run
     ("Acad" -> "Académie", but "l'Académie" stays "Académie", as in the gold). Every sentence has
     exactly one expression, so if nothing passes the threshold the most likely word is taken.
  4. Output per language: results/spans/<name>/<LANG>/expressions.json
     [{source_sent_id, expression}], the format run_zero_shot.py --hint pred and
     check_expressions.py read. Discontinuous parts are joined with " ... ".

Usage
  python scripts/find_spans.py --check-data                     # alignment check, no GPU, no torch
  python scripts/find_spans.py --name xlmr_base                 # train + predict dev + span scores
  python scripts/find_spans.py --name xlmr_large --model xlm-roberta-large --lr 1e-5
  python scripts/find_spans.py --name xlmr_base_s22 --seed 22                # another seed
Test set (January 2027, test.blind.json in each language folder):
  python scripts/find_spans.py --name xlmr_final --train-on all --save --predict-split test.blind
  python scripts/find_spans.py --name xlmr_final --load checkpoints/xlmr_final --predict-split test.blind
  -> results/spans/<name>/test.blind/<LANG>/expressions.json (same format as the dev predictions).
  --train-on all trains on train + dev, so no dev scores are computed. train.blind works today as a
  format check of the same path. xlm-roberta-base is loaded at finder_revision from the config.
Scores (logged to results/log.csv as variant finder_<name>, split dev):
  span_exact  share of sentences whose predicted expression words equal the gold words
  span_f1     word-level F1 (characters for Japanese) between predicted and gold expression
"""
import argparse
import difflib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.common import load_cfg, load_seeds, log_result, set_seed  # noqa: E402

WORDCH = re.compile(r"[\w\-‐'’]", re.U)       # characters a marked word may be widened over
LETTER = re.compile(r"[\w\-‐]", re.U)          # widening stops at apostrophes: l'|Académie


# ----------------------------------------------------------------------------- gold labels
def gold_char_mask(tagged, raw):
    """Boolean mask over raw: True for characters inside a [[...]] span of the tagged text."""
    plain, marked, inside, i = [], [], False, 0
    while i < len(tagged):
        if tagged.startswith("[[", i):
            inside, i = True, i + 2
        elif tagged.startswith("]]", i):
            inside, i = False, i + 2
        else:
            plain.append(tagged[i]); marked.append(inside); i += 1
    # align without spaces (the tagged text has extra spaces around tokens)
    p_idx = [k for k, c in enumerate(plain) if not c.isspace()]
    r_idx = [k for k, c in enumerate(raw) if not c.isspace()]
    p_str = "".join(plain[k] for k in p_idx)
    r_str = "".join(raw[k] for k in r_idx)
    mask = [False] * len(raw)
    for a, b, n in difflib.SequenceMatcher(None, p_str, r_str, autojunk=False).get_matching_blocks():
        for t in range(n):
            if marked[p_idx[a + t]]:
                mask[r_idx[b + t]] = True
    return mask


def runs(mask):
    out, start = [], None
    for k, m in enumerate(mask + [False]):
        if m and start is None:
            start = k
        elif not m and start is not None:
            out.append((start, k)); start = None
    return out


def expression_from_mask(raw, mask):
    """Marked characters -> expression string; parts separated by unmarked words get ' ... '."""
    parts = []
    for s, e in runs(mask):
        if parts and raw[parts[-1][1]:s].strip() == "":
            parts[-1] = (parts[-1][0], e)            # only whitespace between: same part
        else:
            parts.append((s, e))
    return " ... ".join(raw[s:e].strip() for s, e in parts)


def units(raw, lang):
    """Scoring units: whitespace words (characters for Japanese), as (start, end) offsets."""
    if lang == "JA":
        return [(k, k + 1) for k, c in enumerate(raw) if not c.isspace()]
    return [(m.start(), m.end()) for m in re.finditer(r"\S+", raw)]


def span_scores(raw, gold, pred, lang):
    """(tp, fp, fn, exact) over units that contain at least one marked character."""
    g = {u for u in units(raw, lang) if any(gold[u[0]:u[1]])}
    p = {u for u in units(raw, lang) if any(pred[u[0]:u[1]])}
    return len(g & p), len(p - g), len(g - p), g == p


def load_split(lang, part):
    path = os.path.join(ROOT, f"data/splits/{lang}.{part}.json")
    if not os.path.exists(path):
        return []
    rows = json.load(open(path, encoding="utf-8"))
    return [dict(id=str(r["raw"]["source_sent_id"]), raw=r["text"], tagged=r["tagged"], lang=lang) for r in rows]


# ----------------------------------------------------------------------------- tagger I/O
def encode(tok, raw, mask=None, max_len=192):
    enc = tok(raw, return_offsets_mapping=True, truncation=True, max_length=max_len)
    labels = None
    if mask is not None:
        labels = [-100 if s == e else int(any(mask[s:e]) and not raw[s:e].isspace()) for s, e in enc["offset_mapping"]]
    return enc, labels


def decode(raw, offsets, probs, lang, threshold=0.5):
    """Subword probabilities -> character mask over raw (see module docstring, step 3)."""
    mask = [False] * len(raw)
    cand = [(p, s, e) for p, (s, e) in zip(probs, offsets) if e > s]
    for p, s, e in cand:
        if p >= threshold:
            for k in range(s, e):
                mask[k] = not raw[k].isspace()
    if not any(mask) and cand:                        # exactly one expression per sentence
        _, s, e = max(cand)
        for k in range(s, e):
            mask[k] = not raw[k].isspace()
    if lang != "JA":                                  # widen partly marked words to their letter run
        for s, e in units(raw, lang):
            if any(mask[s:e]) and not all(mask[s:e]):
                for k in [k for k in range(s, e) if mask[k]]:
                    j = k
                    while j > s and LETTER.match(raw[j - 1]):
                        j -= 1; mask[j] = True
                    j = k
                    while j + 1 < e and LETTER.match(raw[j + 1]):
                        j += 1; mask[j] = True
    return mask


# ----------------------------------------------------------------------------- modes
def check_data(langs):
    """Alignment check: does the mapped gold reproduce the gold words? No model involved."""
    total = ok = empty = 0
    for lang in langs:
        rows = load_split(lang, "train") + load_split(lang, "dev")
        n_ok = n_empty = 0
        bad = []
        for r in rows:
            m = gold_char_mask(r["tagged"], r["raw"])
            got = expression_from_mask(r["raw"], m)
            gold = " ".join(re.findall(r"\[\[(.*?)\]\]", r["tagged"]))
            norm = lambda s: re.sub(r"[\s.]+", "", s).replace("'", "").replace("’", "").lower()
            if not any(m):
                n_empty += 1; bad.append((gold, got))
            elif norm(got) == norm(gold):
                n_ok += 1
            else:
                bad.append((gold, got))
        total, ok, empty = total + len(rows), ok + n_ok, empty + n_empty
        print(f"{lang}: {n_ok}/{len(rows)} spans reproduced exactly, {n_empty} empty")
        for gold, got in bad[:2]:
            print(f"     gold {gold!r:40} -> on raw {got!r}")
    print(f"ALL: {ok}/{total} exact ({ok / max(total, 1):.1%}), {empty} empty")


def load_blind(lang, split):
    """Plain sentences of a blind file (train.blind.json now, test.blind.json from January 2027)."""
    from src.data import load_language
    part = split.split(".")[0]                       # "test.blind" -> "test"
    return [dict(id=str(r["id"]), raw=r["text"]) for r in load_language(lang, part, blind=True) if r["text"]]


def train_and_predict(a, cfg, langs):
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer, get_linear_schedule_with_warmup
    seed = load_seeds()["seeds"][0] if a.seed is None else a.seed
    set_seed(seed)
    dev_gpu = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out_root = os.path.join(ROOT, f"results/spans/{a.name}")
    os.makedirs(out_root, exist_ok=True)

    if a.load:                                        # predict with an already trained finder
        tok = AutoTokenizer.from_pretrained(a.load)
        model = AutoModelForTokenClassification.from_pretrained(a.load).to(dev_gpu).eval()
        print(f"loaded finder from {a.load}")
        n_train = None
    else:
        tok, model, n_train = train(a, langs, seed, dev_gpu, torch, AutoTokenizer,
                                    AutoModelForTokenClassification, get_linear_schedule_with_warmup)
    json.dump(dict(vars(a), seed=seed, n_train=n_train), open(f"{out_root}/run_config.json", "w"), indent=1)

    def predict(raw, lang):
        enc, _ = encode(tok, raw)
        with torch.no_grad():
            logits = model(input_ids=torch.tensor([enc["input_ids"]], device=dev_gpu)).logits[0]
        probs = torch.softmax(logits.float(), -1)[:, 1].tolist()
        return decode(raw, enc["offset_mapping"], probs, lang, a.threshold)

    if a.train_on == "train":                         # dev is unseen only if we trained on train alone
        score_dev(a, langs, seed, out_root, predict)
    else:
        print("trained on train + dev: dev scores would be optimistic, so they are not computed")
    for split in a.predict_split or []:
        for lang in langs:
            rows = load_blind(lang, split)
            if not rows:
                print(f"{lang}: no {split}.json yet, skipped")
                continue
            preds = [{"source_sent_id": r["id"], "expression": expression_from_mask(r["raw"], predict(r["raw"], lang))}
                     for r in rows]
            d = f"{out_root}/{split}/{lang}"
            os.makedirs(d, exist_ok=True)
            json.dump(preds, open(f"{d}/expressions.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"{lang}: {len(preds)} {split} expressions -> {d}/expressions.json  e.g. {preds[0]['expression']!r}")
    if a.save and not a.load:
        model.save_pretrained(f"{ROOT}/checkpoints/{a.name}"); tok.save_pretrained(f"{ROOT}/checkpoints/{a.name}")
        print(f"finder saved -> checkpoints/{a.name} (reuse with --load checkpoints/{a.name})")


def train(a, langs, seed, dev_gpu, torch, AutoTokenizer, AutoModelForTokenClassification, get_linear_schedule_with_warmup):
    dev_ids = {r["id"] for lang in langs for r in load_split(lang, "dev")}
    train = [r for lang in langs for r in load_split(lang, "train")]
    assert not any(r["id"] in dev_ids for r in train), "dev sentence in training data"
    if a.train_on == "all":                           # final finder for the test set: use all training data
        train += [r for lang in langs for r in load_split(lang, "dev")]
    rev = dict(revision=a.revision) if a.revision else {}
    tok = AutoTokenizer.from_pretrained(a.model, **rev)
    model = AutoModelForTokenClassification.from_pretrained(a.model, num_labels=2, **rev)
    model.to(dev_gpu)

    feats = []
    for r in train:
        enc, labels = encode(tok, r["raw"], gold_char_mask(r["tagged"], r["raw"]))
        if any(l == 1 for l in labels):                 # skip the rare sentence whose alignment failed
            feats.append((enc["input_ids"], labels))
    print(f"training on {len(feats)} sentences from {len(langs)} languages, model {a.model}, seed {seed}")

    def batches(items, shuffle):
        order = torch.randperm(len(items)).tolist() if shuffle else range(len(items))
        order = list(order)
        for i in range(0, len(order), a.batch):
            chunk = [items[k] for k in order[i:i + a.batch]]
            L = max(len(x[0]) for x in chunk)
            ids = torch.tensor([x[0] + [tok.pad_token_id] * (L - len(x[0])) for x in chunk])
            lab = torch.tensor([x[1] + [-100] * (L - len(x[1])) for x in chunk])
            yield ids.to(dev_gpu), (ids != tok.pad_token_id).long().to(dev_gpu), lab.to(dev_gpu)

    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    steps = a.epochs * ((len(feats) + a.batch - 1) // a.batch)
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    use_amp = dev_gpu.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    # class weight: expression subwords are rare (~10%), so up-weight them
    loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor([1.0, a.pos_weight], device=dev_gpu), ignore_index=-100)
    model.train()
    for ep in range(a.epochs):
        tot = 0.0
        for ids, att, lab in batches(feats, True):
            with torch.autocast(device_type=dev_gpu.type, dtype=torch.float16, enabled=use_amp):
                logits = model(input_ids=ids, attention_mask=att).logits
                loss = loss_fn(logits.float().view(-1, 2), lab.view(-1))
            opt.zero_grad()
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update(); sched.step()
            tot += loss.item()
        print(f"epoch {ep + 1}/{a.epochs} loss {tot:.3f}")
    model.eval()
    return tok, model, len(feats)


def score_dev(a, langs, seed, out_root, predict):
    macro = []
    for lang in langs:
        rows = load_split(lang, "dev")
        if not rows:
            continue
        tp = fp = fn = exact = 0
        preds = []
        for r in rows:
            m = predict(r["raw"], lang)
            a_, b_, c_, d_ = span_scores(r["raw"], gold_char_mask(r["tagged"], r["raw"]), m, lang)
            tp, fp, fn, exact = tp + a_, fp + b_, fn + c_, exact + d_
            preds.append({"source_sent_id": r["id"], "expression": expression_from_mask(r["raw"], m)})
        os.makedirs(f"{out_root}/{lang}", exist_ok=True)
        json.dump(preds, open(f"{out_root}/{lang}/expressions.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        f1 = 2 * tp / max(2 * tp + fp + fn, 1)
        ex = exact / len(rows)
        macro.append((f1, ex))
        if not a.no_log:
            log_result(a.member, f"finder_{a.name}", lang, seed, "dev", "span_f1", round(100 * f1, 2))
            log_result(a.member, f"finder_{a.name}", lang, seed, "dev", "span_exact", round(100 * ex, 2))
        print(f"{lang}: span_f1={100 * f1:.1f} exact={100 * ex:.1f} n={len(rows)}  e.g. {preds[0]['expression']!r}")
    if macro:
        print(f"macro over {len(macro)} languages: span_f1={100 * sum(f for f, _ in macro) / len(macro):.1f} "
              f"exact={100 * sum(e for _, e in macro) / len(macro):.1f}")
    print(f"predicted expressions -> {out_root}/<LANG>/expressions.json  (use: --hint pred --hint-dir {out_root})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="xlmr_base")
    ap.add_argument("--model", default="xlm-roberta-base")
    ap.add_argument("--langs", nargs="*")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--pos-weight", type=float, default=3.0)
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--member", default="M1")
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--save", action="store_true", help="keep the model in checkpoints/<name> (not committed)")
    ap.add_argument("--load", help="predict with a saved finder (checkpoints/<name>) instead of training")
    ap.add_argument("--revision", help="Hugging Face revision of --model (default: finder_revision in the config)")
    ap.add_argument("--train-on", choices=["train", "all"], default="train",
                    help="all = train + dev, for the final test-set finder (no dev scores then)")
    ap.add_argument("--predict-split", nargs="*",
                    help="blind files to predict, e.g. test.blind (January 2027) or train.blind (format check); "
                         "written to results/spans/<name>/<split>/<LANG>/expressions.json")
    ap.add_argument("--check-data", action="store_true")
    a = ap.parse_args()
    cfg = load_cfg()
    if a.revision is None and a.model == "xlm-roberta-base":
        a.revision = cfg.get("finder_revision")
    langs = a.langs or cfg["languages"]
    if a.check_data:
        check_data(langs)
    else:
        train_and_predict(a, cfg, langs)
