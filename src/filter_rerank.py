"""M4: candidate generation, filter, repair, reranker and diversity (paper rows 6-8).

One candidate pool is generated per seed, then three cumulative selectors read it:

  filter  row 6: keep candidates that pass the finder-based gate and plausibility
                 checks, choose the one that removes the expression most fully
  repair  row 7: same, but use one targeted retry when no sample passes
  rerank  row 8: same, then rank valid candidates by LaBSE meaning + Qwen
                 fluency and apply a diversity-aware MMR penalty

The prompt is M2's v2 + 1 train example + finder hint + retry (``m2_fs1_hint_retry``),
so the comparison isolates M4's selection.  No gold span is read.

Usage:
  # row 6: generate the pool and write the filter variant
  python src/filter_rerank.py --seed 11 --n 8 --methods filter
  # rows 7 and 8 reuse results/preds/_m4_pool_s11 (no generation)
  python src/filter_rerank.py --seed 11 --n 8 --methods repair
  python src/filter_rerank.py --seed 11 --n 8 --methods rerank
  # CPU plumbing check, no model download
  python src/filter_rerank.py --dry --seed 11 --n 3 --methods filter --limit 5

Then score each variant with:
  python scripts/score_dev.py --variant m4_filter_s11 --member M4 --seed 11
  python scripts/score_diversity.py --variant m4_filter_s11 --member M4 --seed 11
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT).startswith("/kaggle/input/"):
    sys.exit(
        "M4 must run from a writable copy. On Kaggle, run:\n"
        "  bash /kaggle/input/<dataset>/m4-code/scripts/kaggle_setup.sh\n"
        "then work from /kaggle/working/parseme-m4."
    )
sys.path.insert(0, str(ROOT))

from src.common import load_cfg, load_seeds, log_result, set_seed  # noqa: E402
from src.generate import paraphrase  # noqa: E402
from src.m4_prompt import add_retry, build_messages, clean, pick_shots, retry_reason  # noqa: E402
from src.m4_rank import (  # noqa: E402
    FluencyScorer,
    LabseScorer,
    TokenOverlapScorer,
    changed_tokens,
    mmr_choice,
    quality,
)
from src.m4_verify import evaluate, spans  # noqa: E402

METHODS = ("filter", "repair", "rerank")


# --------------------------------------------------------------------------- arguments
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--seed", type=int, default=11)
ap.add_argument("--n", type=int, help="candidates per sentence (default m4_candidates in config)")
ap.add_argument("--repair-n", type=int, help="retry candidates when no sample is valid (default m4_repair_candidates)")
ap.add_argument("--temperature", type=float, help="default m4_temperature in config")
ap.add_argument("--shots", type=int, default=1)
ap.add_argument("--shot-seed", type=int, help="seed for few-shot example selection (default: split_seed)")
ap.add_argument("--methods", nargs="+", choices=METHODS, default=list(METHODS))
ap.add_argument("--variant-prefix", default="m4")
ap.add_argument("--pool", help="candidate pool directory (default: results/preds/_m4_pool_s<seed>)")
ap.add_argument("--regenerate", action="store_true", help="ignore and overwrite an existing pool")
ap.add_argument("--langs", nargs="*")
ap.add_argument("--limit", type=int)
ap.add_argument("--hint-dir", default="results/spans/xlmr_base")
ap.add_argument("--no-hint", action="store_true", help="ablation: no finder expression in the prompt")
ap.add_argument("--model", help="Hugging Face model id (default: model_name in configs/config.yaml)")
ap.add_argument("--quant", choices=["4bit", "8bit", "none"], default="4bit")
ap.add_argument("--max-new-tokens", type=int, help="default: max_new_tokens in configs/config.yaml")
ap.add_argument("--encoder", help="LaBSE model id (default: encoder_name in configs/config.yaml)")
ap.add_argument("--encoder-revision", help="default: encoder_revision in configs/config.yaml")
ap.add_argument("--semantic-weight", type=float, default=None)
ap.add_argument("--elimination-weight", type=float, default=None)
ap.add_argument("--fluency-weight", type=float, default=None)
ap.add_argument("--diversity-weight", type=float, default=None)
ap.add_argument("--no-greedy", action="store_true", help="do not add the greedy M2 output to the pool")
ap.add_argument("--dry", action="store_true", help="no GPU/model: synthetic candidates for plumbing only")
ap.add_argument("--show-prompt", action="store_true", help="print the first M4 conversation and exit")
ap.add_argument("--no-log", action="store_true", help="do not append selection metrics to results/log.csv")
args = ap.parse_args()

cfg = load_cfg()
seeds = load_seeds()
args.n = int(cfg.get("m4_candidates", 8)) if args.n is None else args.n
args.repair_n = int(cfg.get("m4_repair_candidates", 4)) if args.repair_n is None else args.repair_n
args.temperature = float(cfg.get("m4_temperature", 0.8)) if args.temperature is None else args.temperature
if args.n < 1:
    ap.error("--n must be at least 1")
if args.repair_n < 0:
    ap.error("--repair-n must be at least 0")

args.max_new_tokens = args.max_new_tokens or int(cfg["max_new_tokens"])
args.shot_seed = args.shot_seed if args.shot_seed is not None else int(seeds["split_seed"])
args.semantic_weight = cfg.get("m4_semantic_weight", 0.6) if args.semantic_weight is None else args.semantic_weight
args.elimination_weight = cfg.get("m4_elimination_weight", 0.2) if args.elimination_weight is None else args.elimination_weight
args.fluency_weight = cfg.get("m4_fluency_weight", 0.2) if args.fluency_weight is None else args.fluency_weight
args.diversity_weight = cfg.get("m4_diversity_weight", 0.15) if args.diversity_weight is None else args.diversity_weight
args.encoder = args.encoder or cfg.get("encoder_name", "sentence-transformers/LaBSE")
args.encoder_revision = args.encoder_revision or cfg.get("encoder_revision")
args.model_name = args.model or cfg["model_name"]
args.model_revision = cfg.get("model_revision") if args.model_name == cfg["model_name"] else None
langs = args.langs or cfg["languages"]
methods = list(dict.fromkeys(args.methods))


def resolve(path: str | Path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


pool_dir = resolve(args.pool) if args.pool else ROOT / "results/preds" / (
    f"_m4_pool{'_dry' if args.dry else ''}_s{args.seed}"
)


def source_id(row: dict[str, Any]) -> str:
    return str(row["raw"]["source_sent_id"])


def hint_map(lang: str, rows: Sequence[dict[str, Any]]) -> dict[str, str]:
    """Finder expressions keyed by source_sent_id; never gold."""
    if args.no_hint:
        return {}
    path = resolve(args.hint_dir) / lang / "expressions.json"
    if not path.exists():
        print(f"{lang} WARNING: no {path}, running without hints")
        return {}
    with path.open(encoding="utf-8") as f:
        found = {str(item["source_sent_id"]): item.get("expression") for item in json.load(f)}
    return {source_id(row): found[source_id(row)] for row in rows
            if found.get(source_id(row))}


def dev_rows(lang: str) -> list[dict[str, Any]]:
    path = ROOT / "data/splits" / f"{lang}.dev.json"
    if not path.exists():
        print(f"{lang} no dev split, skipped")
        return []
    with path.open(encoding="utf-8") as f:
        rows = json.load(f)[: args.limit]
    return [row for row in rows if row.get("text")]


def pool_fingerprint() -> dict[str, Any]:
    return {
        "seed": args.seed,
        "n": args.n,
        "repair_n": args.repair_n,
        "temperature": args.temperature,
        "shots": args.shots,
        "shot_seed": args.shot_seed,
        "hint_dir": args.hint_dir,
        "no_hint": args.no_hint,
        "model": args.model_name,
        "model_revision": args.model_revision,
        "max_new_tokens": args.max_new_tokens,
        "dry": args.dry,
        "greedy": not args.no_greedy,
    }


def load_model(name: str, quant: str, revision: str | None = None):
    """Same loader as scripts/run_zero_shot.py (kept here because that script parses argv)."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    if torch.cuda.is_available():
        dtype = torch.bfloat16 if torch.cuda.get_device_capability()[0] >= 8 else torch.float16
    else:
        # CPU-only runs (e.g. a local smoke with a small model) need fp32;
        # bitsandbytes 4/8-bit requires CUDA and cannot be used here.
        dtype = torch.float32
        if quant != "none":
            print(f"WARNING: no CUDA; ignoring --quant {quant} and using float32 on CPU")
            quant = "none"
    kwargs = dict(device_map="auto" if torch.cuda.is_available() else "cpu", torch_dtype=dtype)
    if revision:
        kwargs["revision"] = revision
    if quant == "4bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_compute_dtype=dtype, bnb_4bit_quant_type="nf4"
        )
    elif quant == "8bit":
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
    tokenizer = AutoTokenizer.from_pretrained(name, padding_side="left", **({"revision": revision} if revision else {}))
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    try:
        model = AutoModelForCausalLM.from_pretrained(name, **kwargs)
    except ValueError:  # e.g. Gemma 3 27B is registered as image-text-to-text
        from transformers import AutoModelForImageTextToText
        model = AutoModelForImageTextToText.from_pretrained(name, **kwargs)
    print(f"loaded {name}{'@' + revision[:7] if revision else ''} ({quant}) as {type(model).__name__}")
    return tokenizer, model.eval()


