"""Few-shot prompt helpers for M3 evaluation."""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from src.data import load_file
from src.generate import SYSTEM, _HINT_LINE

ROOT = Path(__file__).resolve().parents[1]


class M3PromptError(Exception):
    """Raised when an M3 prompt cannot be built safely."""


class EvalCfg(TypedDict):
    """Config keys needed to build M3 prompts."""

    text_key: str
    paraphrase_key: str


class Message(TypedDict):
    """One chat message."""

    role: str
    content: str


class SplitRow(TypedDict, total=False):
    """Normalized split row fields used for few-shot examples."""

    id: str
    text: str
    idiom: str
    idiom_spans: list[str]
    mwe_type: str
    paraphrase: str


@dataclass(frozen=True, slots=True)
class Shot:
    """One few-shot example."""

    source_id: str
    text: str
    expression: str
    answer: str


@dataclass(frozen=True, slots=True)
class ShotSpec:
    """Selection request for few-shot examples."""

    lang: str
    count: int
    seed: int


@dataclass(frozen=True, slots=True)
class PromptSpec:
    """Inputs for one generation prompt."""

    text: str
    hint: str | None
    shots: tuple[Shot, ...]


@dataclass(frozen=True, slots=True)
class RetrySpec:
    """Inputs for one retry prompt."""

    prompt: PromptSpec
    previous: str
    reason: str


def example_expr(row: SplitRow) -> str:
    """Return the expression shown as a hint in a few-shot example."""
    spans = row.get("idiom_spans") or []
    expression = " ... ".join(spans) if spans else (row.get("idiom") or "")
    return re.sub(r"\s+(?=-)|(?<=['’])\s+", "", expression)


def pick_shots(spec: ShotSpec, cfg: EvalCfg) -> tuple[Shot, ...]:
    """Pick M2-style few-shot examples from the train split only."""
    if spec.count <= 0:
        return ()
    path = ROOT / "data" / "splits" / f"{spec.lang}.train.json"
    rows: list[SplitRow] = load_file(str(path))
    pool = [
        row
        for row in rows
        if row.get(cfg["text_key"])
        and row.get(cfg["paraphrase_key"])
        and (row.get("idiom_spans") or row.get("idiom"))
    ]
    random.Random(spec.seed).shuffle(pool)
    by_type: dict[str, list[SplitRow]] = {}
    for row in pool:
        key = row.get("mwe_type") or ""
        by_type.setdefault(key, []).append(row)
    order = sorted(by_type, key=lambda key: -len(by_type[key]))
    chosen: list[SplitRow] = []
    target = min(spec.count, len(pool))
    while len(chosen) < target:
        before = len(chosen)
        for key in order:
            if by_type[key] and len(chosen) < target:
                chosen.append(by_type[key].pop(0))
        if len(chosen) == before:
            break
    return tuple(
        Shot(
            source_id=str(row.get("id") or ""),
            text=str(row.get(cfg["text_key"]) or ""),
            expression=example_expr(row),
            answer=str(row.get(cfg["paraphrase_key"]) or ""),
        )
        for row in chosen
    )


def _question(text: str, hint: str | None) -> str:
    """Build one user turn, preserving the literal {lang} used during training."""
    question = f"Sentence: {text}"
    if hint:
        question += _HINT_LINE.format(hint=hint)
    return question


def build_messages(spec: PromptSpec) -> list[Message]:
    """Build system, few-shot, and final user turns for generation."""
    messages: list[Message] = [{"role": "system", "content": SYSTEM}]
    for shot in spec.shots:
        messages.append({"role": "user", "content": _question(shot.text, shot.expression)})
        messages.append({"role": "assistant", "content": shot.answer})
    messages.append({"role": "user", "content": _question(spec.text, spec.hint)})
    return messages


def build_retry_messages(spec: RetrySpec) -> list[Message]:
    """Build a retry prompt with the same few-shot context."""
    messages = build_messages(spec.prompt)
    messages.extend(
        [
            {"role": "assistant", "content": spec.previous},
            {"role": "user", "content": spec.reason},
        ]
    )
    return messages
