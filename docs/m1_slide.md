# M1 slide draft (one slide, about 60 to 75 seconds)

**Title:** Finding the idiom is the bottleneck

**Table (dev, 315 sentences, 13 languages, macro MWE-gated BERTScore):**

| System | Score |
|---|---|
| Organizers' baseline (gpt-oss), re-scored | 70.53 |
| Lexicon of training idioms (no model) | 14.14 |
| Qwen2.5-7B, zero-shot, no hint | 44.63 |
| **+ expression from our idiom finder** | **73.72** |
| + gold expression (upper bound) | 90.48 |

**Three points:**
- A trained XLM-R tagger finds the idiom far better than prompting or a lexicon: span F1 75.3 vs 35.5 vs 21.2.
- With it, a 7B model beats the much larger organizers' baseline; Georgian rises from 5.6 to 68.0.
- Caveat: the automatic score overrates one-word swaps; only 4 of 20 checked outputs kept the idiom's meaning.

**Speaker notes:**
My part was the data, the baselines and the idiom finder. A small open model asked to paraphrase idioms
fails mostly because it does not know which words are the idiom: given the gold expression, the same model
jumps from 44.6 to 90.5. So I trained a multilingual token tagger on the training spans. It finds the
expression with a span F1 of 75, against 35 for prompting and 21 for a list of known idioms, and with its
predictions the 7B model beats the organizers' baseline. The remaining problem is meaning: the automatic
metric rewards one-word swaps that change the meaning, which is where M2's stronger generator and M4's
selection come in.
