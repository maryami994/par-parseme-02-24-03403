"""M1 row (c): lexicon baseline, no neural model and no GPU.

Question: how far does memorising the training idioms get us? On dev only 43/315 expressions (14%)
occur verbatim in the training split of the same language; the test set has at most 50% seen idioms.

1. Lexicon (per language, from the TRAIN split only): each training expression as the words that
   carry its gold [[...]] characters, plus the edit its minimal paraphrase made ("familles nobles"
   -> "familles appartenant à la noblesse").
2. Finder: an entry matches a dev sentence when all its words occur in order, at most 3 words apart.
   A word matches exactly, after an elided article ("l'Académie" matches "Académie"), or, for words of
   5+ letters, by a shared stem (all but the last 2 letters) so inflected forms match. Japanese:
   substring match. Most words wins, then most frequent in training.
   Output: results/spans/lexicon/<LANG>/expressions.json (also usable as --hint pred) and span
   scores logged as variant finder_lexicon (span_f1, span_exact, coverage).
3. Paraphraser (row c): if the matched words are contiguous and the entry has a learned edit, the
   words are replaced by it; otherwise the last matched word is deleted (enough to pass the gate,
   bad for meaning). No match: the sentence is copied (scores 0).
   Output: results/preds/c_lexicon/<LANG>/test.system.json -> score with score_dev.py.

Usage: python scripts/lexicon_baseline.py [--langs FR PT] [--no-log]
       python scripts/score_dev.py --variant c_lexicon      (needs the scorer's dependencies)
"""
import argparse
import collections
import difflib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from src.common import load_cfg, log_result  # noqa: E402
from find_spans import expression_from_mask, gold_char_mask, load_split, span_scores, units  # noqa: E402

PUNCT = re.compile(r"^[^\w]+|[^\w]+$", re.U)
GAP = 3                                            # max unmatched words between two entry words


def norm(w):
    return PUNCT.sub("", w).lower()


def forms(w):
    """A sentence word and its form after an elided article/preposition: l'académie -> académie."""
    w = norm(w)
    out = {w}
    m = re.match(r"^\w{1,3}['’](\w.*)$", w)
    if m:
        out.add(m.group(1))
    return out


def word_match(entry_w, sent_w):
    for f in forms(sent_w):
        if f == entry_w:
            return True
        if len(entry_w) >= 5 and len(f) >= 5 and f[:len(entry_w) - 2] == entry_w[:-2]:
            return True
    return False


def marked_words(raw, mask):
    """Entry words: the marked part of each marked word, normalised."""
    return [norm("".join(c for c, m in zip(raw[s:e], mask[s:e]) if m)) for s, e in units(raw, "XX")
            if any(mask[s:e])]


def learn_edit(raw, mask, minimal):
    """Replacement the minimal paraphrase used for the contiguous expression words, or None."""
    if not minimal:
        return None
    words = list(re.finditer(r"\S+", raw))
    idx = [k for k, w in enumerate(words) if any(mask[w.start():w.end()])]
    if not idx or idx != list(range(idx[0], idx[-1] + 1)):
        return None                                # discontinuous expression: no clean edit
    src, hyp = [w.group() for w in words], minimal.split()
    lo, hi = idx[0], idx[-1] + 1
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, src, hyp).get_opcodes():
        if tag != "equal" and i1 <= lo and i2 >= hi:
            # widen to what the paraphrase replaced around the expression; drop punctuation the
            # training sentence had at the edges ("ecossistema"." -> "ecossistema")
            repl = PUNCT.sub("", " ".join(hyp[j1:j2]))
            if norm(repl) == norm(" ".join(src[lo:hi])):
                return None                        # the paraphrase changed a neighbour, not the expression
            return dict(left=i1 - lo, right=i2 - hi, repl=repl)
    return None


def build_lexicon(lang):
    train = load_split(lang, "train")
    minimal = {}
    p = os.path.join(ROOT, f"data/splits/{lang}.train.json")
    for r in json.load(open(p, encoding="utf-8")):
        minimal[str(r["raw"]["source_sent_id"])] = r.get("minimal")
    lex = collections.defaultdict(lambda: dict(count=0, edits=collections.Counter()))
    for r in train:
        m = gold_char_mask(r["tagged"], r["raw"])
        if lang == "JA":
            key = tuple([expression_from_mask(r["raw"], m).replace(" ... ", "")])
        else:
            key = tuple(w for w in marked_words(r["raw"], m) if w)
        if not key:
            continue
        lex[key]["count"] += 1
        e = learn_edit(r["raw"], m, minimal.get(r["id"])) if lang != "JA" else None
        if e and e["left"] == 0 and e["right"] == 0:
            lex[key]["edits"][e["repl"]] += 1
    return lex


