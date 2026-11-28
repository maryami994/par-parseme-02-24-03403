#!/usr/bin/env bash
# Runs everything from raw data to results. It grows as members add their pieces.
set -e
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/get_data.py            # M1: data + exact data version in results/data_commit.txt
python scripts/check_data.py          # M1: confirms the loader reads the real files
python scripts/make_dev_split.py      # M1: dev split
# TODO (M1): python scripts/run_baselines.py
# TODO (M1): python src/idiom_finder.py --split dev
# TODO (M2): python src/generate.py --variant fewshot
# TODO (M3): python src/finetune.py --mode pooled
# TODO (M4): python src/filter_rerank.py --n 8
# TODO (all): python src/pipeline.py --split dev
