"""Tolerant loader for the Par-PARSEME files.

Facts from the task page: each record has `text` (idiom TAGGED) and `raw_text` (plain),
plus a minimal and a creative paraphrase. The blind test file has only `raw_text` and `sent_id`.
RULE: a system may only read the plain sentence, stored here as record["text"].

If scripts/check_data.py shows wrong or empty fields, fix ONLY the FIELDS lists and
TAG_PATTERNS below. Nothing else in the repo needs to change.
"""
import glob
import json
import os
import re

from src.common import load_cfg

# Possible real key names for each field (lowercase). Add the real names here.
FIELDS = {
    "id": ["sent_id", "id", "sentence_id", "idx"],
    "raw": ["raw_text", "rawtext", "raw", "sentence", "input", "source"],
    "tagged": ["text", "tagged_text"],
    "idiom": ["idiom", "mwe", "expression", "mwe_text", "span"],
    "minimal": ["minimal", "minimal_paraphrase", "paraphrase_minimal", "min_paraphrase"],
    "creative": ["creative", "creative_paraphrase", "paraphrase_creative"],
    "generic": ["paraphrase", "paraphrases", "output", "target", "reference", "gold"],
}

# Ways the idiom might be marked inside the tagged `text`. The first pattern that matches wins.
TAG_PATTERNS = [
    r"<mwe[^>]*>(.+?)</mwe>",
    r"\[\[(.+?)\]\]",
    r"\*\*(.+?)\*\*",
    r"\{(.+?)\}",
    r"\[(.+?)\]",
    r"<(.+?)>",
]


def load_file(path):
    """Read .json (list or dict) or .jsonl and return a list of record dicts."""
    txt = open(path, encoding="utf-8").read().strip()
    try:
        obj = json.loads(txt)
    except json.JSONDecodeError:
        obj = [json.loads(line) for line in txt.splitlines() if line.strip()]
    if isinstance(obj, dict):
        for k in ("data", "sentences", "examples", "instances"):
            if isinstance(obj.get(k), list):
                return obj[k]
        return [dict(v, sent_id=k) if isinstance(v, dict) else {"sent_id": k, "raw_text": v}
                for k, v in obj.items()]
    return obj


def _get(row, names):
    low = {str(k).lower(): v for k, v in row.items()}
    for n in names:
        if low.get(n) not in (None, "", []):
            return low[n]
    return None


def _as_str(v):
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, dict):
        v = next(iter(v.values()), None)
    return None if v is None else str(v)


def extract_tagged_idiom(tagged):
    """Return the idiom span marked inside a tagged sentence, or None."""
    if not tagged:
        return None
    for pat in TAG_PATTERNS:
        m = re.search(pat, tagged)
        if m:
            return m.group(1).strip()
    return None


def strip_tags(tagged):
    out = tagged or ""
    for pat in TAG_PATTERNS:
        out = re.sub(pat, r"\1", out)
    return out


def normalize(row, lang, i):
    raw = _as_str(_get(row, FIELDS["raw"]))
    tagged = _as_str(_get(row, FIELDS["tagged"]))
    if raw is None and tagged is not None:   # fall back, but check_data.py will warn about it
        raw = strip_tags(tagged)
    minimal = _as_str(_get(row, FIELDS["minimal"]))
    creative = _as_str(_get(row, FIELDS["creative"]))
    generic = _as_str(_get(row, FIELDS["generic"]))
    idiom = _as_str(_get(row, FIELDS["idiom"])) or extract_tagged_idiom(tagged)
    return {
        "id": _as_str(_get(row, FIELDS["id"])) or f"{lang}-{i}",
        "lang": lang,
        "text": raw,                      # plain sentence: the ONLY input a system may use
        "tagged": tagged,                 # tagged sentence: training and scoring only
        "idiom": idiom,                   # gold idiom span: training and scoring only
        "minimal": minimal,
        "creative": creative,
        "paraphrase": minimal or creative or generic,
        "raw": row,
    }


def find_files(lang, split, data_dir):
    """Find the files of one language and split, e.g. FR + train or FR + test."""
    out = []
    for p in glob.glob(os.path.join(data_dir, "**", "*.json*"), recursive=True):
        rel = os.path.relpath(p, data_dir).lower()
        if "baseline-results" in rel or rel.startswith("tools"):
            continue
        toks = set(re.split(r"[^a-z0-9]+", rel))
        if lang.lower() in toks and split in toks:
            out.append(p)
    return sorted(out)


def load_language(lang, split="train", cfg=None):
    cfg = cfg or load_cfg()
    rows = []
    for p in find_files(lang, split, cfg["data_dir"]):
        rows += load_file(p)
    return [normalize(r, lang, i) for i, r in enumerate(rows)]
