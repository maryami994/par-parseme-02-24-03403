# M4 design choices and their justification

M4 is the selection stage, not a new generator or finder. Every score below is the official MWE-gated
BERTScore on the M1 dev split (315 sentences, macro average over 13 languages), taken from
`results/log.csv`. The three rows are cumulative: filter, filter + repair, and filter + repair +
reranker with diversity.

## Fixed base

| Choice | Why | Evidence |
|---|---|---|
| **Keep M2's exact v2 prompt: 1 train example, predicted finder hint, M2 retry text** | M2 is the best system at 76.02. Keeping it fixed means a score change is caused by selection, not by a new prompt. | `src/m4_prompt.py` reproduces `m2_fs1_hint_retry`; prompt parity checked with `--show-prompt`. |
| **Use the predicted `xlmr_base` expression, never the gold span** | Blind test data have no gold marking. A verifier that reads gold would leak the answer. | `hint` comes from `results/spans/xlmr_base/<LANG>/expressions.json`; gold is used only in `score_dev.py`. |
| **Qwen2.5-7B-Instruct, pinned revision, 4-bit NF4, 192 new tokens** | Same model as M1/M2/M3, so the comparison isolates selection. 4-bit fits an 8 GB GPU. | `configs/config.yaml`. |
| **No training** | M4 tests whether better use of many samples beats one greedy sample. Training belongs to M3. | `src/filter_rerank.py` only calls `model.generate()`. |

## Candidate pool

| Choice | Why | Evidence |
|---|---|---|
| **8 candidates = 1 greedy + 7 sampled (temperature 0.8, top-p 0.95)** | The greedy candidate is M2's own output, so M2 is always in the pool. Sampling adds alternatives to choose from. | Commands in README rows 6–8; `m4_mean_candidates` is about 5.1 after deduplication. |
| **Generate the pool once per seed and cache it** | Rows 6–8 differ only in selection. Generating three times would waste GPU time and break the controlled comparison. | `results/preds/_m4_pool_s<seed>/<LANG>/candidates.json` with a settings fingerprint. |
| **Deduplicate candidates by whitespace-normalised text** | Identical answers give the verifier and reranker no new information. | About 5.1 unique candidates remain from 8 generated. |
| **Seeds 11, 22, 33** | Multiple seeds show whether a 0.4-point gain is real or noise. | Scores: filter 76.29/74.99/75.60, repair 76.56/75.45/76.11, rerank 75.84/75.08/75.48. |

## Verification and repair

| Choice | Why | Evidence |
|---|---|---|
| **Gate mirrors the official MWE-deletion test** | It uses the same token-diff idea as `evaluate.py` and M2's `kept()`, so an accepted candidate is likely to pass the official gate. | `src/m4_verify.py`; gate uses only the finder's expression. |
| **Mark the gate unknown when the expression is not in the source** | A missing finder hint cannot be verified. Rejecting it is safer than silently accepting a random edit. | `gate=None` makes the candidate invalid; `m4_hint_known` is 0.983 at seed 11. |
| **Extra guards: copy, script, length, repetition, answer artefacts** | These are failure modes observed in M2 outputs, especially wrong-language text and truncation. | Guards are logged per candidate in `candidates.json`. |
| **Elimination score from character 3-grams** | It tolerates inflection and languages without spaces, including Japanese. Short spans use substring containment. | Mean elimination 0.883–0.896 at seed 11. |
| **Repair only when nothing passes** | It spends extra generation budget only on a certain failure, and reuses M2's retry wording. | Repair runs on 2.2% of sentences and succeeds in 42.3% of attempts at seed 11. |
| **Fallback to best elimination when everything fails** | Every dev sentence still gets a prediction, as the official format requires. | Fallback 0.028 at seed 11, 0.031–0.036 at seeds 22/33. |

## Reranking and diversity

| Choice | Why | Evidence |
|---|---|---|
| **Quality = 0.6 LaBSE + 0.2 elimination + 0.2 fluency** | LaBSE gives multilingual meaning similarity, elimination rewards removing the expression, and fluency penalises broken text. The weights are explicit defaults, not tuned on test. | `configs/config.yaml`; seed-11 mean LaBSE cosine 0.960, fluency 0.067. |
| **LaBSE pinned at revision `836121a…`, max 256 tokens** | Reproducibility; LaBSE truncates long inputs, which is documented as a limitation. | `configs/config.yaml`. |
| **MMR penalty 0.15 over changed tokens** | The official diversity metric counts changed tokens; penalising reused ones should reduce repeated replacement wording. | Seed-11 mean penalty 0.005; entropy stays near 3.72 in all three rows. |
| **Diversity measured with the official definition** | Entropy/variety/balance of changed tokens must be comparable to the minimal and creative references. | `scripts/score_diversity.py`; seed-11 references 3.817 and 4.300. |

## Logging and evaluator handling

| Choice | Why | Evidence |
|---|---|---|
| **Log `m4_*` diagnostics with `log_result`** | A score alone cannot distinguish a good selector from a lucky finder. | `m4_valid_rate`, `m4_fallback_rate`, `m4_repair_success`, etc. in `results/log.csv`. |
| **Patch only the two evaluator crash paths** | The official script crashes on an empty BERTScore input and on an empty diversity graph. The official formula gives zero in both cases. | `scripts/patch_evaluator.py`; non-empty performance computation is unchanged. |
| **Merge the Kaggle log into one file without rewriting M3 rows** | The downloaded log reformatted five M3 `train_rows` values; preserving the tracked rows avoids changing another member's data. | `results/log.csv` has 2,757 rows and no duplicates. |

## Limits of these choices

- Row 7's 76.04 is 0.02 above M2's one-seed 76.02, with a 0.56 seed standard deviation, so it is not a claim of beating M2.
- Row 8 lowers the mean to 75.47 and raises the zero rate; the chosen weights did not help overall.
- Seeds 22/33 were logged from an earlier code snapshot and lack the full diagnostics and reference diversity.
- There is no native-speaker evaluation, no test/leaderboard result, and no measured Kaggle runtime.
