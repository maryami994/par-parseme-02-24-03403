"""Quick local checks for debugging. These are NOT the official score.
The official score comes from the organizers' evaluator (see scripts/eval_official.sh)."""
import re


def tokens(s):
    return re.findall(r"\w+", (s or "").lower())


def char_ngrams(s, n=3):
    s = re.sub(r"\s+", "", (s or "").lower())
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def idiom_survives(output, idiom, min_overlap=0.6, n=3):
    """True if most character 3-grams of the idiom still appear in the output.
    Works for languages without spaces (Japanese) and survives inflection. Tune on dev."""
    g = char_ngrams(idiom, n)
    if not g:
        return False
    return len(g & char_ngrams(output, n)) / len(g) >= min_overlap


def elimination_rate(outputs, idioms):
    ok = [not idiom_survives(o, i) for o, i in zip(outputs, idioms)]
    return sum(ok) / max(1, len(ok))


def bleu(outputs, refs, tokenize="13a"):   # use tokenize="char" for Japanese
    import sacrebleu
    return sacrebleu.corpus_bleu(outputs, [refs], tokenize=tokenize).score