def find(raw, lang, lex):
    """Best lexicon match -> (char mask, matched word indices, entry key) or None."""
    if lang == "JA":
        best = max(((len(k[0]), v["count"], k) for k, v in lex.items() if k[0] and k[0] in raw), default=None)
        if not best:
            return None
        s = raw.index(best[2][0])
        return [s <= i < s + len(best[2][0]) for i in range(len(raw))], None, best[2]
    words = list(re.finditer(r"\S+", raw))
    best = None
    for key, v in lex.items():
        pos, k = [], 0
        for i, w in enumerate(words):
            if k < len(key) and word_match(key[k], w.group()) and (not pos or i - pos[-1] <= GAP + 1):
                pos.append(i); k += 1
        content = any(len(t) >= 4 for t in key)
        if k == len(key) and content:
            cand = (len(key), v["count"], key, pos)
            if best is None or cand[:2] > best[:2]:
                best = cand
    if not best:
        return None
    mask = [False] * len(raw)
    for i in best[3]:
        s, e = words[i].start(), words[i].end()
        part = re.sub(r"^\w{1,3}['’]", "", words[i].group()) if norm(words[i].group()) not in best[2] else words[i].group()
        off = words[i].group().find(part)
        for c in range(s + off, s + off + len(part)):
            mask[c] = raw[c].isalnum() or raw[c] in "-'’"
    return mask, best[3], best[2]


def paraphrase(raw, lang, hit, lex):
    if hit is None:
        return raw, "copy"
    mask, pos, key = hit
    if lang == "JA":                                # no learned edits for Japanese: drop the expression's last char run
        s = max(i for i, m in enumerate(mask) if m)
        return raw[:s] + raw[s + 1:], "delete"
    words = raw.split()
    edits = lex[key]["edits"]
    if edits and pos == list(range(pos[0], pos[-1] + 1)):
        repl = edits.most_common(1)[0][0]
        trail = re.search(r"[^\w]*$", words[pos[-1]]).group()   # keep punctuation glued to the last word
        out = " ".join(words[:pos[0]] + ([repl + trail] if repl else ([trail] if trail else [])) + words[pos[-1] + 1:])
        if norm(out) != norm(raw):
            return out, "edit"
    del words[pos[-1]]
    return " ".join(words), "delete"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", nargs="*")
    ap.add_argument("--member", default="M1")
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    cfg = load_cfg()
    macro = []
    for lang in a.langs or cfg["languages"]:
        lex = build_lexicon(lang)
        dev = load_split(lang, "dev")
        if not dev:
            continue
        tp = fp = fn = exact = covered = 0
        spans, preds, how = [], [], collections.Counter()
        for r in dev:
            hit = find(r["raw"], lang, lex)
            gold = gold_char_mask(r["tagged"], r["raw"])
            pred = hit[0] if hit else [False] * len(r["raw"])
            a_, b_, c_, d_ = span_scores(r["raw"], gold, pred, lang)
            tp, fp, fn, exact, covered = tp + a_, fp + b_, fn + c_, exact + (d_ and hit is not None), covered + (hit is not None)
            spans.append({"source_sent_id": r["id"], "expression": expression_from_mask(r["raw"], pred) if hit else None})
            out, kind = paraphrase(r["raw"], lang, hit, lex)
            how[kind] += 1
            preds.append({"source_sent_id": r["id"], "prediction": out})
        for path, obj in ((f"results/spans/lexicon/{lang}/expressions.json", spans),
                          (f"results/preds/c_lexicon/{lang}/test.system.json", preds)):
            os.makedirs(os.path.join(ROOT, os.path.dirname(path)), exist_ok=True)
            json.dump(obj, open(os.path.join(ROOT, path), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        f1, ex, cov = 2 * tp / max(2 * tp + fp + fn, 1), exact / len(dev), covered / len(dev)
        macro.append((f1, ex, cov))
        if not a.no_log:
            for metric, val in (("span_f1", f1), ("span_exact", ex), ("coverage", cov)):
                log_result(a.member, "finder_lexicon", lang, 0, "dev", metric, round(100 * val, 2))
        print(f"{lang}: lexicon {len(lex):3d} entries | match {covered}/{len(dev)} | span_f1={100 * f1:5.1f} "
              f"exact={100 * ex:5.1f} | paraphrase: {dict(how)}")
    n = len(macro)
    print(f"macro over {n} languages: span_f1={100 * sum(m[0] for m in macro) / n:.1f} "
          f"exact={100 * sum(m[1] for m in macro) / n:.1f} coverage={100 * sum(m[2] for m in macro) / n:.1f}")
    print("paraphrases -> results/preds/c_lexicon/<LANG>/test.system.json  (score: python scripts/score_dev.py --variant c_lexicon)")


if __name__ == "__main__":
    main()
