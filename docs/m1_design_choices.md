# M1 design choices and their justification

The team plan asks each member to keep a short written justification for every design choice. Every number
below is a row in `results/log.csv` (dev split, 315 sentences, 13 languages, macro average unless a language
is named).

## Data and evaluation

| Choice | Why | Evidence |
|---|---|---|
| **Dev split: 20% of each language's training data, at least 10 sentences, seed 4417** (`make_dev_split.py`) | No official dev set exists and the test set arrives in January 2027. A per-language split lets us report every language; one fixed seed gives every member the same sentences. | 1286 train / 315 dev sentences (13 to 30 per language). |
| **Report macro averages over languages** | Per-language dev sets are small: one sentence moves SV by about 8 points, FR by about 5. The macro average over 13 languages is far more stable. | `score_dev.py` prints the macro average. |
| **Official `evaluate.py` for every number** | The task is ranked with it (MWE-gated BERTScore); BLEU or our own checks would not be comparable. | All `auto_bertscore` rows. |
| **Gold cut to the predicted sentences** | `evaluate.py` reads a prediction for every gold sentence and crashes on partial runs (`KeyError: 'prediction'`). | Reproduced locally, fixed in `score_dev.py`. |
| **Zero rate = zeros / (evaluated + zeros)** | `evaluate.py`'s "evaluated elements" counts only the sentences that pass the gate; dividing by it overstated the zero rate. | Matches the official mask in 39/39 language × row checks. |
| **Organizers' baseline re-scored on our dev sentences (row 0)** | Their CSV scores do not match the current `evaluate.py` (4 of 19 FR dev sentences disagree), so the CSV mean (71.23) is not comparable with our numbers. | Row 0 re-scored: 70.53. |
| **Official schema check before scoring** | The plan's harness validates files, as Codabench does; a malformed file is never scored. | `score_dev.py` (json-spec, built-in fallback). |
| **Fallback when `evaluate.py` crashes** | It crashes when no sentence passes the gate (empty BERTScore input) or in its diversity part; the official formula still defines the score (0 when nothing passes). | Row c FA, JA (scores printed before the crash) and PL, SL (0). |

## Generator (rows 1, 3, 4)

| Choice | Why | Evidence |
|---|---|---|
| **Qwen2.5-7B-Instruct** (revision pinned in `configs/config.yaml`) | Open weights and run locally, as the organizers ask; multilingual and instruction-tuned; fits a free Kaggle T4 in 4-bit. Model comparison is M2's experiment. | Gemma 3 27B was tried: empty outputs on T4 (no bf16, fp16 overflow). |
| **4-bit NF4 (bitsandbytes), fp16 compute** | About 5 GB instead of about 15 GB, so it fits a 16 GB T4 with room for batches; T4 has no bf16. | Loads in about 35 s on Kaggle. |
| **Greedy decoding** | Deterministic, so results are reproducible and differences between variants come from the variant, not from sampling. Sampling several candidates is M4's part. | A full rerun reproduced all 179 logged values exactly. |
| **max 192 new tokens** | Dev sentences have a median of 14 words and at most 66, so one rewritten sentence always fits. | No truncated outputs observed. |
| **Prompt v2 for row 1** | v1 copied the sentence when the idiom looks literal; v2 says the expression may be nominal or adjectival and must have its words replaced. v3 (name the expression first) is worse because the model names the wrong words. | FR: v1 4.93, v2 53.39, v3 34.63. All languages: v2 44.63, v3 38.19. The prompts were compared on FR dev only (19 sentences), so the v2 choice carries a small selection effect. |
| **Organizers' prompt on our model (`--prompt org`, variant `9_zs_org_prompt`)** | Row 0 and row 1 differ in both the model (gpt-oss vs Qwen2.5-7B 4-bit) and the prompt. Running their exact system and user template (racai-ai/mwe_baseline, `templates/`) on our model changes only the model, so the gap can be attributed. Their prompt asks to remove multiword expressions in general and to preserve as many words as possible; no retry, shots or hint, as in their setup. | 36.57 (zero rate 0.59), below row 1 v2 (44.63, 0.50) and far below row 0 (70.53, 0.20): with the same prompt our model loses 34 points, so the gap to the baseline comes from the model, not the prompt. Their prompt only helps where v2 failed worst (KA 5.61 → 20.64, SV 34.65 → 48.91); the 7B model often reorders or trims other words and leaves the idiom (FR "familles nobles" kept). |
| **Hint = one line with the expression ("The multiword expression to replace is: …")** | Isolates the effect of knowing the expression: the rest of the prompt is identical to row 1. | Row 1 44.63, row 3 (predicted) 73.72, row 4 (gold) 90.48. |
| **Retry only when the answer certainly scores 0, judged with the official gate** | A retry costs a second generation; it should fire only on a certain failure. The check copies `has_mwe_been_deleted()` from `evaluate.py`. | Agrees with the official gate in 580/580 cases. |
| **Gold hint only on dev (row 4)** | It reads the gold span, so it is an upper bound, never a system. | `run_zero_shot.py` refuses `--hint gold` without gold spans. |

