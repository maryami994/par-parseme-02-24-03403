#!/usr/bin/env bash
# Runs everything from raw data to results. It grows as members add their pieces.
#
#   bash run_all.sh            full run (GPU needed from the "GPU steps" section on)
#   bash run_all.sh --smoke    quick end-to-end check, no GPU, a few minutes: data, dev split,
#                              lexicon baseline, and 5 sentences per language (all 13) through the
#                              generator in dry mode (copies the input; no model is downloaded, so
#                              it runs without a GPU) and the official format check + evaluator.
#                              Writes nothing to results/log.csv.
#
# Environment: on Kaggle the setup is scripts/kaggle_setup.sh; elsewhere a .venv is created.
#   SKIP_SETUP=1   use the current Python environment as it is
#   PYTHON=...     interpreter to use (default: python, or python3 if python is missing)
#   EVALUATOR=...  path to another evaluate.py (testing only; default: the official one)
set -euo pipefail
cd "$(dirname "$0")"

# Kaggle mounts uploaded datasets read-only under /kaggle/input. Work from a
# writable copy instead so data/, results/ and the log can be written.
if [[ "$PWD" == /kaggle/input/* ]]; then
  WORK="/kaggle/working/parseme-m4"
  mkdir -p "$WORK"
  cp -a "$PWD/." "$WORK/"
  cd "$WORK"
fi

SMOKE=0
[ "${1:-}" = "--smoke" ] && SMOKE=1
PY=${PYTHON:-$(command -v python >/dev/null 2>&1 && echo python || echo python3)}
EVAL_ARG=()
[ -n "${EVALUATOR:-}" ] && EVAL_ARG=(--evaluator "$EVALUATOR")
step() { echo; echo "=== $*"; }

# ---------------------------------------------------------------- setup
if [ "${SKIP_SETUP:-0}" != "1" ]; then
  if [ -d /kaggle ]; then
    step "Kaggle setup"
    bash scripts/kaggle_setup.sh                   # deps, data, dev split, dev gold
  else
    step "Local setup"
    [ -d .venv ] || "$PY" -m venv .venv
    # shellcheck disable=SC1091
    source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
    PY=python
    pip install -q -r requirements.txt
    "$PY" -m spacy download ja_core_news_sm      # evaluate.py loads it at import time
  fi
fi

# ---------------------------------------------------------------- M1: data (CPU)
step "M1 data: download (pinned in results/data_commit.txt), check, dev split, dev gold"
"$PY" scripts/get_data.py
"$PY" scripts/patch_evaluator.py
"$PY" scripts/check_data.py
"$PY" scripts/make_dev_split.py
"$PY" scripts/make_dev_gold.py
"$PY" scripts/find_spans.py --check-data        # gold spans mapped onto the plain sentences

if [ "$SMOKE" = "1" ]; then
  step "SMOKE: lexicon baseline (row c), all 13 languages"
  "$PY" scripts/lexicon_baseline.py --no-log
  step "SMOKE: 5 sentences per language through the generator (dry: copies the input, so every sentence must score 0) + official scorer"
  "$PY" scripts/run_zero_shot.py --dry --prompt v2 --variant smoke_dry --limit 5
  "$PY" scripts/score_dev.py --variant smoke_dry --no-log "${EVAL_ARG[@]}"
  rm -rf results/preds/smoke_dry
  step "SMOKE: M4 dry pool + filter (no GPU) + official scorer + diversity"
  "$PY" src/filter_rerank.py --dry --seed 11 --n 3 --methods filter --limit 5 \
    --variant-prefix smoke_m4 --pool results/preds/smoke_m4_pool --no-log
  "$PY" scripts/score_dev.py --variant smoke_m4_filter_s11 --no-log "${EVAL_ARG[@]}"
  "$PY" scripts/score_diversity.py --variant smoke_m4_filter_s11 --no-log
  rm -rf results/preds/smoke_m4_filter_s11 results/preds/smoke_m4_pool
  step "SMOKE OK"
  exit 0
fi

# ---------------------------------------------------------------- M1: CPU rows
step "Row 0: organizers' baseline re-scored on dev"
"$PY" scripts/score_dev.py --variant 0_organizer_baseline "${EVAL_ARG[@]}"
step "Row c: lexicon baseline"
"$PY" scripts/lexicon_baseline.py
"$PY" scripts/score_dev.py --variant c_lexicon "${EVAL_ARG[@]}"

# ---------------------------------------------------------------- M1: GPU steps
step "Row 1: zero-shot Qwen2.5-7B-Instruct, prompt v2, no hint"
"$PY" scripts/run_zero_shot.py --variant 2_zs_prompt_v2 --prompt v2
"$PY" scripts/score_dev.py --variant 2_zs_prompt_v2 "${EVAL_ARG[@]}"
step "Row 1 check: zero-shot Qwen2.5-7B-Instruct with the organizers' prompt (model vs prompt)"
"$PY" scripts/run_zero_shot.py --variant 9_zs_org_prompt --prompt org
"$PY" scripts/score_dev.py --variant 9_zs_org_prompt "${EVAL_ARG[@]}"
step "Idiom finder: XLM-RoBERTa token tagger (span F1 on dev)"
"$PY" scripts/find_spans.py --name xlmr_base
step "Row 3: generator + predicted expression"
"$PY" scripts/run_zero_shot.py --variant 3_v2_predhint --prompt v2 --retry --hint pred --hint-dir results/spans/xlmr_base
"$PY" scripts/score_dev.py --variant 3_v2_predhint "${EVAL_ARG[@]}"
step "Row 4: generator + gold expression (upper bound, dev only)"
"$PY" scripts/run_zero_shot.py --variant 8_v2_goldhint --prompt v2 --retry --hint gold
"$PY" scripts/score_dev.py --variant 8_v2_goldhint "${EVAL_ARG[@]}"
step "M1 error analysis sheets (results/error_analysis/)"
"$PY" scripts/export_error_analysis.py

# ---------------------------------------------------------------- M2: prompted generator (GPU)
HINT=(--hint pred --hint-dir results/spans/xlmr_base)
m2() {   # variant, seed written to the log, extra options
  step "M2: $1"
  "$PY" scripts/run_zero_shot.py --variant "$1" --prompt v2 "${@:3}"
  "$PY" scripts/score_dev.py --variant "$1" --member M2 --seed "$2" "${EVAL_ARG[@]}"
}
# Default runs use the split seed 4417 for few-shot example selection; seed variants use S.
for k in 1 3 5; do m2 "m2_fs$k" 4417 --shots "$k"; done
for k in 0 1 3; do m2 "m2_fs${k}_hint" 4417 --shots "$k" "${HINT[@]}"; done
m2 m2_fs1_hint_tgt 4417 --shots 1 --instr target "${HINT[@]}"
m2 m2_fs1_hint_retry 4417 --shots 1 --retry "${HINT[@]}"
for k in 1 3; do for s in 11 22 33; do m2 "m2_fs${k}_hint_s$s" "$s" --shots "$k" --shot-seed "$s" "${HINT[@]}"; done; done
step "M2 error analysis"
"$PY" scripts/export_error_analysis_m2.py

# ---------------------------------------------------------------- other members
if [ "${RUN_M3:-0}" = "1" ]; then
  step "M3: LoRA fine-tuning and scoring (opt-in)"
  # Seeds 12 and 22 are the two runs reported in the paper (seed 33 did not finish).
  for s in ${M3_SEEDS:-12 22}; do
    "$PY" src/finetune.py --mode pooled --seed "$s" --train-hint --batch-size 1 --accum-steps 8 --max-len 256 --epochs 3
    "$PY" scripts/eval_m3.py --adapter "results/adapters/pooled_hint/seed$s" --variant "m3_pooled_hint_s${s}_hint_retry" --seed "$s" --max-input-len 512 --hint-dir results/spans/xlmr_base --retry
  done
else
  echo "M3 skipped (set RUN_M3=1 to train adapters; optional M3_SEEDS=\"12 22\")"
fi

# ---------------------------------------------------------------- M4: selection (GPU/CPU, opt-in)
if [ "${RUN_M4:-0}" = "1" ]; then
  step "M4: candidate pool, filter, repair, LaBSE reranker and diversity (opt-in)"
  for s in ${M4_SEEDS:-11}; do
    # One pool per seed; rows 6-8 only change the selection policy.
    "$PY" src/filter_rerank.py --seed "$s" --n 8 --methods filter repair rerank
    for m in filter repair rerank; do
      "$PY" scripts/score_dev.py --variant "m4_${m}_s${s}" --member M4 --seed "$s" "${EVAL_ARG[@]}"
      "$PY" scripts/score_diversity.py --variant "m4_${m}_s${s}" --member M4 --seed "$s"
    done
  done
else
  echo "M4 skipped (set RUN_M4=1; optional M4_SEEDS=\"11 22 33\")"
fi
step "Done. Every number is in results/log.csv"
