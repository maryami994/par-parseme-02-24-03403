"""Generate M3 dev predictions from a saved LoRA adapter and score them."""
from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import regex
import torch
from peft import PeftModel

ROOT = Path(__file__).resolve().parents[1]
NAMES = {
    "FR": "French", "KA": "Georgian", "EL": "Greek", "HE": "Hebrew",
    "JA": "Japanese", "LV": "Latvian", "FA": "Persian", "PL": "Polish",
    "PT": "Portuguese", "RO": "Romanian", "SL": "Slovenian", "SV": "Swedish",
    "UK": "Ukrainian", "EN": "English", "IT": "Italian",
}
RETRY_V2 = (
    "Your sentence is identical to the original, so the multiword expression is still there. "
    "Find the expression and rewrite the sentence again, replacing the words of the expression "
    "with other {lang} words that keep the meaning. Output only the rewritten sentence."
)
RETRY_KEPT = (
    "Your sentence still contains every word of \"{expr}\", so the expression is still there. "
    "Rewrite the sentence again so that at least the main word of \"{expr}\" is replaced by "
    "other {lang} words that keep the meaning. Output only the rewritten sentence."
)
PUNCT = r"[^\p{L}\p{N}\p{M}\p{Join_Control}'’`\-‐-‒–—―־]+"
sys.path.insert(0, str(ROOT))

from src.common import load_cfg, load_seeds
from src.data import load_file
from src.idiom_finder import load_llm
from src.m3_shots import (
    M3PromptError,
    PromptSpec,
    RetrySpec,
    ShotSpec,
    build_messages,
    build_retry_messages,
    pick_shots,
)


def clean(raw: str) -> str:
    """Keep the first answer line and drop common answer prefixes."""
    lines = [line.strip() for line in raw.strip().splitlines() if line.strip()]
    text = lines[0] if lines else ""
    text = re.sub(
        r"^(rewritten sentence|sentence|output|answer)\s*:\s*", "", text, flags=re.I
    )
    return text.strip('"“”«»„').strip()


def fit_custom_ids(tokenizer, text: str, max_input_len: int, messages_for):
    """Fit any chat prompt by shortening the sentence, not the instruction or retry turn."""

    def ids_for(value: str):
        prompt = tokenizer.apply_chat_template(
            messages_for(value),
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        return tokenizer(prompt, add_special_tokens=False)["input_ids"]

    ids = ids_for(text)
    if len(ids) <= max_input_len:
        return ids

    overhead = len(ids_for(""))
    budget = max_input_len - overhead
    if budget <= 0:
        raise M3PromptError("--max-input-len too small for the prompt")
    sentence_ids = tokenizer(text, add_special_tokens=False)["input_ids"]
    clipped = sentence_ids[:budget]
    for _ in range(5):
        candidate = tokenizer.decode(clipped, skip_special_tokens=True)
        ids = ids_for(candidate)
        if len(ids) <= max_input_len:
            return ids
        excess = len(ids) - max_input_len
        clipped = clipped[:-max(1, excess + 1)]
        if not clipped:
            break
    ids = ids_for("")
    if len(ids) > max_input_len:
        raise M3PromptError("--max-input-len too small for the prompt")
    return ids


def fit_prompt_ids(tokenizer, spec: PromptSpec, max_input_len: int):
    """Fit a prompt by shortening the sentence, not by cutting the instruction."""
    return fit_custom_ids(
        tokenizer,
        spec.text,
        max_input_len,
        lambda value: build_messages(replace(spec, text=value)),
    )


def same(x: str, y: str) -> bool:
    return " ".join(x.split()) == " ".join(y.split())


def kept(expr: str | None, text: str, out: str, lang: str) -> bool:
    """M2 gate: True when the predicted expression is certainly still present."""
    if not expr:
        return False
    if lang == "JA":
        return expr in text and expr in out
    etoks = [t for t in (regex.sub(PUNCT, "", w) for w in expr.split()) if t and t != "..."]
    in_toks = [regex.sub(PUNCT, "", t) for t in text.split()]
    if not etoks or not any(t in in_toks for t in etoks):
        return False
    src, hyp = text.split(), out.split()
    removed = [
        regex.sub(PUNCT, "", t)
        for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, src, hyp).get_opcodes()
        if tag in ("delete", "replace")
        for t in src[i1:i2]
    ]
    return not any(t in etoks for t in removed)


def load_hints(lang: str, rows, hint_dir: str | None):
    if not hint_dir:
        return [None] * len(rows)
    path = ROOT / hint_dir / lang / "expressions.json"
    if not path.exists():
        print(f"{lang}: no {path}, running without hints")
        return [None] * len(rows)
    found = {
        str(item["source_sent_id"]): item["expression"]
        for item in load_file(str(path))
    }
    return [found.get(str(row["raw"]["source_sent_id"])) for row in rows]


