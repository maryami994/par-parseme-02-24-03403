# M3 error analysis: automatic counts (dev, 315 sentences)

System: `m3_pooled_hint_s12_hint_retry` and `m3_pooled_hint_s22_hint_retry` (the final M3). Gate: the official
MWE-deletion test (Japanese approximate), the same gate used in M1 and M2. A sentence scores 0 when no word of the
expression was removed or changed. Counts come from each language's `results.txt` and from a comparison of
`test.system.json` against `raw_text` in `gold_cut.json`. No native or manual rating was done for M3, and no LLM
rating sample was produced. The five categories below are illustrative examples chosen from the prediction files,
not counts from a validated classifier.

## Overall counts

| Run | Evaluated | Zeros | Zero rate | Exact copies | Copy rate | Dev score |
|---|---|---|---|---|---|---|
| Seed 12 | 315 | 76 | 0.240 | 19 | 0.060 | 70.73 |
| Seed 22 | 315 | 77 | 0.244 | 12 | 0.038 | 70.47 |

An exact copy is a prediction whose normalised text equals the input `raw_text`. Every exact copy is also a zero,
because a copy deletes no idiom word.

## Zeros per language

| Seed | FR | KA | EL | HE | JA | LV | FA | PL | PT | RO | SL | SV | UK | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12 | 6 | 11 | 4 | 9 | 7 | 6 | 6 | 1 | 8 | 7 | 7 | 4 | 0 | 76 |
| 22 | 6 | 10 | 5 | 11 | 7 | 5 | 7 | 1 | 8 | 8 | 4 | 4 | 1 | 77 |
| Mean zero rate | 0.316 | 0.350 | 0.155 | 0.357 | 0.280 | 0.196 | 0.325 | 0.067 | 0.276 | 0.278 | 0.220 | 0.308 | 0.018 | 0.241 |

Per-language dev sizes are FR 19, KA 30, EL 29, HE 28, JA 25, LV 28, FA 20, PL 15, PT 29, RO 27, SL 25, SV 13, UK 27.
The per-language rate is the mean of the two seeds' rates, so a single sentence in Swedish moves the SV rate by
about 7.7 points.

## Exact copies per language

| Seed | FR | KA | EL | HE | JA | LV | FA | PL | PT | RO | SL | SV | UK | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12 | 1 | 4 | 0 | 1 | 0 | 1 | 2 | 0 | 3 | 1 | 5 | 1 | 0 | 19 |
| 22 | 1 | 2 | 0 | 2 | 0 | 0 | 2 | 0 | 1 | 0 | 2 | 1 | 1 | 12 |

## Where zeros concentrate

- Highest zero rates: KA 0.350, HE 0.357, FA 0.325, SV 0.308, FR 0.316.
- Middle: JA 0.280, RO 0.278, PT 0.276, SL 0.220, LV 0.196.
- Lowest zero rates: UK 0.018, PL 0.067, EL 0.155.
- UK is the strongest language in both seeds (0 and 1 zeros). KA and HE are the weakest. KA contributes 6 of the
  31 exact copies across the two seeds.

## Five representative error categories

| Category | What happens | Examples | Effect on the score |
|---|---|---|---|
| 1. Exact copy | The model returns the input unchanged, so the idiom survives. | FR 4401, KA 2359, KA 2304, SV 3248 | Certain zero |
| 2. Wrong-word hint | The finder names a word outside the gold expression or a different part of the sentence, the model edits that word, and the true idiom stays. | FR 4377, FR 4393, EL 3897, HE 3599 | Zero or near zero |
| 3. Partial hint | The hint covers only one word of a multiword expression, so a word is changed and the gate passes while the idiom sense breaks. | FR 4335, FR 4399, EL 3812 | Gate pass, meaning lost |
| 4. Script or language bleed | The output switches to another language or writing system, or embeds foreign words. | HE 3525, HE 3612 | Zero or unusable output |
| 5. Degenerate or cut-off output | The generation stops mid-word after continuing past the input, consistent with the generation-length limit. | KA 2428, KA 2364 | Malformed tail, unreliable score |

### 1. Exact copy

- **FR 4401 (AdjID, gold `d' origine`, hint `d`)**: the prediction is identical to the input. The hint was a single
  letter and the model changed nothing.
