# M2 error analysis: 20 sentences of `m2_fs1_hint_retry`

LLM-assisted judgement, not a manual evaluation: no team member reads these languages and no native speaker checked it.
The sample has one random sentence per language plus 7 from automatically flagged outputs, so it shows more
errors than a random sample would. Full rows: `m2_sample_rated_llm.csv`.

| Type | Count | Sentences (row in the CSV) |
|---|---|---|
| ok | 4 | 7 (JA), 13 (PL), 16 (RO), 20 (UK) |
| wrong idiom found | 8 | 1 (EL), 4 (HE), 6 (HE), 10 (LV), 11 (LV), 15 (PT), 17 (RO), 19 (SV) |
| meaning lost | 5 | 2 (FA), 8 (KA), 9 (KA), 14 (PT), 18 (SL) |
| idiom left in | 1 | 3 (FR) |
| unnatural | 1 | 12 (LV) |
| wrong language | 1 | 5 (HE) |

## Examples

- Row 1, EL, wrong idiom found: finder took another word; the expression stays and the new words are ungrammatical.
- Row 5, HE, wrong language: output turns into Chinese and Latin-script explanation text.
- Row 8, KA, meaning lost: output is cut off at the token limit.
- Row 12, LV, unnatural: expression replaced but the sentence is no longer grammatical.
- Row 18, SL, meaning lost: the sentence no longer says that few people liked it.

## What the automatic counts add (all 315 sentences, `m2_error_counts.md`)

- 55 outputs score 0. In 44 the finder found no word of the expression, in 11 only part of it. None of the zeros
  has an exactly found expression.
- 9 outputs mix in a writing system that the input does not use (5 of them Hebrew).
- 1 Georgian output is cut off at the 192 new-token limit; 2 outputs are unchanged copies.