# --------------------------------------------------------------------------- pool generation
def dry_outputs(text: str, expression: str | None) -> list[str]:
    """Delete words of the finder expression (or a middle word) without a model."""
    words = text.split()
    outputs: list[str] = []
    for part in spans(expression):
        for word in part.split():
            for i, candidate in enumerate(words):
                if candidate.strip(".,;:!?»«\"'()[]") == word.strip(".,;:!?»«\"'()[]"):
                    outputs.append(" ".join(words[:i] + words[i + 1:]))
                    break
    if not outputs and len(words) > 1:
        outputs.append(" ".join(words[:1] + words[2:]))
    if len(words) > 2:
        outputs.append(" ".join(words[:-1]))
    outputs.append(text)  # invalid copy, like M2's dry mode
    return list(dict.fromkeys(outputs))


def candidate(expression: str | None, text: str, output: str, lang: str, kind: str) -> dict[str, Any]:
    checks = evaluate(expression, text, output, lang)
    return {"text": output, "kind": kind, **checks}


def add_candidates(
    candidates: list[dict[str, Any]],
    outputs: Sequence[str],
    expression: str | None,
    text: str,
    lang: str,
    kind: str,
) -> None:
    seen = {" ".join(item["text"].split()) for item in candidates}
    for raw in outputs:
        output = clean(raw)
        key = " ".join(output.split())
        if not output or key in seen:
            continue
        seen.add(key)
        candidates.append(candidate(expression, text, output, lang, kind))