- **KA 2359 (VID, gold `ხელს უწყობენ` "support", hint the same phrase)**: the prediction is identical to the input.
- **KA 2304 (VID, gold `პასუხი მიიღო` "received an answer", hint `პასუხი`)**: the prediction is identical to the
  input, so the hinted word is also kept.

This category is fully counted above: 19 of 315 for seed 12 and 12 of 315 for seed 22.

### 2. Wrong-word hint

- **FR 4377 (NID)**: the gold expression is `étudiants universitaires scientifiques` ("university science
  students"), but the finder hints `fédérative`. The output drops `fédérative` and keeps the whole gold expression,
  so the gate fails.
- **FR 4393 (VID)**: the gold expression is `remporte` ("wins"), but the hint is `record personnel`. The output
  keeps `remporte` and rewrites `record personnel` as `meilleur temps`, which leaves the idiom in place.
- **EL 3897 (NID)**: the gold expression is `δεύτερο βιολί` ("second violin", the idiom for a subordinate role),
  but the hint is `υψηλή` ("high"). The output changes `υψηλή` to `μεγάλη` ("big") and keeps `δεύτερο βιολί`.
- **HE 3599 (NID)**: the gold expression is `ועדת החקירה` ("the investigative committee"), but the hint is
  `דרך ... כמשחק ילדים` ("way ... like child's play"). The output edits the hinted phrase to `כמשחקים קטנים`
  ("like small games") and leaves the gold expression untouched.

The pattern is consistent with the M1 and M2 finding that a finder mistake is the main source of zeros. The model
does what the hint says, but the hint points at the wrong words.

### 3. Partial hint

- **FR 4335 (NID)**: the gold expression is `animation touristique` ("tourist activity"), but the hint is only
  `touristique`. The output is `animation commerciale` ("commercial activity"). The gate passes because
  `touristique` was changed, but the meaning moves from tourism to commerce.
- **FR 4399 (NID)**: the gold expression is `gouvernements conservateurs` ("conservative governments"), but the
  hint is only `conservateurs`. The output is `gouvernements libéraux` ("liberal governments"). The gate passes
  and the political meaning reverses.
- **EL 3812 (VID)**: the gold expression is `Ψάχνεις άδεια και βρίσκεις γεμάτα` (roughly "you look for empty and
  find full"), but the hint is only `Ψάχνεις άδεια`. The output is `Αναζητάς και βρίσκεις γεμάτα`, which drops
  `άδεια` and keeps `βρίσκεις γεμάτα`. The gate passes while the idiom is broken.

This is the most dangerous category for the automatic score, because a high BERTScore and a gate pass hide a clear
meaning error.

### 4. Script or language bleed

- **HE 3525 (NID)**: a Hebrew input returns a Chinese sentence (`ה有意思的 中心 在特朗普的政策中就是试图摧毁。`).
  The output is short and unusable.
- **HE 3612 (VID)**: a Hebrew input returns Hebrew with an English fragment embedded (`אבל אם י-playing, הם
  מסכנים את 1 בספטמבר.`).

A heuristic script check on seed 12 flags 2 of 315 outputs for this pattern. The check is not a classifier, so this
is a lower bound on language mixing, not a full count.

### 5. Degenerate or cut-off output

- **KA 2428 (NID)**: the output continues past the input and stops mid-word at `ლეონო`, consistent with hitting the
  generation limit in the middle of a name.
- **KA 2364 (NID)**: the output stops mid-word at a single `ა`.

A length check on seed 12 flags these two Georgian outputs as short or cut. The flag is heuristic: both inputs are
long, and the outputs end mid-word, which is the observable symptom. It is not a token-level proof of the cause.

## What the counts do not show

- Only zeros and exact copies are counted automatically. Categories 2 to 5 are illustrated, not counted by a
  validated classifier.
- No manual or native M3 evaluation was performed, and no LLM rating sample was created for M3.
- The metric does not measure meaning. A gate pass can still be wrong, as FR 4335, FR 4399 and EL 3812 show.
- Only two seeds have adapters and scores for the final configuration. Its seed 33 run failed twice due to GPU
  contention and has no adapter and no score, so no seed-33 error counts exist for the final system.
- Per-language dev sets have 13 to 30 sentences, so the per-language rates are noisy. The macro average is more
  stable than any single language.
- The 425 training rows skipped at max-length 256 are a training limitation, not part of this dev error count.
