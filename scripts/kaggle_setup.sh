#!/bin/bash
# One-shot setup for a fresh Kaggle (or Colab) GPU session. Run from the repo root:
#   !bash scripts/kaggle_setup.sh
# Installs what run_zero_shot.py and the official evaluate.py need, then fetches the data,
# cuts the dev split and writes the dev gold. Safe to re-run.
set -e
pip install -q pyyaml regex bitsandbytes accelerate bert-score "json-spec[cli]" spacy
pip install -q git+https://github.com/estevelouis/WG4      # provides "diversutils", imported by evaluate.py
python -m spacy download ja_core_news_sm                    # evaluate.py loads it at import time
python scripts/get_data.py
python scripts/make_dev_split.py
python scripts/make_dev_gold.py
python -c "import diversutils, bert_score, spacy; spacy.load('ja_core_news_sm'); print('scorer deps OK')"
