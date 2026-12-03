# M3 design choices and their justification

M3 is the fine-tuned generator. Every score below is the official MWE-gated BERTScore on the M1 dev split
(315 sentences, macro average over 13 languages), taken from `results/log.csv`. The final system is the
hint-conditioned QLoRA run `m3_pooled_hint_s12_hint_retry` and `m3_pooled_hint_s22_hint_retry`, with the
predicted `xlmr_base` hint and the M2 retry rule.

## Data and training

| Choice | Why | Evidence |
|---|---|---|
| **Pool all 13 languages into one training set** | Per-language training data is small (about 53 to 120 sentences), so one pooled model lets languages share what an expression looks like and how it is rewritten. | 1286 train sentences in total. |
| **Condition each training row on the gold train idiom hint** | M1 showed that finding the expression is the bottleneck: the same model scores 44.63 without a hint, 73.72 with the predicted hint, and 90.48 with the gold hint. Training on "here is the expression, rewrite it" teaches the mapping instead of asking the model to guess the expression. | Hint-conditioned adapters reach 70.60, against 41.19 to 42.45 for the no-hint runs. |
| **Keep 861 rows, skip the 425 that exceed 256 tokens** | The 256-token budget is fixed by the QLoRA setup on a free T4. A longer row would cut the hint or the target, so those rows are dropped rather than silently truncated. | 861 rows trained, 425 of 1286 skipped at max-length 256. |
| **Qwen2.5-7B-Instruct, 4-bit NF4** | Same pinned model as M1 and M2. Keeping the base model fixed means the difference comes from fine-tuning and the hint, not from a new model. It fits a 16 GB T4 in 4-bit. | Same revision as the M1 and M2 runs. |
| **LoRA rank 16, alpha 32, dropout 0.05, on q/k/v/o** | Small adapter capacity suits 861 training rows. Only the adapters are trained, so the base model stays frozen and the run is cheap. | Adapters in `results/adapters/pooled_hint`. |
| **Learning rate 2e-4, batch 1, gradient accumulation 8, 1 epoch** | Effective batch 8 with a short schedule limits overfitting on a small multilingual set. The values were fixed in advance, not tuned on dev. | One epoch per seed. |
| **Greedy decoding** | Deterministic output, so a rerun with the same seed and data order reproduces the same text. The random part is the seed and the row order, not sampling. | Same decoding rule as M1 and M2. |
| **Seeds 12 and 22** | Two independent adapter runs give a first check that the score is not one lucky initialisation. | 70.73 and 70.47. |
| **About 15 minutes training and 20 minutes evaluation per seed** | Keeps one full run inside a free-GPU session. | Timings from the run log. |

In the final hint-trained configuration, seed 33 failed twice because of GPU contention and produced no adapter and
no score. The final M3 result therefore rests on two seeds, not three.

## Inference

| Choice | Why | Evidence |
|---|---|---|
| **Evaluation hint is the predicted `xlmr_base` expression, not the gold span** | The test data have no gold marking, so a real system must use the finder. This matches the M1 and M2 setting and keeps the comparison honest. | `results/spans/xlmr_base`. |
| **Retry when the output certainly scores 0** | Same rule as M2: ask once more when the answer is a copy or keeps all hinted words. It uses no gold labels and only costs a second generation on a certain failure. | Part of the final variant name, `hint_retry`. |
| **No extra few-shot example in the final system** | The 1-shot ablation scores 70.08, slightly below the 70.60 no-shot mean. A fine-tuned, hint-conditioned model already has the pattern from training, and one more example adds prompt length and a copying bias. | 70.08 with 1 shot, 70.60 without. |
| **Report each seed and the mean** | Two seeds are reported separately so the spread is visible. | 70.73 and 70.47, mean 70.60 ±0.18. |

## Results

| System (dev, 315 sentences, 13 languages) | Score |
|---|---|
| Organizers' baseline, re-scored on our dev split | about 70.35 |
| M1, predicted hint (no fine-tuning) | 73.72 |
| M2 best (1 shot, hint, retry, seed 4417) | 76.02 |
| M3 no-hint fine-tune, mean of seeds 11/22/33 | 41.19 |
| M3 fixed no-hint fine-tune, mean of seeds 11/22/33 | 42.45 |
| M3 old adapters + hint + retry, mean of seeds 11/22/33 | 67.01 |
| M3 hint-conditioned, 1-shot ablation, mean of seeds 12/22 | 70.08 |
| **M3 final, hint-conditioned, seeds 12 and 22** | **70.73 / 70.47, mean 70.60 ±0.18** |

The final M3 zero rate is 0.240 for seed 12 and 0.244 for seed 22. M3 is above the re-scored baseline at about
70.35, but below M1's hint run (73.72) and clearly below M2's best (76.02). Fine-tuning with the hint helped a
great deal over fine-tuning without it, but it did not beat prompting with the same hint.

## Limits

- **Literal `{lang}` placeholder.** The prompt template leaves `{lang}` in the text instead of the language name,
  so the model never receives the language code. This is a real defect in the current M3 prompt.
- **Gold train hint, predicted eval hint.** Training uses the gold training expression, while evaluation uses the
  finder's predicted expression. The model therefore meets cleaner hints during training than at test time.
- **No native or manual M3 evaluation.** All M3 numbers are automatic. No team member reads these languages and
  no native speaker checked the outputs. No LLM rating sample was produced for M3.
- **No test or leaderboard result yet.** The test set arrives in January 2027, and the dev setup was chosen during
  development, so the dev score is optimistic.
- **Below M2.** M3 does not beat the prompted system, and this document does not claim it does.
- **Two seeds.** The ±0.18 is the spread over two seeds, not a confidence interval. For the final configuration,
  seed 33 has no adapter and no score because of GPU contention.
- **425 skipped rows.** The 256-token limit removes about a third of the training data, which matters on an
  already small set.
