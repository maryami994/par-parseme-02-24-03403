# M3 slide draft (8 slides, about 6 minutes)

Dev split, 315 sentences, 13 languages, macro MWE-gated BERTScore unless stated otherwise.

## Slide 1. Title and question (about 30 seconds)

**Title:** Does fine-tuning help when finding the idiom is the hard part?

**On the slide:**
- M3: a hint-conditioned QLoRA adapter on Qwen2.5-7B-Instruct
- Final score: 70.73 and 70.47, mean 70.60 ±0.18
- Short answer: it helps a lot over no-hint fine-tuning, but it does not beat the prompted M2 system

**Speaker notes:** M1 showed that the bottleneck is knowing which words are the idiom. M3 asks whether supervised
fine-tuning can learn that. I trained two adapters on the 13-language dev-by-language training split and tested
them on the same 315 dev sentences everyone else uses.

## Slide 2. Setup (about 45 seconds)

**Title:** Hint-conditioned QLoRA

**On the slide:**
- Base: Qwen2.5-7B-Instruct, 4-bit NF4 (same model as M1 and M2)
- LoRA r16, alpha 32, dropout 0.05, on q/k/v/o
- lr 2e-4, batch 1, accumulation 8, max-length 256, 1 epoch
- Train hint: gold training expression. Eval hint: predicted `xlmr_base` expression
- Retry when the answer certainly scores 0

**Speaker notes:** The only real change from a plain fine-tune is the hint in the input: the row says which
expression to replace. I kept the same base model as M1 and M2 so the comparison is fair. The retry rule is the
same one M2 used, and it never reads gold labels.

## Slide 3. Data and cost (about 45 seconds)

**Title:** A small training set, a short schedule

**On the slide:**
- 1286 training sentences, 13 languages
- 861 rows kept with the gold train hint
- 425 rows skipped at the 256-token limit
- About 15 minutes training and 20 minutes evaluation per seed on a T4
- Seeds 12 and 22 finished for the final configuration. Its seed 33 run failed twice due to GPU contention, so it has no adapter and no score

**Speaker notes:** The 256-token limit is a real cost: about a third of the rows are dropped. The remaining set is
still small, so I used one epoch and a small adapter. Two seeds finished; the third did not, and I report that
rather than hiding it.

## Slide 4. Results (about 60 seconds)

**Title:** 70.60 on dev, above the baseline but below M2

**On the slide:**

| System (dev, 13 languages) | Score |
|---|---|
| Organizers' baseline, re-scored | about 70.35 |
| M1, predicted hint | 73.72 |
| M2 best (1 shot, hint, retry) | 76.02 |
| M3 no-hint fine-tune (mean of 3 seeds) | 41.19 |
| M3 final, hint-conditioned (seeds 12/22) | 70.73 / 70.47, mean 70.60 ±0.18 |

**Speaker notes:** The honest headline is that M3 does not beat M2. It does beat the re-scored baseline by a small
margin, and it is close to M1's hint run, but M2 is still ahead. The zero rate is 0.240 and 0.244, so about one
sentence in four still fails the gate.

## Slide 5. What moved the score (about 45 seconds)

**Title:** The hint, not the fine-tuning alone

**On the slide:**
- No-hint fine-tune: 41.19 (original), 42.45 (fixed data)
- Old adapters + hint + retry: 67.01
- New hint-trained adapters: 70.60
- 1-shot ablation: 70.08, no better than the shorter prompt

**Speaker notes:** Fine-tuning without the hint did almost nothing. Adding the hint at inference lifted the old
adapters to 67, and retraining with the hint in the input lifted the final system to 70.6. One extra example did
not help, so the final system keeps the shorter prompt.

## Slide 6. Error analysis (about 60 seconds)

**Title:** Where the remaining zeros come from

**On the slide:**
- Seed 12: 76 of 315 zeros, 19 exact copies. Seed 22: 77 of 315 zeros, 12 exact copies
- Highest zero rates: KA 0.350, HE 0.357, FA 0.325, SV 0.308, FR 0.316
- Lowest: UK 0.018, PL 0.067, EL 0.155
- Five observed patterns: exact copy, wrong-word hint, partial hint, script mixing, cut-off output

**Speaker notes:** The automatic analysis counts zeros and exact copies across all 315 sentences. On top of that I
inspected prediction files for representative examples and did not add counts without a validated classifier. The
clearest failures are when the finder points at the wrong words and the true idiom survives, and when only part of a
multiword expression is hinted, so the gate passes but the meaning breaks.

## Slide 7. Limits (about 45 seconds)

**Title:** What I am not claiming

**On the slide:**
- No native or manual M3 evaluation, and no LLM rating sample for M3
- Literal `{lang}` placeholder in the prompt template
- Gold train hint versus predicted eval hint mismatch
- No test or leaderboard result yet
- 425 of 1286 training rows skipped at 256 tokens
- Only two seeds finished for the final configuration

**Speaker notes:** The automatic metric does not measure meaning, so a gate pass can still be a bad paraphrase.
Two seeds are not enough for a confidence interval. The train and eval hints are not the same kind, which is a real
weakness of this setup.

## Slide 8. Takeaway and M4 (about 45 seconds)

**Title:** Fine-tuning is not the missing piece yet

**On the slide:**
- M3 shows that the hint is still the main lever, not extra training
- M4: candidate generation plus a verifier and selection on the finder span
- Train with predicted or noisy hints, fix `{lang}`, run more seeds
- Keep M2 as the baseline until a fine-tuned system wins on held-out data

**Speaker notes:** The negative result is useful: fine-tuning a 7B model on this small set does not beat a good
prompt. M4 should spend its effort on selection and meaning, not just more training. Until then, M2 remains the
system to beat.
