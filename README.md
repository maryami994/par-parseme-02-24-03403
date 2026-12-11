# Par-PARSEME (SemEval-2027 Task 4): Team TransformersPrime-02-24-03403

Multilingual paraphrasing of idioms. Input: a plain sentence with one unmarked idiom. Output: a paraphrase in which the idiom is gone and the meaning is kept.
Task page: https://unidive.lisn.upsaclay.fr/doku.php?id=other-events:par-parseme

## Requirements
- OS: Linux or a Kaggle notebook is recommended; macOS also works. On Windows, `pip install -r requirements.txt` needs Microsoft C++ Build Tools, because `diversutils` (the official scorer's diversity library) is compiled C code; without them the install stops with "Microsoft Visual C++ 14.0 or greater is required". On Linux a C compiler (`gcc`, package `build-essential`) is needed for the same reason. Git installed.
- Python: 3.10 or newer; the pinned versions in `requirements.txt` were tested with Python 3.13 on Kaggle.
- GPU: not needed for data loading, dev split and baseline scoring. A GPU with 16 GB (free Colab or Kaggle) is needed for the model steps.
- RAM: 8 GB for data steps. M1 (measured on Kaggle, GPU T4 x2): the full M1 pipeline takes about 1 hour (setup about 5 minutes; one generator variant over all 13 languages 10 to 18 minutes; idiom finder training about 3 minutes; scoring a variant about 1 to 3 minutes). GPU memory: Qwen2.5-7B in 4-bit needs about 5 to 6 GB for its weights and XLM-R base about 1 GB (estimates from the model sizes, not measured). `run_all.sh --smoke` and the lexicon baseline need no GPU. M2 (Kaggle T4 x2, same generator): setup plus six prompting runs over all 13 languages took 82 minutes. M2 did not measure GPU memory (same model and quantization as M1). M3 (T4, 16 GB): training took about 15 minutes per seed; evaluation took about 20 minutes per seed. Training was stable at max-len 256; 4-bit NF4 LoRA used about 8 GB of GPU memory under load.

## Setup
```bash
git clone https://github.com/maryami994/par-parseme-02-24-03403.git par-parseme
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
- Licence: the `par-parseme` folder of the data repository contains no licence file (checked 28 Nov 2026, data commit in `results/data_commit.txt`); the sentences come mostly from the PARSEME 2.0 corpus (http://hdl.handle.net/11372/LRT-6123), which states its own licences per language.
- Rule: a system reads only the plain sentence (`raw_text`). The tagged `text` field and the gold idiom are used for training and scoring only.

## Task facts (M1, checked 28 Nov 2026)
Checked against the data repository (data commit in `results/data_commit.txt`), the task page (https://unidive.lisn.upsaclay.fr/doku.php?id=other-events:par-parseme, read 28 Nov 2026) and our own runs.

| Question | Answer | Source |
| --- | --- | --- |
| Training data | Released for 13 languages: EL, FA, FR, HE, JA, KA, LV, PL, PT, RO, SL, SV, UK. 1601 sentences in the repository (66 to 150 per language; the task page says 1,742 source sentences, but its own type counts, 707 + 744 + 150, also sum to 1601). EN and IT are test-only (no training data). | `scripts/check_data.py`, task page |
| Test data | About 100 sentences per language for the 13 languages plus EN and IT, released **early January 2027** as `<LANG>/test.blind.json` (only `sent_id` and `raw_text`). At most 50% of the test idioms per language were seen in the training data, so the idiom finder must work on unseen idioms. | task page |
| Fields | `id`, `text` (sentence with the idiom tagged as `[[...]]`), `source_sent_id`, `raw_text` (plain sentence), `MWE_type` (NID 744, VID 707, AdjID 150), `label` (`"Creative: ..."` and `"Minimal: ..."` paraphrases). `train.blind.json` shows the test input: only `source_sent_id` and `raw_text`. | data README, `src/data.py` |
| Official metric | MWE-gated BERTScore (`bert-base-multilingual-cased`): 0 if no component of the idiom was removed, otherwise the best BERTScore against the two gold paraphrases. Diversity of novel words (entropy, variety, balance) is reported too. The final ranking uses the **manual** cross-language macro-average (idiom sense counted twice, plus sentence sense and grammaticality), which is not shown on Codabench. | data README, `tools/evaluate.py` |
| Gate detail | The gate compares whole space-separated tokens. In "l'Académie militaire" the token is "l'Académie", so replacing only "Académie" does **not** pass; changing "militaire" does. | `tools/evaluate.py`, `has_mwe_been_deleted()` |
| Evaluator command | `python evaluate.py gold.json pred.json` (add `--is_JA` for Japanese), run inside `tools/`. Needs `bert-score`, `spacy` + `ja_core_news_sm`, `regex` and `diversutils` (`pip install git+https://github.com/estevelouis/WG4`). Format check: `json validate` from `json-spec[cli]`. | `scripts/kaggle_setup.sh` |
| Organizers' baseline | RACAI's LLM baseline (https://github.com/racai-ai/mwe_baseline): a generic, not fine-tuned model with simple prompts, run on the training sentences. The task page says **gpt-oss-20b** through a local Ollama; the baseline CSV columns say `baseline-gpt-oss-120b` (we follow the task page and note the mismatch). Its CSV scores average 71.23 over the 13 languages, but they do **not** match the current `evaluate.py` (4 of 19 FR dev sentences disagree), so we compare against the organizers' predictions re-scored with `evaluate.py` on our dev split (FR: 62.32). | task page, `results/log.csv` |
| External models, APIs, extra data | Commercial API LLMs are **discouraged, not forbidden**; the organizers ask for models that run locally with public weights and code (fully open models preferred). We use open-weight models run locally. Extra data: the PARSEME 2.0 corpus (17 languages, about 5 million tokens, over 140,000 annotated MWEs), including its dev and test sets, may be used for training; a baseline MWE identification system trained on it is also provided. | task page |
| Submissions | On Codabench (PARSEME space); the submission link is not published yet. One paraphrase per source sentence; covering only some languages is allowed. The number of allowed submissions is not announced yet (the data README says there is a limit per system). | task page, data README |
| Registration | Expression-of-interest form done (`proof/Registeration.png`); participants' mailing list joined (https://groups.google.com/g/par-parseme-semeval-2025). Codabench is not part of the course submission: the organizers had not published the submission link, and the test data arrive in January 2027, after the 12 December deadline. | task page, `proof/` |
| Deadlines | Course project: **12 December 2026** (confirmed). SemEval: evaluation 10 to 31 January 2027 (possibly 22 January), paper February 2027, workshop 18–19 August 2027 (ACL 2027, Kyoto). The test data arrive after the course deadline, so the leaderboard result cannot be part of the 12 December submission. | instructor, task page |

## For teammates: data, dev split and scoring (M1)
Everything below runs on a laptop without a GPU, except the model runs.
```bash
python scripts/get_data.py          # data, pinned to the commit in results/data_commit.txt
python scripts/make_dev_split.py    # data/splits/<LANG>.train.json and <LANG>.dev.json (seed 4417)
python scripts/make_dev_gold.py     # dev gold for evaluate.py + the organizers' baseline on the same sentences
```
- **Load data in your code:** `from src.data import load_language`. Each record has `text` (the plain sentence, the only system input), `idiom` and `idiom_spans` (gold, training only), `minimal`, `creative`, `mwe_type` and `raw` (the original row). The split files `data/splits/<LANG>.<train|dev>.json` hold the same records.
- **Write predictions** as `results/preds/<variant>/<LANG>/test.system.json`, a list of `{"source_sent_id": ..., "prediction": ...}` for the dev sentences of that language.
- **Score and log:** `python scripts/score_dev.py --variant <variant> [--langs FR PT]`. It runs the official `evaluate.py`, checks the ids, prints each language and the macro-average, and appends `auto_bertscore` and `zero_rate` rows to `results/log.csv`. Partial runs are fine: only the predicted sentences are scored.
- **Few-shot examples and training data** come from `data/splits/<LANG>.train.json` only, never from dev.
- **Kaggle:** `!git clone https://github.com/maryami994/par-parseme-02-24-03403.git`, `%cd` into it, then `!bash scripts/kaggle_setup.sh` (installs the scorer's dependencies, gets the data, makes the splits and the dev gold).
- **Expressions predicted by the idiom finder** are in `results/spans/<name>/<LANG>/expressions.json` (`{"source_sent_id", "expression"}`), the input of `run_zero_shot.py --hint pred --hint-dir results/spans/<name>`.

## Reproduce main results
```bash
bash run_all.sh --smoke   # quick end-to-end check, no GPU, a few minutes: 5 sentences per language (all 13), generator in dry mode (no model download), official format check + evaluator; writes nothing to the log
bash run_all.sh           # full run; M1's GPU steps (rows 1, 3, 4, finder) take about 1 h on a Kaggle T4; M2 adds 14 runs (its first 6, with setup, took 82 min)
RUN_M3=1 RUN_M4=1 bash run_all.sh                  # also M3 (row 5c, seeds 12 and 22) and M4 (rows 6-8, seed 11)
RUN_M4=1 M4_SEEDS="11 22 33" bash run_all.sh     # M4 with all three seeds, as in the paper
```
M3 and M4 are opt-in because they train adapters or generate 8 candidates per sentence. M3's adapters are not on the Hugging Face Hub, so `RUN_M3=1` retrains them (GPU needed); rows 5, 5a and 5b also need the seed-11 no-hint adapter, trained by the row-5 command in the table below.
On Kaggle the script runs `scripts/kaggle_setup.sh`; elsewhere it creates `.venv` (set `SKIP_SETUP=1` to use the current environment). Expected files: `data/splits/*.json`, `results/log.csv`, `results/preds/<variant>/<LANG>/test.system.json`, `results/spans/<finder>/<LANG>/expressions.json`, `results/error_analysis/`. Runtime of the M1 part: about 1 hour on a Kaggle T4 x2 (see Requirements). M2: see Requirements. M3 (T4, 16 GB): about 15 minutes training per seed and about 20 minutes evaluation per seed, stable at max-len 256 with 4-bit NF4 LoRA at about 8 GB of GPU memory under load. M4: one candidate pool of 8 generations per sentence is the expensive step; rows 7 and 8 reuse that pool, so only row 6 pays the generation cost. Wall-clock time was not recorded in the Kaggle notebook; only dev scores are logged.

M1 error analysis: `python scripts/export_error_analysis.py` writes `results/error_analysis/m1_all_dev.csv` (every dev sentence: gold and predicted expression, rows 1, 3, 4 and their gate result), `m1_rating_sample.csv` (20 sentences to rate by hand: I, S, G from 0 to 3 as in the organizers' manual score) and `m1_error_counts.md` (counts per language and category).

## Reproduce each experiment
One command per table row of the paper. M1, M2, M3 and M4 rows are listed below. M4 dev scores are means over seeds 11, 22 and 33; full diagnostics and reference diversity were logged for seed 11 only (see `paper/drafts/m4_selection.tex`).

| Row | Variant | Command | Owner |
| --- | --- | --- | --- |
| 0 | Organizers' baseline, re-scored on dev | `python scripts/score_dev.py --variant 0_organizer_baseline` | M1 |
| 1 | Zero-shot LLM, no hint (Qwen2.5-7B-Instruct, 4-bit, prompt v2) | `python scripts/run_zero_shot.py --variant 2_zs_prompt_v2 --prompt v2` then `python scripts/score_dev.py --variant 2_zs_prompt_v2` | M1 |
| 1 check | Zero-shot LLM with the organizers' own prompt (their system and user template, word for word): same prompt as row 0, our model, so it separates the effect of the model from that of the prompt (dev macro 36.57 vs row 0's 70.53: the gap is the model) | `python scripts/run_zero_shot.py --variant 9_zs_org_prompt --prompt org` then `python scripts/score_dev.py --variant 9_zs_org_prompt` | M1 |
| 3 | Zero-shot LLM + expression predicted by the idiom finder | `python scripts/find_spans.py --name xlmr_base`, then `python scripts/run_zero_shot.py --variant 3_v2_predhint --prompt v2 --retry --hint pred --hint-dir results/spans/xlmr_base` and `score_dev.py` | M1 |
| 4 | Zero-shot LLM + gold expression (upper bound, dev only) | `python scripts/run_zero_shot.py --variant 8_v2_goldhint --prompt v2 --retry --hint gold` then `score_dev.py` | M1 |
| finder | Idiom finder span F1 and exact match on dev | `python scripts/find_spans.py --name xlmr_base` (logs `span_f1`, `span_exact`); seeds 22 and 33: `--name xlmr_base_s22 --seed 22`, `--name xlmr_base_s33 --seed 33` | M1 |
| finder variants | Prompted finder, zero-shot and 3-shot (prompt v3), scored like the tagger | `python scripts/run_zero_shot.py --variant 4_zs_v3 --prompt v3` (and `--variant 6_fs3_v3_verify --prompt v3 --retry --shots 3`), then `python scripts/score_spans.py --dir results/preds/4_zs_v3 --name prompted_zs_v3` | M1 |
| test spans | Finder predictions for the blind test set (January 2027) | `python scripts/find_spans.py --name xlmr_final --train-on all --save --predict-split test.blind` → `results/spans/xlmr_final/test.blind/<LANG>/expressions.json` | M1 |
| c | Lexicon baseline (no neural model): training idioms matched in the sentence, learned minimal edit or deletion | `python scripts/lexicon_baseline.py` (logs finder_lexicon `span_f1`, `span_exact`, `coverage`), then `python scripts/score_dev.py --variant c_lexicon` | M1 |
| 2 | 1-shot, no hint | `python scripts/run_zero_shot.py --variant m2_fs1 --prompt v2 --shots 1` then `python scripts/score_dev.py --variant m2_fs1 --member M2` | M2 |
| 2a | 3-shot, no hint | `python scripts/run_zero_shot.py --variant m2_fs3 --prompt v2 --shots 3` then `python scripts/score_dev.py --variant m2_fs3 --member M2` | M2 |
| 2b | 5-shot, no hint | `python scripts/run_zero_shot.py --variant m2_fs5 --prompt v2 --shots 5` then `python scripts/score_dev.py --variant m2_fs5 --member M2` | M2 |
| 3a | 0-shot + predicted expression | `python scripts/run_zero_shot.py --variant m2_fs0_hint --prompt v2 --hint pred --hint-dir results/spans/xlmr_base` then `python scripts/score_dev.py --variant m2_fs0_hint --member M2` | M2 |
| 3 | 1-shot + predicted expression | `python scripts/run_zero_shot.py --variant m2_fs1_hint --prompt v2 --hint pred --hint-dir results/spans/xlmr_base --shots 1` then `python scripts/score_dev.py --variant m2_fs1_hint --member M2` | M2 |
| 3b | 3-shot + predicted expression | `python scripts/run_zero_shot.py --variant m2_fs3_hint --prompt v2 --hint pred --hint-dir results/spans/xlmr_base --shots 3` then `python scripts/score_dev.py --variant m2_fs3_hint --member M2` | M2 |
| 3c | Row 3, instruction in the sentence's language | `python scripts/run_zero_shot.py --variant m2_fs1_hint_tgt --prompt v2 --hint pred --hint-dir results/spans/xlmr_base --shots 1 --instr target` then `python scripts/score_dev.py --variant m2_fs1_hint_tgt --member M2` | M2 |
| 3d | Row 3 + retry (final M2 system) | `python scripts/run_zero_shot.py --variant m2_fs1_hint_retry --prompt v2 --hint pred --hint-dir results/spans/xlmr_base --shots 1 --retry` then `python scripts/score_dev.py --variant m2_fs1_hint_retry --member M2` | M2 |
| seeds | Rows 3 and 3b, example seeds S = 11, 22, 33, K = 1, 3 | `python scripts/run_zero_shot.py --variant m2_fs<K>_hint_s<S> --prompt v2 --hint pred --hint-dir results/spans/xlmr_base --shots <K> --shot-seed <S>` then `python scripts/score_dev.py --variant m2_fs<K>_hint_s<S> --member M2 --seed <S>` | M2 |
| 5 | M3 no-hint LoRA/QLoRA (source adapter) | `python src/finetune.py --mode pooled --seed 11 --batch-size 1 --accum-steps 8 --max-len 256 --epochs 3 --eval` (score 41.19) | M3 |
| 5a | M3 fixed-eval no-hint | `python scripts/eval_m3.py --adapter results/adapters/pooled/seed11 --variant m3_pooled_s11_fix --seed 11 --max-input-len 256` (score 42.45) | M3 |
| 5b | M3 old adapters + hint+retry | `python scripts/eval_m3.py --adapter results/adapters/pooled/seed11 --variant m3_pooled_s11_hint_retry --seed 11 --max-input-len 512 --hint-dir results/spans/xlmr_base --retry` (score 67.01 mean) | M3 |
| 5c | M3 hint-trained best | `python src/finetune.py --mode pooled --seed 12 --train-hint --batch-size 1 --accum-steps 8 --max-len 256 --epochs 3`, then `python scripts/eval_m3.py --adapter results/adapters/pooled_hint/seed12 --variant m3_pooled_hint_s12_hint_retry --seed 12 --max-input-len 512 --hint-dir results/spans/xlmr_base --retry` (score 70.60 mean over seeds 12/22) | M3 |
| 5d | M3 1-shot ablation | `python scripts/eval_m3.py --adapter results/adapters/pooled_hint/seed12 --variant m3_pooled_hint_s12_hint_retry_1shot --seed 12 --max-input-len 1024 --hint-dir results/spans/xlmr_base --retry --shots 1 --shot-seed 4417` (score 70.08 mean) | M3 |
| 6 | M4 filter: best-of-8 candidates, finder-based gate (75.63 mean over seeds 11/22/33) | `python src/filter_rerank.py --seed 11 --n 8 --methods filter`, then `python scripts/score_dev.py --variant m4_filter_s11 --member M4 --seed 11` and `python scripts/score_diversity.py --variant m4_filter_s11 --member M4 --seed 11` | M4 |
| 7 | M4 filter + one repair round when no candidate passes (76.04 mean over seeds 11/22/33) | `python src/filter_rerank.py --seed 11 --n 8 --methods repair` (reuses `results/preds/_m4_pool_s11`), then score `m4_repair_s11` with both scripts | M4 |
| 8 | M4 + LaBSE/fluency reranker + diversity-aware selection (75.47 mean over seeds 11/22/33) | `python src/filter_rerank.py --seed 11 --n 8 --methods rerank` (reuses the same pool), then score `m4_rerank_s11` with both scripts | M4 |

Runs for the finder variants, the seeds and the fresh-environment smoke test: `notebooks/m1_extra_runs.ipynb`. Row 1 check (organizers' prompt): `notebooks/m1_org_prompt.ipynb`.

Prompt files: `configs/prompts/v2_en.json` (read by `--prompt v2`) and `v2_target.json` (read by `--instr target`). M2 error analysis: `python scripts/export_error_analysis_m2.py`. M2 choices: `docs/m2_design_choices.md`.

## M3 handoff (LoRA/QLoRA)
M3 adds hint-conditioned LoRA/QLoRA fine-tuning on the same pinned Qwen2.5-7B-Instruct base. The best M3 dev result is 70.60 (row 5c, mean over seeds 12/22), below M2's best dev result (76.02); M3 does not beat M2. Test data is not released until January 2027, so no test or leaderboard results are reported.

- Code: `src/finetune.py`, `scripts/eval_m3.py`, `src/m3_shots.py`
- Design choices: `docs/m3_design_choices.md`
- Discussion/Q&A: `docs/m3_discussion_qa.md`
- Slide: `docs/m3_slide.md`
- Paper section draft: `paper/drafts/m3_lora.tex` (the paper itself is `paper/paper.tex`)
- Error analysis: `results/error_analysis/m3_error_counts.md`

Development variants kept for the paper's analysis (FR only): `1_zero_shot` (prompt v1), `3_zs_v2_retry`, `4_zs_v3`, `5_zs_v3_verify`, `6_fs3_v3_verify`. Their commands are in the docstring of `scripts/run_zero_shot.py`.

## M4 handoff (candidate selection)
M4 keeps M2's prompt fixed (`m2_fs1_hint_retry`: prompt v2, 1 train example, predicted finder hint, retry) and adds selection. It generates one cached pool of 8 candidates per sentence (1 greedy M2 output + 7 sampled), then rows 6-8 apply cumulative policies: filter on the finder-based gate (row 6), one repair round when nothing passes (row 7), and LaBSE meaning + Qwen fluency reranking with an MMR diversity penalty (row 8). Gold spans are never read; the verifier only uses `results/spans/xlmr_base`.

- Code: `src/filter_rerank.py`, `src/m4_prompt.py`, `src/m4_verify.py`, `src/m4_rank.py`
- Diversity scorer: `scripts/score_diversity.py` (official changed-token entropy/variety/balance)
- Design choices: `docs/m4_design_choices.md`
- Discussion/Q&A: `docs/m4_discussion_qa.md`
- Slide: `docs/m4_slide.md`
- Error analysis: `results/error_analysis/m4_error_counts.md` (regenerate with `python scripts/export_error_analysis_m4.py`)
- Candidate pool: `results/preds/_m4_pool_s<seed>/<LANG>/candidates.json`; rows 7 and 8 reuse it
- Opt-in run: `RUN_M4=1 bash run_all.sh` (one seed by default; `M4_SEEDS="11 22 33"` for the paper)

## Official checks
- One language, any gold and prediction file: `bash scripts/eval_official.sh <LANG> <gold.json> <predictions.json>` (format check with the official schema, then `evaluate.py`).
- Dev split, all languages, logged: `python scripts/score_dev.py --variant <variant>`.
- Known crashes of the official `evaluate.py`, handled by `score_dev.py` and reported in its output: (1) it prints the scores and then crashes in the diversity part (`diversutils` IndexError) when almost no word was changed: the printed official scores are kept; (2) it crashes before printing when no sentence of a language passes the gate (BERTScore gets an empty list): `scripts/eval_fallback.py` reruns the official gate and BERTScore functions without the diversity part, which gives 0 by the official formula. Both happened only for the lexicon baseline (row c: FA, JA and PL, SL).
- Reproducibility: rerunning the whole notebook on a fresh Kaggle session reproduced all 179 previously logged dev values exactly (28 Nov 2026).
- Fresh environment: `bash run_all.sh --smoke` passed on a new Kaggle machine, including the scorer fallback (`notebooks/m1_extra_runs.ipynb`); the trained finder's span F1 over seeds 11, 22, 33 is 75.25 ± 0.18 (macro).
- Format check: `score_dev.py` validates every prediction file against the official schema (`tools/test.system.schema.json`) before scoring, with the json-spec CLI as on Codabench (built-in check of the same schema if the CLI is missing); a file that fails is not scored.
- Gold-leak check (plan risk table, M1 and M4): system rows read expressions only from a finder (`--hint pred --hint-dir results/spans/<finder>`) or use no hint; `--hint gold` is the dev-only upper bound (row 4), and `run_zero_shot.py` refuses it on any sentence without a gold span, such as blind test data. Before a submission, check that `hint` is `pred` or `none` in `results/preds/<variant>/run_config.json`.
- Never submit a file that the validator has not accepted.

## Design choices
M1's choices (model, prompt, learning rate, epochs, threshold, split, lexicon rules) and the evidence for each: `docs/m1_design_choices.md`.

## Seeds and splits
- Seeds for trained or sampled runs: 11, 22, 33 (`configs/seeds.yaml`).
- Dev split: 20% of each language's training data, cut with seed 4417, by `scripts/make_dev_split.py`. Minimum 10 sentences per language.
- Test labels are never used. Few-shot examples and training data come from the training split only.

## Models and citations
Every external model, dataset, library and piece of code is listed here and cited in the paper.
- PARSEME 2.0 and Par-PARSEME data and task: Scholivet et al. (2026), PARSEME shared task 2.0 overview, MWE 2026 workshop.
- Organizers' baseline: https://github.com/racai-ai/mwe_baseline (gpt-oss-20b through a local Ollama according to the task page; the baseline CSV names gpt-oss-120b, see Task facts).
- M1 generator: `Qwen/Qwen2.5-7B-Instruct` (Hugging Face, revision `a09a35458c702b33eeacc393d103063234e8bc28`, pinned in `configs/config.yaml`), 4-bit NF4 via bitsandbytes, greedy decoding. Other models can be passed with `--model`.
- M1 idiom finder: `xlm-roberta-base` (Hugging Face, revision `e73636d4f797dec63c3081bb6ed5c7b0bb3f2089`, pinned in `configs/config.yaml`), fine-tuned for token classification by `scripts/find_spans.py`.
- Official scorer dependencies: `bert-score` with `bert-base-multilingual-cased` (revision `3f076fdb1ab68d5b2880cb87a0886f315b8146f8`; loaded by the official `evaluate.py`, which does not pin it), spaCy `ja_core_news_sm`, `diversutils` (https://github.com/estevelouis/WG4).
- M1 libraries (exact versions in `requirements.txt`, from `results/pip_freeze.txt`): PyTorch 2.11.0, Transformers 5.20.2, bitsandbytes 0.50.2, Accelerate 1.15.0, bert-score 0.3.13, spaCy 3.8.16, json-spec 0.12.0, diversutils (commit fe5936a), regex, NumPy, pandas, PyYAML.
- M2 generator: the same `Qwen/Qwen2.5-7B-Instruct` revision as M1, 4-bit, greedy. The M2 Kaggle runs of 29 Nov 2026 used `scripts/kaggle_setup.sh` (Python 3.13); their library versions were not recorded separately. No new library.
- M3 fine-tuning: same pinned `Qwen/Qwen2.5-7B-Instruct` revision as M1/M2, 4-bit NF4 LoRA/QLoRA via `peft 0.21.2` and `bitsandbytes 0.50.2`. Training on a T4 used 3 epochs, LoRA r16, alpha 32, dropout 0.05, target modules q/k/v/o. M3 code: `src/finetune.py`, `scripts/eval_m3.py`, `src/m3_shots.py`.
- M4 reranker: `sentence-transformers/LaBSE` (Feng et al., 2022, *Language-agnostic BERT Sentence Embedding*), revision `836121a0533e5664b21c7aacc5d22951f2b8b25b`, pinned in `configs/config.yaml`; `sentence-transformers 5.7.0`. LaBSE truncates at 256 tokens. The fluency term uses the same pinned `Qwen/Qwen2.5-7B-Instruct` generator. Diversity uses `diversutils` (commit fe5936a), the same library as the official scorer.

## AI-assistant use
- M1: Claude Code (Claude Opus 5.5) drafted `scripts/make_dev_gold.py`, `run_zero_shot.py`, `score_dev.py`, `check_expressions.py`, `find_spans.py`, `lexicon_baseline.py`, `export_error_analysis.py`, `kaggle_setup.sh`, and `run_all.sh` . M1 reviewed the code, changed models used and code partitions according to observations, ran every experiment on Kaggle, and checked the scoring against the official `evaluate.py`.
- M1 quality check: the 20-sentence judgement in `results/error_analysis/m1_rating_sample_llm.csv` was rated by Claude Opus 5.5 (an LLM, not a native speaker), because no team member reads these languages. It is reported as an LLM-assisted judgement, not as a manual evaluation.

- M2: Claude (Claude Sonnet 5.5) proposed the run plan, wrote the changes to `run_zero_shot.py` and `score_dev.py`, `export_error_analysis_m2.py`, the Kaggle notebook cells and the `run_all.sh` M2 lines, translated the instructions in `configs/prompts/v2_target.json`, made the 20-sentence judgement (`m2_sample_rated_llm.csv`), computed the summary tables and drafted M2's documents, README entries and paper section. M2 ran the experiments on Kaggle.

- M3: Sisyphus/OpenCode agent, model `opencode/hy4-flash-free`, drafted M3 code (`src/finetune.py`, `scripts/eval_m3.py`, `src/m3_shots.py`), run commands, docs, and the paper section. The M3 owner reviewed commands and numbers.

- M4: OpenCode agent, model `opencode/big-pickle`, drafted `src/filter_rerank.py`, `src/m4_prompt.py`, `src/m4_verify.py`, `src/m4_rank.py`, `scripts/score_diversity.py`, the config/`run_all.sh` integration and the README entries. The M4 owner reviews the code, runs the experiments and checks the numbers against `results/log.csv`.

## Contribution table
Experiments only. Each member also wrote the error analysis and paper section of their own component; these are not listed as contributions.

| Member | Code and experiments owned | Paper rows |
| --- | --- | --- |
| M1: Maryam Ibrahim | Own baselines: zero-shot Qwen2.5-7B (row 1, prompt variants v1 to v3) and the lexicon baseline (row c); idiom finder: prompted (v3, negative result) and a fine-tuned XLM-RoBERTa token tagger (span F1 75.3 on dev); hint ablation: no hint, predicted hint (row 3, 73.72) and gold hint (row 4, 90.48); organizers'-prompt control (row 1-org) | 0 (reported, not a contribution), 1, 1-org, c, 3, 4 |
| M2: Judy Elnaggar | Prompted generator: number of examples (0 to 5), predicted-expression hint, instruction language, retry, example seeds (dev 76.02, one seed) | 2, 2a, 2b, 3, 3a to 3d |
| M3: Mohamed Ghonien | Hint-conditioned LoRA/QLoRA fine-tuning (`src/finetune.py`, `scripts/eval_m3.py`, `src/m3_shots.py`), ablations (no-hint, fixed truncation, hint+retry, hint-trained, 1-shot) | 5 |
| M4: Asmaa Mahmoud | Candidate generation + finder-based filter, repair, LaBSE/fluency reranker and diversity-aware selection | 6, 7, 8 |

## Building the paper
The text of the paper lives in `paper/build_paper.js`. Both versions are generated from it:
```bash
node paper/make_tex.js       # writes paper/paper.tex (ACL template, no npm packages needed)
cd paper && pdflatex paper && bibtex paper && pdflatex paper && pdflatex paper   # writes paper/paper.pdf
node paper/build_paper.js    # optional Word copy, paper/paper.docx (needs the npm package "docx")
```
Instead of a local LaTeX install, the `paper/` folder can be uploaded to Overleaf (main file `paper.tex`). Figures: `python paper/figures/make_figures.py`.

## Repository layout
```
configs/    config.yaml, seeds.yaml, prompts/
data/       downloaded data and dev splits (not committed)
demo/       IdiomClear demo (M3), copied from the Hugging Face Space; see demo/README.md
notebooks/  exploration only
paper/      paper.tex (official ACL template: acl.sty, acl_natbib.bst, custom.bib) and paper.pdf; build steps below
proof/      registration screenshots; bonus/ holds the cloud design document (design_document.pdf), load test, failure test and raw data
results/    log.csv (every number in the paper), preds/
scripts/    get_data.py, inspect_data.py, check_data.py, make_dev_split.py, eval_official.sh
src/        common.py, data.py, metrics.py and each member's code
```