def generate_sentence(
    tok,
    model,
    lang: str,
    text: str,
    hint: str | None,
    shots,
) -> list[dict[str, Any]]:
    messages = build_messages(lang, text, shots, hint)
    candidates: list[dict[str, Any]] = []
    if args.dry:
        add_candidates(candidates, dry_outputs(text, hint), hint, text, lang, "greedy")
    else:
        if not args.no_greedy:
            add_candidates(candidates, paraphrase(tok, model, messages, n=1, temperature=0.0,
                                                   max_new_tokens=args.max_new_tokens, enable_thinking=False), hint, text, lang, "greedy")
        sampled = args.n - (0 if args.no_greedy else 1)
        if sampled > 0:
            add_candidates(candidates, paraphrase(tok, model, messages, n=sampled, temperature=args.temperature,
                                                   max_new_tokens=args.max_new_tokens, enable_thinking=False), hint, text, lang, "sample")
    if not candidates:
        candidates.append(candidate(hint, text, text, lang, "greedy"))

    known = any(item["hint_known"] for item in candidates)
    valid = any(item["valid"] for item in candidates)
    all_copied = all(item["copy"] for item in candidates)
    needs_repair = (known and not valid) or (not known and all_copied)
    if not needs_repair or args.repair_n <= 0:
        return candidates

    # Use M2's own greedy answer as the retry context when available; it is the
    # sentence the "you kept the expression" message refers to.
    greedy = next((item for item in candidates if item["kind"] == "greedy"), None)
    previous = greedy["text"] if greedy else max(candidates, key=lambda item: item["elimination"])["text"]
    retry = add_retry(messages, previous, retry_reason(lang, hint))
    if args.dry:
        repair = dry_outputs(text, hint)
        add_candidates(candidates, repair, hint, text, lang, "repair_greedy")
    else:
        if not args.no_greedy:
            add_candidates(candidates, paraphrase(tok, model, retry, n=1, temperature=0.0,
                                                   max_new_tokens=args.max_new_tokens, enable_thinking=False), hint, text, lang,
                           "repair_greedy")
        sampled = args.repair_n - (0 if args.no_greedy else 1)
        if sampled > 0:
            add_candidates(candidates, paraphrase(tok, model, retry, n=sampled, temperature=args.temperature,
                                                   max_new_tokens=args.max_new_tokens, enable_thinking=False), hint, text, lang,
                           "repair_sample")
    return candidates


