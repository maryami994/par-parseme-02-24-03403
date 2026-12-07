"""Compatibility bridge for the team guide.

M2's generator lives in ``scripts/run_zero_shot.py``. The guide and the
M3/M4 skeletons import ``SYSTEM``, ``build_messages`` and ``paraphrase``
from ``src.generate``. This module exposes those names using the same
prompt/config files; it does not duplicate M2's experiment logic.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from src.common import load_cfg

__all__ = ["SYSTEM", "build_messages", "paraphrase"]

ROOT = Path(__file__).resolve().parents[1]


def _v2_prompt() -> dict[str, str]:
    with (ROOT / "configs/prompts/v2_en.json").open(encoding="utf-8") as f:
        return json.load(f)


_INSTRUCTION = _v2_prompt()["instruction"]
SYSTEM: str = _INSTRUCTION.split("\n\nSentence:")[0]
_HINT_LINE: str = _v2_prompt()["hint"]


def build_messages(
    sentence: str,
    shots: Sequence[dict[str, Any]],
    hint: str | None = None,
    cfg: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Chat messages: system prompt, few-shot turns, then the sentence."""
    cfg = cfg or load_cfg()
    t, p = cfg["text_key"], cfg["paraphrase_key"]
    msgs = [{"role": "system", "content": SYSTEM}]
    for ex in shots:
        msgs.append({"role": "user", "content": str(ex[t])})
        msgs.append({"role": "assistant", "content": str(ex[p])})
    user = f"Sentence: {sentence}"
    if hint:
        user += _HINT_LINE.format(hint=hint)
    msgs.append({"role": "user", "content": user})
    return msgs


def paraphrase(
    tok: Any,
    model: Any,
    msgs: Sequence[dict[str, str]],
    n: int = 1,
    temperature: float = 0.0,
    max_new_tokens: int | None = None,
    enable_thinking: bool | None = None,
) -> list[str]:
    """Generate ``n`` paraphrases with the pinned config token budget.

    M2 passes ``enable_thinking=False`` to the chat template; M4 sets it too so
    its greedy candidate is byte-for-byte the same prompt as ``m2_fs1_hint_retry``.
    """
    import torch

    cfg = load_cfg()
    budget = cfg["max_new_tokens"] if max_new_tokens is None else max_new_tokens
    template_kwargs = {"add_generation_prompt": True}
    if enable_thinking is not None:
        template_kwargs["enable_thinking"] = enable_thinking
    text = tok.apply_chat_template(
        list(msgs), tokenize=False, **template_kwargs
    )
    enc = tok(text, return_tensors="pt", add_special_tokens=False).to(model.device)
    sample = temperature > 0
    with torch.no_grad():
        out = model.generate(
            **enc,
            max_new_tokens=budget,
            do_sample=sample,
            temperature=temperature if sample else None,
            top_p=0.95 if sample else None,
            num_return_sequences=n,
        )
    return [
        tok.decode(o[enc["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        for o in out
    ]
