# Par-PARSEME (SemEval-2027 Task 4): Team <TEAM-NAME>-<COURSE-CODE>

Multilingual paraphrasing of idioms. Input: a plain sentence with one unmarked idiom. Output: a paraphrase in which the idiom is gone and the meaning is kept.
Task page: https://unidive.lisn.upsaclay.fr/doku.php?id=other-events:par-parseme

> Status: work in progress. Sections marked TODO are filled by the member named in brackets.

## Requirements
- OS: Linux, macOS or Windows (Git Bash or PowerShell). Python 3.10 or newer. Git installed.
- GPU: not needed for data loading, dev split and baseline scoring. A GPU with 16 GB (free Colab or Kaggle) is needed for the model steps.
- RAM: 8 GB for data steps. TODO (M2, M3): add runtime and GPU memory per experiment.

## Setup
```bash
git clone <REPO-URL> par-parseme
cd par-parseme
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Data
- Source: https://gitlab.com/parseme/sharedtask-data/-/tree/master/par-parseme (training data, trial data, tools, baseline results).
- Extra data for the idiom finder: PARSEME 2.0 subtask 1 corpus, http://hdl.handle.net/11372/LRT-6123 (organizers confirmed train, dev and test subsets may be used).
- Command: `python scripts/get_data.py` (downloads only the `par-parseme` folder, saves the exact data version in `results/data_commit.txt`).
- Check the loader: `python scripts/check_data.py`. The table must show records and idioms for all 13 languages.
- Licence: TODO (M1): copy the licence statement from the data repository.
- Rule: a system reads only the plain sentence (`raw_text`). The tagged `text` field and the gold idiom are used for training and scoring only.

## Reproduce main results
```bash
bash run_all.sh
```
Expected files: `data/splits/*.json`, `results/log.csv`, `results/preds/*.json`. TODO (all): add runtime once the full pipeline exists.

## Reproduce each experiment
One command per table row of the paper. TODO (each member): add your rows.

| Row | Variant | Command | Owner |
| --- | --- | --- | --- |
| 0 | Organizers' baseline | read from `baseline-results` in the data repo (see scripts/eval_official.sh) | M1 |
| 1 | Zero-shot LLM, no hint | TODO | M1 |

## Official checks
Validator and evaluator: `bash scripts/eval_official.sh <predictions file>`. TODO (M1): fill in the commands from the data README.
Never submit a file that the validator has not accepted.

## Seeds and splits
- Seeds for trained or sampled runs: 11, 22, 33 (`configs/seeds.yaml`).
- Dev split: 20% of each language's training data, cut with seed 4417, by `scripts/make_dev_split.py`. Minimum 10 sentences per language.
- Test labels are never used. Few-shot examples and training data come from the training split only.

## Models and citations
Every external model, dataset, library and piece of code is listed here and cited in the paper.
- PARSEME 2.0 and Par-PARSEME data and task: Scholivet et al. (2026), PARSEME shared task 2.0 overview, MWE 2026 workshop.
- Organizers' baseline: https://github.com/racai-ai/mwe_baseline (gpt-oss-20b through Ollama).
- TODO (M2, M3, M4, M1): add each model with its exact name and revision, and each library.

## AI-assistant use
TODO (everyone): list each assistant used (name, version), what it produced (code, text), and who reviewed it. Example: "Claude (Sonnet 5.5) drafted the data loader; M1 reviewed and tested it." Each member can explain every line they submit.

## Contribution table
Experiments only.

| Member | Code and experiments owned | Paper rows |
| --- | --- | --- |
| M1 | TODO: baselines, idiom finder variants, hint ablation | 0, 1, 3, 4 |
| M2 | TODO: prompted generator variants | 2, 3 |
| M3 | TODO: LoRA fine-tuning variants | 5 |
| M4 | TODO: filter, repair, reranker, diversity | 6, 7, 8 |

## Repository layout
```
configs/    config.yaml, seeds.yaml, prompts/
data/       downloaded data and dev splits (not committed)
notebooks/  exploration only
paper/      paper source
proof/      screenshots of registration and leaderboard
results/    log.csv (every number in the paper), preds/
scripts/    get_data.py, inspect_data.py, check_data.py, make_dev_split.py, eval_official.sh
src/        common.py, data.py, metrics.py and each member's code
```