## Idiom finder

| Choice | Why | Evidence |
|---|---|---|
| **A trained token tagger instead of prompting** | Finding the expression is the bottleneck (row 1 vs row 4: 44.63 vs 90.48), and a prompted 7B model mostly names the wrong words. | Span F1: prompted zero-shot 31.7, prompted 3-shot 35.5, lexicon 21.2, tagger 75.25. |
| **XLM-RoBERTa base** (revision pinned) | Multilingual encoder covering all 13 languages and EN/IT; token classification fits span marking; base size trains in minutes on a T4. A larger model (`--model xlm-roberta-large`) is possible future work. | Trains in a few minutes on a Kaggle T4. |
| **One model for all 13 languages** | Per-language training data is tiny (53 to 120 sentences); pooling lets languages share what an expression looks like. | 1286 training sentences in one model. |
| **Labels from a character alignment of the tagged text onto the plain sentence** | The tagged text is tokenised differently (`de les` vs `des`), and at test time only the plain sentence exists. | 1579/1601 gold spans reproduced exactly (98.6%). |
| **Learning rate 3e-5, batch 16, 10 epochs, linear warm-up 10%** | Standard fine-tuning settings for base-size encoders; chosen in advance, not tuned on dev, so the dev scores stay unbiased (no early stopping either). | Training loss falls from 45.6 to 0.95 by epoch 10. |
| **Class weight 3 for expression subwords** | Expression subwords are a small minority of tokens; without a weight the tagger learns to predict "outside" everywhere. | — |
| **Threshold 0.5 and a one-expression fallback** | The task guarantees exactly one idiom per sentence, so the finder always returns at least the most likely word. | No empty predictions. |
| **Widen partly marked words to their letter run, but stop at apostrophes** | Matches the gate, which compares whole space-separated tokens: in "l'Académie" the expression word is "Académie". | 98.1% exact decoding from perfect labels; the 6 misses are Japanese tokenisation. |
| **Seeds 11, 22, 33** | Shows the result does not depend on one lucky initialisation. | Span F1 75.29, 75.05, 75.40: mean 75.25 ± 0.18. |

## Lexicon baseline (row c)

| Choice | Why | Evidence |
|---|---|---|
| **Built from the train split only** | Same rule as every system: dev sentences are never seen. | — |
| **Exact, elided-article and stem matches; at most 3 words between expression words; at least one content word (4+ letters)** | Idioms inflect and can be split by other words; the content-word rule stops matches on function words like "de". | Coverage 15% of dev sentences. |
| **Replace with the edit the minimal paraphrase made, otherwise delete a word** | The cheapest way to pass the gate while keeping the sentence close to the minimal reference. | Row c 14.14 (zero rate 0.85): memorising idioms is not enough when only 14% of dev expressions occur in training. |

## Error analysis

| Choice | Why | Evidence |
|---|---|---|
| **20 sentences, seeded, covering every language and every error category** | The plan asks for 15 to 20 examples grouped by type with per-language counts. | `results/error_analysis/m1_rating_sample.csv`. |
| **Automatic categories for all 315 sentences** | Shows where the remaining zeros come from without any rating. | 47 finder misses, 15 partial spans, 1 generator miss among 63 zeros. |
| **LLM-assisted rating, declared as such** | No team member reads these languages; the ratings are reported as an LLM judgement, never as a manual evaluation. | 4/20 keep the idiom's meaning; 10 of 14 gate passes lose it. |