def read_pool(lang: str) -> list[dict[str, Any]] | None:
    path = pool_dir / lang / "candidates.json"
    if args.regenerate or not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    rows = data.get("rows", [])
    return rows or None


def write_pool(lang: str, rows: Sequence[dict[str, Any]]) -> None:
    path = pool_dir / lang / "candidates.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump({"language": lang, "rows": list(rows)}, f, ensure_ascii=False, indent=1)


def check_pool() -> None:
    pool_dir.mkdir(parents=True, exist_ok=True)
    meta_path = pool_dir / "run_config.json"
    fingerprint = pool_fingerprint()
    if meta_path.exists() and not args.regenerate:
        with meta_path.open(encoding="utf-8") as f:
            old = json.load(f)
        if old.get("fingerprint") != fingerprint:
            sys.exit(
                f"pool {pool_dir} was generated with different settings.\n"
                f"  old: {old.get('fingerprint')}\n  new: {fingerprint}\n"
                "Use --regenerate to overwrite it, or --pool for another directory."
            )
    with meta_path.open("w", encoding="utf-8") as f:
        json.dump({"fingerprint": fingerprint, "args": vars(args)}, f, ensure_ascii=False, indent=1)


def show_prompt() -> None:
    """Print the first M4 conversation without loading a model."""
    for lang in langs:
        rows = dev_rows(lang)
        if not rows:
            continue
        hints = hint_map(lang, rows)
        shots = pick_shots(lang, args.shots, args.shot_seed, cfg)
        for message in build_messages(lang, rows[0]["text"], shots, hints.get(source_id(rows[0]))):
            print(f"[{message['role']}]\n{message['content']}\n")
        return
    print("no dev split found; run scripts/get_data.py and scripts/make_dev_split.py first")


