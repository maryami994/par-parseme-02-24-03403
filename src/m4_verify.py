"""M4 verifier: does a candidate actually remove the expression, and is it plausible?

The gate is the same token-diff test as ``kept()`` in ``scripts/run_zero_shot.py``,
which in turn copies ``has_mwe_been_deleted()`` from the official ``evaluate.py``.
It uses the expression predicted by the finder, never the gold expression, so it is
allowed at test time.  If the finder expression does not occur in the source, the
gate is reported as ``None`` ("unknown") instead of silently passing the candidate.
"""
from __future__ import annotations

import difflib
import re
from typing import Any

import regex

from src.metrics import idiom_survives

# Same cleanup as evaluate.py / run_zero_shot.py.
PUNCT = r"[^\p{L}\p{N}\p{M}\p{Join_Control}'’`\-‐-‒–—―־]+"

SCRIPT_PATTERNS = {
    "FR": r"\p{Latin}",
    "KA": r"\p{Georgian}",
    "EL": r"\p{Greek}",
    "HE": r"\p{Hebrew}",
    "JA": r"\p{Han}|\p{Hiragana}|\p{Katakana}",
    "LV": r"\p{Latin}",
    "FA": r"\p{Arabic}",
    "PL": r"\p{Latin}",
    "PT": r"\p{Latin}",
    "RO": r"\p{Latin}",
    "SL": r"\p{Latin}",
    "SV": r"\p{Latin}",
    "UK": r"\p{Cyrillic}",
    "EN": r"\p{Latin}",
    "IT": r"\p{Latin}",
}

SPAN_SPLIT = re.compile(r"\s*\.\.\.\s*")


def spans(expression: str | None) -> list[str]:
    """Split a finder expression into its discontinuous parts."""
    return [part.strip() for part in SPAN_SPLIT.split(expression or "") if part.strip()]


def _expr_tokens(expression: str | None) -> list[str]:
    return [t for t in (regex.sub(PUNCT, "", w) for w in (expression or "").split()) if t and t != "..."]


def expression_in_source(expression: str | None, text: str, lang: str) -> bool:
    """True when the verifier can locate the finder expression in the source."""
    if not expression:
        return False
    if lang == "JA":
        return expression.replace(" ", "") in text.replace(" ", "")
    in_tokens = [regex.sub(PUNCT, "", t) for t in text.split()]
    return any(t in in_tokens for t in _expr_tokens(expression))


def kept(expression: str | None, text: str, output: str, lang: str) -> bool:
    """Copy of ``kept()`` from scripts/run_zero_shot.py (M2's retry/gate logic)."""
    if not expression:
        return False
    if lang == "JA":  # official gate uses spaCy here; an approximation, as in M2
        return expression in text and expression in output
    expr_tokens = _expr_tokens(expression)
    in_tokens = [regex.sub(PUNCT, "", t) for t in text.split()]
    if not expr_tokens or not any(t in in_tokens for t in expr_tokens):
        return False
    src, hyp = text.split(), output.split()
    removed = [
        regex.sub(PUNCT, "", token)
        for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, src, hyp).get_opcodes()
        if tag in ("delete", "replace")
        for token in src[i1:i2]
    ]
    return not any(token in expr_tokens for token in removed)


def gate_ok(expression: str | None, text: str, output: str, lang: str) -> bool | None:
    """None when the finder expression cannot be checked, otherwise the gate result."""
    if not expression_in_source(expression, text, lang):
        return None
    return not kept(expression, text, output, lang)


def elimination(expression: str | None, text: str, output: str) -> float:
    """1.0 when no part of the expression survives, 0.0 when all of it survives.

    Character 3-grams (``src.metrics.idiom_survives``) tolerate inflection and work
    for Japanese.  For discontinuous expressions the worst surviving part counts.
    """
    parts = spans(expression)
    if not parts:
        return 0.0 if " ".join(output.split()) == " ".join(text.split()) else 1.0
    survived = []
    for part in parts:
        # character 3-grams need >=3 chars; for shorter spans check containment
        if len(re.sub(r"\s+", "", part)) < 3:
            survived.append(part.casefold() in output.casefold())
        else:
            survived.append(idiom_survives(output, part))
    return 1.0 - max(survived)


def script_ok(lang: str, text: str) -> bool:
    """Reject answers written mainly in another script (e.g. Chinese for Hebrew)."""
    pattern = SCRIPT_PATTERNS.get(lang)
    if not pattern or not text.strip():
        return True
    letters = regex.findall(r"\p{L}", text)
    if not letters:
        return False
    expected = regex.findall(pattern, text)
    return len(expected) / len(letters) >= 0.6


def length_ok(lang: str, source: str, output: str) -> bool:
    """Catch truncation and runaway outputs; Japanese is compared in characters."""
    if not output.strip():
        return False
    if lang == "JA":
        src_len = len(re.sub(r"\s+", "", source))
        out_len = len(re.sub(r"\s+", "", output))
    else:
        src_len, out_len = len(source.split()), len(output.split())
        if out_len < 2:
            return False
    if not src_len:
        return False
    return 0.5 <= out_len / src_len <= 2.0


def repetition_ok(output: str) -> bool:
    """Reject degenerate loops such as the same 5-gram repeated many times."""
    tokens = re.findall(r"\w+", output.lower())
    if len(tokens) < 6:
        return True
    if len(set(tokens)) / len(tokens) < 0.4:
        return False
    grams = [" ".join(tokens[i:i + 5]) for i in range(len(tokens) - 4)]
    return max((grams.count(g) for g in set(grams)), default=0) <= 2


def artifact_free(output: str) -> bool:
    """Reject answer-format leftovers and model markup (not ordinary words)."""
    if "<think" in output or "</think" in output:
        return False
    return not re.search(r"(?im)^\s*(expression|sentence|output|answer)\s*:", output)


def evaluate(expression: str | None, text: str, output: str, lang: str) -> dict[str, Any]:
    """All verifier signals for one candidate, with a single hard-valid flag."""
    output = output or ""
    copy = " ".join(output.split()) == " ".join(text.split())
    gate = gate_ok(expression, text, output, lang)
    checks = {
        "copy": copy,
        "gate": gate,
        "script": script_ok(lang, output),
        "length": length_ok(lang, text, output),
        "repetition": repetition_ok(output),
        "artifact": artifact_free(output),
    }
    valid = (
        not copy
        and gate is True
        and checks["script"]
        and checks["length"]
        and checks["repetition"]
        and checks["artifact"]
    )
    checks["elimination"] = round(elimination(expression, text, output), 4)
    checks["hint_known"] = gate is not None
    checks["valid"] = valid
    return checks
