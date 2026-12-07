#!/bin/bash
# One-shot setup for a fresh Kaggle (or Colab) GPU session. Run from the repo root:
#   !bash scripts/kaggle_setup.sh
# Installs what run_zero_shot.py and the official evaluate.py need, then fetches the data,
# cuts the dev split and writes the dev gold. Safe to re-run.
set -e

# Kaggle mounts uploaded datasets read-only under /kaggle/input. If this script is
# launched from there, copy the project to a writable folder and re-run itself there.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ "$ROOT" == /kaggle/input/* ]]; then
  WORK="/kaggle/working/parseme-m4"
  mkdir -p "$WORK"
  cp -a "$ROOT/." "$WORK/"
  cd "$WORK"
  exec bash scripts/kaggle_setup.sh "$@"
fi
cd "$ROOT"

pip install -q pyyaml regex bitsandbytes accelerate bert-score "json-spec[cli]" spacy sentence-transformers==5.7.0
pip install -q git+https://github.com/estevelouis/WG4@fe5936aaacd0213f8426ddfbf2eefc7bb25a4a28  # diversutils, pinned as in requirements.txt
python -m spacy download ja_core_news_sm                    # evaluate.py loads it at import time
python scripts/get_data.py
python scripts/patch_evaluator.py
python scripts/make_dev_split.py
python scripts/make_dev_gold.py
python -c "import diversutils, bert_score, spacy; spacy.load('ja_core_news_sm'); print('scorer deps OK')"