def build_pool(tok, model):
    for lang_index, lang in enumerate(langs):
        rows = dev_rows(lang)
        if not rows:
            continue
        cached = read_pool(lang)
        if cached and len(cached) == len(rows):
            print(f"{lang} reusing {len(cached)} pooled sentences from {pool_dir / lang}")
            continue
        hints = hint_map(lang, rows)
        shots = pick_shots(lang, args.shots, args.shot_seed, cfg)
        if not args.dry and tok is None:
            tok, model = load_model(args.model_name, args.quant, args.model_revision)
        set_seed(args.seed + lang_index)
        pooled: list[dict[str, Any]] = []
        for i, row in enumerate(rows, 1):
            text = row["text"]
            hint = hints.get(source_id(row))
            candidates = generate_sentence(tok, model, lang, text, hint, shots)
            pooled.append({
                "source_sent_id": source_id(row),
                "id": row.get("id"),
                "text": text,
                "hint": hint,
                "hint_known": any(item["hint_known"] for item in candidates),
                "candidates": candidates,
            })
            if i % 10 == 0 or i == len(rows):
                print(f"  {lang} {i}/{len(rows)} generated", flush=True)
        write_pool(lang, pooled)
        print(f"{lang} wrote {len(pooled)} sentences to {pool_dir / lang / 'candidates.json'}")
    return tok, model


# --------------------------------------------------------------------------- selection
def allowed(row: dict[str, Any], method: str) -> list[dict[str, Any]]:
    candidates = row["candidates"]
    if method == "filter":
        samples = [item for item in candidates if not item["kind"].startswith("repair")]
        return samples or candidates
    return candidates


def select_language(lang: str, rows: Sequence[dict[str, Any]], method: str,
                    labse, fluency) -> tuple[list[dict[str, Any]], dict[str, float]]:
    selection: list[dict[str, Any]] = []
    selected_signatures: list[set[str]] = []
    for row in rows:
        candidates = allowed(row, method)
        valid = [item for item in candidates if item["valid"]]
        pool = valid or candidates or row["candidates"]
        if not pool:
            pool = [candidate(row.get("hint"), row["text"], row["text"], lang, "fallback")]
        texts = [item["text"] for item in pool]
        semantic: list[float | None] = [None] * len(pool)
        fluency_scores: list[float | None] = [None] * len(pool)
        if method == "rerank":
            semantic = list(labse.score(row["text"], texts)) if labse else [0.0] * len(pool)
            if fluency is not None and args.fluency_weight > 0:
                fluency_scores = list(fluency.score(texts))
            else:
                fluency_scores = [0.5] * len(pool)
            qualities = [
                quality(semantic[i] or 0.0, pool[i]["elimination"], fluency_scores[i] or 0.5, args)
                for i in range(len(pool))
            ]
            signatures = [changed_tokens(row["text"], text) for text in texts]
            index, penalty, _ = mmr_choice(qualities, signatures, selected_signatures, args.diversity_weight)
            if signatures:
                selected_signatures.append(signatures[index])
        else:
            index = max(range(len(pool)), key=lambda i: (pool[i]["elimination"], -i))
            penalty = 0.0
        chosen = pool[index]
        selection.append({
            "source_sent_id": row["source_sent_id"],
            "prediction": chosen["text"],
            "kind": chosen["kind"],
            "valid": bool(chosen["valid"]),
            "fallback": not bool(chosen["valid"]),
            "elimination": chosen["elimination"],
            "semantic": semantic[index],
            "fluency": fluency_scores[index],
            "diversity_penalty": round(penalty, 4),
            "n_valid": len(valid),
            "n_candidates": len(candidates),
        })

    metrics = summarize(rows, selection, method)
    if method == "filter":  # row 6 has no repair stage
        metrics["m4_repair_rate"] = 0.0
        metrics["m4_repair_success"] = 0.0
    return selection, metrics


