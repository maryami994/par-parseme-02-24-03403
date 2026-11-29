# M2 design choices and their justification

Every score is in `results/log.csv` (dev split, 315 sentences, macro average over 13 languages).

| Choice | Why | Evidence |
|---|---|---|
| **Qwen2.5-7B-Instruct, 4-bit** (same pinned revision as M1) | Open, multilingual, instruction-tuned, fits a free Kaggle T4. Keeping M1's model means that differences between runs come from the prompt. No other model was compared by M2. | Rows 1 to 3 share the model. |
| **Prompt v2 as the base prompt** (M1's) | It states the rule "do not reuse the words of the expression"; M2 changes one thing at a time on top of it. | M1's prompt comparison. |
| **Shots: 0, 1, 3, 5** without hint | Test whether solved examples help. They hurt: more examples, lower score. | 44.63 / 40.45 / 36.69 / 31.71 |
| **Examples from the train split of the same language** | Dev sentences are never shown to the model; the script asserts it. | `run_zero_shot.py`, `pick_shots`. |
| **Predicted hint from M1's finder** | The test data have no idiom marking, so a gold hint cannot be used in a real system. | 0 shots: 44.63 to 70.29; 1 shot: 40.45 to 73.41. |
| **Instruction in English** | The translated instruction scored lower. The translations were not checked by native speakers, so translation quality may be part of the gap. | 73.41 vs 66.50 |
| **1 shot rather than 3** | The two are not clearly different over three example seeds; 1 shot has the shorter prompt. | 71.84 +/- 0.13 vs 71.47 +/- 1.09 |
| **Retry in the final M2 system** | Asks once more when the answer certainly scores 0 (copy, or hinted words all kept). Uses no gold information. | 73.41 to 76.02 |
| **Greedy decoding, max 192 new tokens** (as M1) | Reproducible. One long Georgian sentence is cut off at the limit. | `m2_error_counts.md` |
| **Seeds 11, 22, 33 choose the examples** | With greedy decoding the example choice is the random part. The logged runs without a seed option use the split seed 4417. | Seed column of `log.csv`. |

## Limits

- The setup was chosen on the dev split, so its dev score is optimistic.
- With seed 4417 the 1-shot hint run scores 73.41, above all three other seeds (71.72 to 71.98). The retry run
  (76.02) was run with seed 4417 only.
- Each language has 13 to 30 dev sentences.
- EN and IT have no training data and were not run. They would need 0 shots; there is no translated instruction for them.
- The automatic score does not show whether the meaning is kept (see `results/error_analysis/m2_error_summary.md`).
