"""M2-compatible prompt helpers for M4, without importing ``run_zero_shot.py``.

``scripts/run_zero_shot.py`` parses arguments at import time, so M4 cannot reuse
its ``chat()``, ``clean()`` and ``pick_shots()`` functions directly.  The code
below is a small copy of the v2 path only (the prompt behind M2's best run
``m2_fs1_hint_retry``): the instruction is in the first user turn, each train
example ends with its expression hint, and the dev sentence ends with the
finder hint.  Keeping this separate from M2/M3 means those logged runs are not
touched and the M4 comparison really isolates the selection stage.

No gold dev information is used here: shots come from the train split only and
the hint comes from ``results/spans/<finder>/<LANG>/expressions.json``.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[1]
PROMPT_PATH = ROOT / "configs/prompts/v2_en.json"

NAMES = {
    "FR": "French", "KA": "Georgian", "EL": "Greek", "HE": "Hebrew", "JA": "Japanese",
    "LV": "Latvian", "FA": "Persian", "PL": "Polish", "PT": "Portuguese", "RO": "Romanian",
    "SL": "Slovenian", "SV": "Swedish", "UK": "Ukrainian", "EN": "English", "IT": "Italian",
}

# Exact retry wording of scripts/run_zero_shot.py for prompt v2 (RETRY_V2 and
# RETRY_KEPT + " Output only the rewritten sentence."), not the v1/v3 variants.
RETRY_V2 = ("Your sentence is identical to the original, so the multiword expression is still there. "
            "Find the expression and rewrite the sentence again, replacing the words of the expression "
            "with other {lang} words that keep the meaning. Output only the rewritten sentence.")
RETRY_KEPT = ("Your sentence still contains every word of \"{expr}\", so the expression is still there. "
              "Rewrite the sentence again so that at least the main word of \"{expr}\" is replaced by "
              "other {lang} words that keep the meaning. Keep everything else unchanged. "
              "Output only the rewritten sentence.")


@dataclass(frozen=True)
class Shot:
    """One train example shown in the conversation."""

    text: str
    expression: str
    answer: str


def _prompt_cfg() -> dict[str, str]:
    with PROMPT_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def example_expr(row: dict[str, Any]) -> str:
    """Expression of a train row, with tokenizer spaces removed."""
    spans = row.get("idiom_spans") or []
    expression = " ... ".join(spans) if spans else (row.get("idiom") or "")
    return re.sub(r"\s+(?=-)|(?<=['’])\s+", "", str(expression))


def pick_shots(lang: str, count: int, seed: int, cfg: dict[str, Any] | None = None) -> list[Shot]:
    """M2-style few-shot examples from the train split of the same language.

    Mirrors ``pick_shots()`` in ``scripts/run_zero_shot.py``: shuffle with the
    fixed seed, group by MWE type, then cycle the most frequent type first.
    """
    if count <= 0:
        return []
    cfg = cfg or {}
    text_key = cfg.get("text_key", "text")
    path = ROOT / "data/splits" / f"{lang}.train.json"
    with path.open(encoding="utf-8") as f:
        rows = json.load(f)
    pool = [
        row for row in rows
        if row.get(text_key) and row.get("minimal") and (row.get("idiom_spans") or row.get("idiom"))
    ]
    random.Random(seed).shuffle(pool)
    by_type: dict[str, list[dict[str, Any]]] = {}
    for row in pool:
        by_type.setdefault(str(row.get("mwe_type") or ""), []).append(row)
    order = sorted(by_type, key=lambda key: -len(by_type[key]))
    chosen: list[dict[str, Any]] = []
    while len(chosen) < min(count, len(pool)):
        before = len(chosen)
        for key in order:
            if by_type[key] and len(chosen) < count:
                chosen.append(by_type[key].pop(0))
        if len(chosen) == before:
            break
    return [
        Shot(
            text=str(row.get(text_key) or ""),
            expression=example_expr(row),
            answer=str(row.get("minimal") or ""),
        )
        for row in chosen
    ]


def _question(lang: str, text: str, hint: str | None, first: bool) -> str:
    """One user turn: full instruction on the first turn, then ``Sentence: ...``."""
    if first:
        question = _prompt_cfg()["instruction"].format(lang=NAMES[lang], text=text)
    else:
        question = f"Sentence: {text}"
    if hint:
        question += _prompt_cfg()["hint"].format(hint=hint)
    return question


def build_messages(
    lang: str,
    text: str,
    shots: Sequence[Shot] = (),
    hint: str | None = None,
) -> list[dict[str, str]]:
    """The exact v2 conversation used by M2 for one dev sentence."""
    messages: list[dict[str, str]] = []
    for shot in shots:
        messages.append({"role": "user", "content": _question(lang, shot.text, shot.expression, not messages)})
        messages.append({"role": "assistant", "content": shot.answer})
    messages.append({"role": "user", "content": _question(lang, text, hint, not messages)})
    return messages


def add_retry(messages: Sequence[dict[str, str]], previous: str, reason: str) -> list[dict[str, str]]:
    """Append M2's retry turn to an existing conversation."""
    return list(messages) + [
        {"role": "assistant", "content": previous},
        {"role": "user", "content": reason},
    ]


def retry_reason(lang: str, expression: str | None) -> str:
    """M2's retry text, depending on whether a usable expression is known."""
    if expression:
        return RETRY_KEPT.format(expr=expression, lang=NAMES[lang])
    return RETRY_V2.format(lang=NAMES[lang])


def clean(raw: str) -> str:
    """M2's answer cleanup: first non-empty line, no answer prefix or quotes."""
    raw = re.sub(r"(?s)<think>.*?(</think>|$)", "", raw or "")
    lines = [line.strip() for line in raw.strip().split("\n") if line.strip()]
    text = lines[0] if lines else ""
    text = re.sub(r"^(rewritten sentence|sentence|output|answer)\s*:\s*", "", text, flags=re.I)
    return text.strip('"“”«»„').strip()