def generate_text(model, tokenizer, ids, budget: int) -> str:
    input_ids = torch.tensor([ids], device=model.device)
    attention_mask = torch.ones_like(input_ids)
    with torch.no_grad():
        output = model.generate(
            input_ids=input_ids,
            attention_mask=attention_mask,
            max_new_tokens=budget,
            do_sample=False,
            use_cache=True,
        )
    return tokenizer.decode(output[0][len(ids) :], skip_special_tokens=True)


def fit_retry_ids(tokenizer, spec: RetrySpec, max_input_len: int):
    """Fit a retry prompt by shortening the sentence, keeping the retry turn intact."""
    return fit_custom_ids(
        tokenizer,
        spec.prompt.text,
        max_input_len,
        lambda value: build_retry_messages(
            replace(spec, prompt=replace(spec.prompt, text=value))
        ),
    )


def main() -> None:
    """Write official-format dev predictions, then call the official scorer."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", default="results/adapters/pooled/seed11")
    parser.add_argument("--variant", default="m3_pooled_s11")
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--langs", nargs="*")
    parser.add_argument("--max-input-len", type=int, default=256)
    parser.add_argument("--max-new-tokens", type=int, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--hint-dir", default=None)
    parser.add_argument("--shots", type=int, default=0)
    parser.add_argument("--shot-seed", type=int, default=None)
    parser.add_argument("--retry", action="store_true")
    parser.add_argument("--no-score", action="store_true")
    args = parser.parse_args()

    cfg = load_cfg()
    seeds = load_seeds()
    shot_seed = args.shot_seed if args.shot_seed is not None else seeds["split_seed"]
    langs = args.langs or cfg["languages"]
    budget = args.max_new_tokens if args.max_new_tokens is not None else cfg["max_new_tokens"]

    tokenizer, model = load_llm(cfg)
    model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    for lang in langs:
        split_path = ROOT / "data" / "splits" / f"{lang}.dev.json"
        if not split_path.exists():
            print(f"{lang}: no {split_path}, skipped")
            continue
        rows = load_file(str(split_path))
        if args.limit is not None:
            rows = rows[: args.limit]
        hints = load_hints(lang, rows, args.hint_dir)
        shots = pick_shots(ShotSpec(lang, args.shots, shot_seed), cfg)
        dev_ids = {str(row["id"]) for row in rows}
        if any(shot.source_id in dev_ids for shot in shots):
            raise M3PromptError("few-shot example taken from dev")
        predictions = []
        fixed = 0
        for row, hint in zip(rows, hints):
            text = row.get(cfg["text_key"])
            if not text:
                continue
            prompt = PromptSpec(text, hint, shots)
            ids = fit_prompt_ids(tokenizer, prompt, args.max_input_len)
            raw = generate_text(model, tokenizer, ids, budget)
            answer = clean(raw)
            if args.retry and (same(answer, text) or kept(hint, text, answer, lang)):
                expr = hint if kept(hint, text, answer, lang) else None
                name = NAMES.get(lang, lang)
                reason = (
                    RETRY_KEPT.format(expr=expr, lang=name)
                    if expr
                    else RETRY_V2.format(lang=name)
                )
                retry = RetrySpec(prompt, answer, reason)
                try:
                    retry_ids = fit_retry_ids(tokenizer, retry, args.max_input_len)
                except (M3PromptError, ValueError) as exc:
                    print(f"{lang}: retry skipped ({exc})")
                    retry_ids = None
                if retry_ids is not None:
                    retry_raw = generate_text(model, tokenizer, retry_ids, budget)
                    retry_answer = clean(retry_raw)
                    if (
                        retry_answer
                        and not same(retry_answer, text)
                        and not kept(hint, text, retry_answer, lang)
                    ):
                        answer = retry_answer
                        fixed += 1
            predictions.append(
                {
                    "source_sent_id": str(row["raw"]["source_sent_id"]),
                    "prediction": answer,
                }
            )
        out_dir = ROOT / "results" / "preds" / args.variant / lang
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "test.system.json", "w", encoding="utf-8") as handle:
            json.dump(predictions, handle, ensure_ascii=False, indent=1)
        print(
            f"{lang}: {len(predictions)} predictions -> {out_dir}"
            + (f", shots: {len(shots)}" if args.shots else "")
            + (f", fixed by retry: {fixed}" if args.retry else "")
        )

    if not args.no_score:
        command = [
            sys.executable,
            str(ROOT / "scripts" / "score_dev.py"),
            "--variant",
            args.variant,
            "--member",
            "M3",
            "--seed",
            str(args.seed),
        ]
        if args.langs:
            command.extend(["--langs", *args.langs])
        subprocess.run(command, check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
