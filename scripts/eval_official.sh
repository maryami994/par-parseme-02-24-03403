#!/usr/bin/env bash
# Official validator + evaluator for ONE language.
# Usage: bash scripts/eval_official.sh <LANG> <gold.json> <predictions.json>
# Example (baseline vs training gold):
#   bash scripts/eval_official.sh FR data/sharedtask-data/par-parseme/FR/train.json \
#        data/sharedtask-data/par-parseme/baseline-results/FR/test.system.json
# Needs: pip install bert-score json-spec  (evaluate.py also uses numpy, spacy for JA)
set -euo pipefail
LANG_CODE=${1:?usage: eval_official.sh LANG gold.json pred.json}
GOLD=${2:?missing gold file}
PRED=${3:?missing prediction file}
T=data/sharedtask-data/par-parseme/tools

# 1. format check of the prediction file (official schema)
json validate --schema-file "$T/test.system.schema.json" --document-file "$PRED" > /dev/null
echo "format OK: $PRED"

# 2. official metric (MWE-gated BERTScore + diversity). Japanese needs --is_JA.
# The tools are run from their own folder, so make the paths absolute first.
GOLD=$(realpath "$GOLD"); PRED=$(realpath "$PRED")
cd "$T"
if [ "$LANG_CODE" = "JA" ]; then
  python evaluate.py --is_JA "$GOLD" "$PRED"
else
  python evaluate.py "$GOLD" "$PRED"
fi