def summarize(rows: Sequence[dict[str, Any]], selection: Sequence[dict[str, Any]], method: str) -> dict[str, float]:
    n = max(1, len(rows))
    repair_rows = [row for row in rows if any(item["kind"].startswith("repair") for item in row["candidates"])]
    repair_success = [row for row in repair_rows
                      if any(item["valid"] and item["kind"].startswith("repair") for item in row["candidates"])]
    metrics = {
        "m4_hint_known": sum(1 for row in rows if any(item["hint_known"] for item in row["candidates"])) / n,
        "m4_valid_rate": sum(1 for item in selection if item["n_valid"] > 0) / n,
        "m4_repair_rate": len(repair_rows) / n,
        "m4_repair_success": len(repair_success) / max(1, len(repair_rows)),
        "m4_fallback_rate": sum(1 for item in selection if item["fallback"]) / n,
        "m4_mean_elimination": sum(item["elimination"] for item in selection) / n,
        "m4_mean_candidates": sum(item["n_candidates"] for item in selection) / n,
    }
    if method == "rerank":
        metrics.update({
            "m4_mean_semantic": sum((item["semantic"] or 0.0) for item in selection) / n,
            "m4_mean_fluency": sum((item["fluency"] or 0.5) for item in selection) / n,
            "m4_mean_diversity_penalty": sum(item["diversity_penalty"] for item in selection) / n,
        })
    return metrics


def write_variant(method: str, per_language: dict[str, tuple[list[dict[str, Any]], dict[str, float]]]) -> None:
    variant = f"{args.variant_prefix}_{method}_s{args.seed}"
    out_dir = ROOT / "results/preds" / variant
    out_dir.mkdir(parents=True, exist_ok=True)
    for lang, (selection, metrics) in per_language.items():
        lang_dir = out_dir / lang
        lang_dir.mkdir(parents=True, exist_ok=True)
        with (lang_dir / "test.system.json").open("w", encoding="utf-8") as f:
            json.dump(
                [{"source_sent_id": item["source_sent_id"], "prediction": item["prediction"]}
                 for item in selection],
                f, ensure_ascii=False, indent=1,
            )
        with (lang_dir / "selection.json").open("w", encoding="utf-8") as f:
            json.dump(selection, f, ensure_ascii=False, indent=1)
        if not args.no_log:
            for metric, value in metrics.items():
                log_result("M4", variant, lang, args.seed, "dev", metric, round(value, 4))
        print(f"{lang}: {method} wrote {len(selection)} predictions to {lang_dir}")
    with (out_dir / "run_config.json").open("w", encoding="utf-8") as f:
        json.dump({
            "variant": variant,
            "method": method,
            "seed": args.seed,
            "n": args.n,
            "repair_n": args.repair_n,
            "temperature": args.temperature,
            "shots": args.shots,
            "shot_seed": args.shot_seed,
            "hint_dir": None if args.no_hint else args.hint_dir,
            "model": None if args.dry else args.model_name,
            "model_revision": args.model_revision,
            "encoder": args.encoder,
            "encoder_revision": args.encoder_revision,
            "weights": {
                "semantic": args.semantic_weight,
                "elimination": args.elimination_weight,
                "fluency": args.fluency_weight,
                "diversity": args.diversity_weight,
            },
        }, f, ensure_ascii=False, indent=1)


def main() -> None:
    if args.show_prompt:
        show_prompt()
        return
    check_pool()
    tok = model = None
    tok, model = build_pool(tok, model)

    rows_by_lang = {}
    for lang in langs:
        path = pool_dir / lang / "candidates.json"
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            rows_by_lang[lang] = json.load(f)["rows"]

    for method in methods:
        labse = None
        fluency = None
        if method == "rerank":
            if args.dry:
                labse = TokenOverlapScorer()
            elif args.encoder.lower() != "none":
                labse = LabseScorer(args.encoder, args.encoder_revision)
            if not args.dry and args.fluency_weight > 0:
                if tok is None:
                    tok, model = load_model(args.model_name, args.quant, args.model_revision)
                fluency = FluencyScorer(tok, model)
        per_language = {}
        for lang, rows in rows_by_lang.items():
            selection, metrics = select_language(lang, rows, method, labse, fluency)
            per_language[lang] = (selection, metrics)
            print(f"{lang}: valid={metrics['m4_valid_rate']:.2f} "
                  f"fallback={metrics['m4_fallback_rate']:.2f} repair={metrics['m4_repair_rate']:.2f}")
        if per_language:
            write_variant(method, per_language)


if __name__ == "__main__":
    main()
