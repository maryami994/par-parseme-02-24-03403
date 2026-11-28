"""Loader for the Par-PARSEME files (format checked against the real data, Nov 2026).

Real layout under data/sharedtask-data/par-parseme:
  <LANG>/train.json        gold: id, text (idiom tagged with [[...]]), source_sent_id, raw_text,
                           MWE_type, label (list of "Creative: ..." / "Minimal: ..." strings)
  <LANG>/train.blind.json  same sentences, only source_sent_id and raw_text (the shape of the test input)
  baseline-results/<LANG>/test.system.json   baseline predictions: source_sent_id, prediction
  trial/, tools/           examples and official scripts (never loaded as training data)

RULE: a system may only read the plain sentence, stored here as record["text"] (= raw_text).
The tagged text, the idiom span and the paraphrases are for training and scoring only.
Sentences are identified by source_sent_id, which is also the key the baseline and the blind files use.
"""
import glob
import json
import os
import re

from src.common import load_cfg

# Possible real key names for each field (lowercase).
FIELDS = {
    "id": ["source_sent_id", "sent_id", "id", "sentence_id", "idx"],
    "raw": ["raw_text", "rawtext", "raw", "sentence", "input", "source"],
    "tagged": ["text", "tagged_text"],
    "idiom": ["idiom", "mwe", "expression", "mwe_text", "span"],
    "minimal": ["minimal", "minimal_paraphrase", "paraphrase_minimal", "min_paraphrase"],
    "creative": ["creative", "creative_paraphrase", "paraphrase_creative"],
    "generic": ["paraphrase", "paraphrases", "output", "target", "reference", "gold"],
    "label": ["label", "labels"],
}

# How the idiom is marked inside the tagged `text`. An idiom can have several marked spans.
TAG_PATTERNS = [
    r"\[\[(.+?)\]\]",
    r"<mwe[^>]*>(.+?)</mwe>",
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
        return [dict(v, source_sent_id=k) if isinstance(v, dict) else {"source_sent_id": k, "raw_text": v}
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


def extract_spans(tagged):
    """Return the list of idiom spans marked inside a tagged sentence (empty if none)."""
    if not tagged:
        return []
    for pat in TAG_PATTERNS:
        found = re.findall(pat, tagged)
        if found:
            return [s.strip() for s in found]
    return []


def strip_tags(tagged):
    out = tagged or ""
    for pat in TAG_PATTERNS:
        out = re.sub(pat, r"\1", out)
    return out


def parse_labels(row):
    """Read the paraphrases from the `label` list: strings like 'Minimal: ...' and 'Creative: ...'."""
    out = {"minimal": None, "creative": None}
    labels = _get(row, FIELDS["label"]) or []
    if isinstance(labels, str):
        labels = [labels]
    for s in labels:
        if not isinstance(s, str):
            continue
        m = re.match(r"\s*(minimal|creative)\s*:\s*(.*)", s, flags=re.I | re.S)
        if m:
            out[m.group(1).lower()] = m.group(2).strip()
    return out


def normalize(row, lang, i):
    raw = _as_str(_get(row, FIELDS["raw"]))
    tagged = _as_str(_get(row, FIELDS["tagged"]))
    if raw is None and tagged is not None:   # fall back, check_data.py would show it
        raw = strip_tags(tagged)
    lab = parse_labels(row)
    minimal = lab["minimal"] or _as_str(_get(row, FIELDS["minimal"]))
    creative = lab["creative"] or _as_str(_get(row, FIELDS["creative"]))
    generic = _as_str(_get(row, FIELDS["generic"]))
    spans = extract_spans(tagged)
    idiom = _as_str(_get(row, FIELDS["idiom"])) or (" ".join(spans) if spans else None)
    return {
        "id": _as_str(_get(row, FIELDS["id"])) or f"{lang}-{i}",
        "lang": lang,
        "text": raw,                      # plain sentence: the ONLY input a system may use
        "tagged": tagged,                 # tagged sentence: training and scoring only
        "idiom": idiom,                   # gold idiom words, spans joined by a space
        "idiom_spans": spans,             # gold idiom spans as a list (can be more than one)
        "mwe_type": _as_str(row.get("MWE_type")),   # VID, NID or AdjID, useful for error analysis
        "minimal": minimal,
        "creative": creative,
        "paraphrase": minimal or creative or generic,
        "raw": row,
    }


def find_files(lang, split, data_dir, blind=False):
    """Find the files of one language and split. blind=True returns the *.blind.json files."""
    out = []
    for p in glob.glob(os.path.join(data_dir, "**", "*.json*"), recursive=True):
        rel = os.path.relpath(p, data_dir).lower().replace("\\", "/")
        if rel.split("/")[0] in ("baseline-results", "tools", "trial"):
            continue
        toks = set(re.split(r"[^a-z0-9]+", rel))
        if lang.lower() in toks and split in toks and (("blind" in toks) == blind):
            out.append(p)
    return sorted(out)


def load_language(lang, split="train", cfg=None, blind=None):
    """Load one language. The test split is always the blind file. For train, blind=True
    loads train.blind.json (same sentences, no gold), the right shape to test the real pipeline."""
    cfg = cfg or load_cfg()
    if blind is None:
        blind = split == "test"
    rows = []
    for p in find_files(lang, split, cfg["data_dir"], blind):
        rows += load_file(p)
    return [normalize(r, lang, i) for i, r in enumerate(rows)]


def load_baseline_predictions(lang, cfg=None):
    """The organizers' baseline predictions for one language as {source_sent_id: prediction}.
    The baseline was run on the training sentences, so it can be compared on our dev split."""
    cfg = cfg or load_cfg()
    p = os.path.join(cfg["data_dir"], "baseline-results", lang, "test.system.json")
    if not os.path.exists(p):
        return {}
    return {str(r["source_sent_id"]): r["prediction"] for r in load_file(p)}
