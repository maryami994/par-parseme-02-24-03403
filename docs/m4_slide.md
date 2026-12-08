# M4 slide draft (8 slides, about 6 minutes)

Dev split, 315 sentences, 13 languages, macro MWE-gated BERTScore unless stated otherwise.
M4 numbers are placeholders until the full Kaggle run finishes; M2's 76.02 is the reference to beat.

## Slide 1. Title and question (about 30 seconds)

**Title:** Can selection beat a single greedy output?

**On the slide:**
- M4: verify, repair, rerank and diversify candidates from M2's generator
- One pool of 8 candidates per sentence; rows 6–8 are cumulative selection policies
- No training, no new prompt, no gold expression at test time

**Speaker notes:** M1 found the idiom finder is the bottleneck; M2 got the best score with a 1-shot hint plus retry; M3 did not beat M2. M4 asks a different question: if the generator already has the right answer among several samples, can a verifier and reranker find it more often than greedy decoding?

## Slide 2. Fixed base and candidate pool (about 45 seconds)

**Title:** Keep M2 fixed, sample eight answers

**On the slide:**
- Qwen2.5-7B-Instruct, pinned revision `a09a3545…`, 4-bit NF4
- Prompt v2, 1 train example with its expression hint, predicted `xlmr_base` finder hint, M2 retry text
- 1 greedy output + 7 sampled (temperature 0.8, top-p 0.95), max 192 new tokens
- Cached at `results/preds/_m4_pool_s<seed>/<LANG>/candidates.json`

**Speaker notes:** The pool is generated once per seed. Rows 6, 7 and 8 read the same file, so any score difference is a selection effect, not a different prompt or a bigger generation budget. The greedy candidate is M2's own output, so it is always in the pool.

## Slide 3. The verifier (about 45 seconds)

**Title:** Only keep answers that pass the gate and the guards

**On the slide:**
- Gate: a deleted or replaced source token equals a token of the finder's expression
- Guards: not a copy, correct script, plausible length, no loops, no answer-format artefacts
- Elimination score: 1 minus character-3gram survival of the expression
- `gate=None` when the finder expression is not in the source — the candidate is rejected

**Speaker notes:** The gate mirrors the official MWE-deletion test and M2's `kept()` function. It uses only the predicted finder expression. Extra guards remove the failure modes seen in M2: wrong-language outputs, truncation and repeated text. If the finder is wrong, we would rather reject the candidate than pretend we verified it.

## Slide 4. Rows 6 and 7: filter, then repair (about 60 seconds)

**Title:** Two ways to rescue a zero-scored sentence

**On the slide:**
- Row 6 (filter): among valid candidates, pick the one with the highest elimination score; no repair
- Row 7 (repair): if no candidate is valid, add one M2-style retry (1 greedy + 3 sampled)
- If still nothing passes, fall back to the highest-elimination candidate so every sentence gets a prediction
- Diagnostics: `m4_hint_known`, `m4_valid_rate`, `m4_fallback_rate`, `m4_repair_success`

**Speaker notes:** The filter is a best-of-N policy; it does not rewrite anything itself. Repair is the only step that spends extra generation budget, and it is triggered only when the pool has no valid answer. The diagnostics matter: a low valid rate usually means the finder named the wrong words, not that the generator failed.

## Slide 5. Row 8: rerank and diversify (about 60 seconds)

**Title:** Meaning, fluency and variety in one score

**On the slide:**
- Quality = `0.6 * LaBSE cosine(source, candidate) + 0.2 * elimination + 0.2 * fluency`
- LaBSE pinned at revision `836121a…`, 256-token truncation
- Fluency = mean token probability under the same Qwen model
- MMR penalty 0.15 against changed tokens already selected in the language

**Speaker notes:** LaBSE handles the 13 languages with one encoder. Fluency is a proxy for grammar, not a meaning check. The MMR term uses the same changed-token idea as the official diversity metric, so we discourage choosing the same replacement wording again and again. This is still selection: no weights are updated.

## Slide 6. Results (about 60 seconds)

**Title:** Three cumulative rows against M2

**On the slide:**

| System (dev, 13 languages) | Score | Zero rate | Diversity entropy |
|---|---|---|---|
| M2 best, 1 shot + hint + retry | 76.02 | 0.177 | -- |
| Row 6, M4 filter | 75.63 $\pm$ 0.65 | 0.181 | 3.720 |
| Row 7, M4 filter + repair | 76.04 $\pm$ 0.56 | 0.177 | 3.722 |
| Row 8, M4 reranker + diversity | 75.47 $\pm$ 0.38 | 0.189 | 3.704 |

**Speaker notes:** M4 rows are means over seeds 11/22/33; M2 is one seed. Row 6 is 0.39 below M2. Adding repair gives 76.04, only 0.02 above M2 and within noise, so we do not claim a win. The reranker drops the score to 75.47 and raises the zero rate. Diversity entropy stays near 3.72, close to the minimal reference (3.82) and below the creative reference (4.30) measured for seed 11. No test or leaderboard numbers.

## Slide 7. Error analysis and evaluator fix (about 60 seconds)

**Title:** The finder, not the selector, can be the bottleneck

**On the slide:**
- The verifier can only check the finder's expression; a wrong hint can delete the wrong words
- Seed 11: valid rate 95.5% (filter), 97.2% (repair/rerank), 2.8% fallback after repair
- Compare `m4_valid_rate` with the official `zero_rate` per language; JA still has 0.28 zero rate
- JA can fail every gate; official evaluator then crashes before printing (empty BERTScore input)
- `scripts/patch_evaluator.py` turns the two crash cases into official `0.00` and zero diversity
- The dry smoke test's zero diversity is expected: deleting words creates no changed tokens

**Speaker notes:** A passing M4 gate is not a guarantee that the real idiom is gone. The patch does not change the score on non-empty inputs; it only handles cases where the official script crashes. The diversity zeros seen in the dry run are a property of the metric and the fake generator, not a result.

## Slide 8. Limits, demo and takeaway (about 45 seconds)

**Title:** What M4 does and does not claim

**On the slide:**
- No training; generation is inference only
- LaBSE truncates at 256 tokens; fluency is a proxy
- Diversity counts only inserted/replaced tokens; dev has 13–30 sentences per language
- Seeds 22/33 logged fewer diagnostics; reference diversity is from seed 11 only
- EN/IT absent from dev; no test or leaderboard result
- Demo: `--show-prompt`, `selection.json`, `diversity.json`

**Speaker notes:** For the demo, run `python src/filter_rerank.py --show-prompt --seed 11 --langs FR --limit 1` to show the M2 prompt, then open `results/preds/m4_rerank_s11/FR/selection.json` to show gate decisions and the chosen candidate, and `diversity.json` to compare system entropy with the minimal and creative references. Takeaway: M4 tests whether better selection can recover correct paraphrases that greedy decoding misses, with the finder as the main risk.
