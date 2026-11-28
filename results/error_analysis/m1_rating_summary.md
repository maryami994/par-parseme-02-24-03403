# M1 judged quality check of row 3 (20 dev sentences)

**Rater: an LLM, not a native speaker (model named in the README, section AI-assistant use).** None of the team reads these 13 languages, so this is an
LLM-assisted judgement on the organizers' manual scale, **not** a manual evaluation, and it must be reported as such.
Confidence per sentence is in `m1_rating_sample_llm.csv` (high: FR, PL, PT, RO, SV, UK and most EL; medium: HE, FA,
JA, LV, SL; low: KA). Sample: 20 sentences drawn with seed 4417 so that every language and every error category appears
(`scripts/export_error_analysis.py`).

Scale (as in the organizers' manual score): 0 if the idiom was not removed; otherwise I (idiom sense), S (sense of the
rest of the sentence) and G (grammaticality), each 0 to 3; score = (2I + S + G) / 12 x 100.

| Measure | Value |
|---|---|
| Passes the automatic gate | 14 / 20 |
| Idiom meaning kept (I >= 2) | **4 / 20** (FR, JA, PL, RO) |
| Passed the gate but lost the idiom's meaning (I <= 1) | **10 / 14** |
| Mean judged score (0 to 100) | **30.4** |
| Automatic MWE-gated BERTScore of row 3 on all dev (for contrast) | 73.72 |

Error types (one per sentence):
- idiom kept: 7 (finder chose other words 5, generator kept the idiom 1, gate false positive 1)
- meaning shift or loss: 5 ("nursing home" -> "homeless", "sow discord" -> "emphasise its position", deletion of "death")
- garbled output: 3 (non-words, duplicated phrases, introduced typos; LV, SL, KA)
- same idiom kept in another form: 2 ("essayer sa chance" for "tenter sa chance"; an inflected Georgian form)
- good paraphrase: 3 (RO "punct de vedere" -> "perspectivă", JA, PL)

Findings for the paper:
1. **The automatic score overrates row 3.** Passing the gate needs only one changed word, and BERTScore barely
   penalises a wrong synonym, so a sentence can score high while losing the idiom's meaning (10 of 14 gate passes here).
2. **The gate has loopholes:** an inflected form of the same idiom passes (KA), and so does a token that only lost its
   punctuation ("cheio." -> "cheio de líquido.", PT), although the idiom is still there.
3. **Finder errors explain most remaining zeros**, as in the full counts (`m1_error_counts.md`: 47 finder misses,
   15 partial spans, 1 generator miss out of 63 zeros).
4. **The 7B generator is the quality bottleneck once the expression is known:** wrong-language or non-words and
   meaning shifts, worst in the lower-resource languages (KA, LV, SL). This motivates M2's stronger model and few-shot
   prompting and M4's meaning-based selection.
