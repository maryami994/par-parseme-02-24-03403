# M1 discussion preparation: likely questions and answers

For the individual discussion (6 points). Read the answer, then say it in your own words; every number is in
`results/log.csv` and every choice is justified in `docs/m1_design_choices.md`.

## My part

**1. What did you do in the project?**
I own the data, the baselines and the idiom finder (plan rows 0, 1, 3, 4 and c). I built the loader and the
dev split, the scoring harness every member uses, the zero-shot baseline, the lexicon baseline and a trained
idiom finder, and I measured how much knowing the idiom helps the generator.

**2. What is your main result?**
Finding the idiom is the bottleneck. The same 7B model scores 44.63 without help, 73.72 with the expression
predicted by my finder, and 90.48 with the gold expression (macro over 13 languages, dev). With my finder it
beats the organizers' baseline (70.53) on the automatic metric.

**3. How did you make the dev split, and why?**
No official dev set exists and the test data arrive in January, so I held out 20% of each language's training
data (at least 10 sentences, seed 4417): 1286 train and 315 dev sentences. Per language, so every language is
reported; one seed, so every member uses the same sentences.

**4. Why do you report macro averages?**
Each language has only 13 to 30 dev sentences, so one sentence moves a language by 3 to 8 points. The macro
average over 13 languages is much more stable.

## Metric and baseline

**5. How is the task scored?**
MWE-gated BERTScore: a sentence scores 0 unless at least one word of the idiom was removed or changed;
otherwise it gets the better BERTScore against the minimal and the creative reference. The main ranking is
a manual score by native speakers (idiom sense counted twice, sense of the rest, grammaticality).

**6. What did you find about the gate?**
It compares whole space-separated tokens. In "l'Académie militaire" the token is "l'Académie", so replacing
"Académie" does not count; only changing "militaire" does. It also passes some sentences that keep the idiom:
an inflected form of the same idiom, or a token that only lost its punctuation.

**7. Why did you re-score the organizers' baseline instead of using their numbers?**
Their CSV scores do not match the current official `evaluate.py`: 4 of the 19 French dev sentences disagree.
So I scored their predictions with `evaluate.py` on exactly our dev sentences: 70.53 instead of the CSV's 71.23.

**8. What problems did the official evaluator have?**
It crashes on partial runs (it expects a prediction for every gold sentence), when no sentence of a language
passes the gate (empty BERTScore input) and in its diversity part when almost nothing changed. My harness cuts
the gold to the predicted sentences and, when it crashes, keeps the scores it printed or reruns its own gate
and BERTScore functions. It also checks every file against the official schema first.

## Generator (rows 1, 3, 4)

**9. Which model and why?**
Qwen2.5-7B-Instruct: open weights run locally, as the organizers ask; multilingual; it fits a free Kaggle T4
in 4-bit. Greedy decoding makes every run reproducible. Comparing models is M2's experiment.

**10. Why did the first prompt fail?**
Prompt v1 asked to replace "the idiom"; most French expressions are nominal and look literal ("familles
nobles"), so the model found nothing idiomatic and copied 18 of 19 sentences (4.93). Prompt v2 says the
expression may be nominal and must have its words replaced (53.39 on French, 44.63 on all languages).

**11. Why not ask the model to name the idiom first (v3)?**
I tried it: it named the right expression in only 2 of 19 French sentences, then carefully rewrote the wrong
words, so the score dropped (34.63). As a finder, prompting reaches span F1 31.7 (35.5 with 3 examples).

**11b. Why is the organizers' baseline so much better than your row 1 (70.53 vs 44.63)? Is it their prompt?**
No, it is the model. I ran their exact prompt (system message and user template from their code) on my
model: 36.57, even lower than my prompt v2. With the same prompt, gpt-oss scores 70.53 and Qwen2.5-7B
36.57, so the gap comes from the model: a 7B model in 4-bit does not know where the idiom is. When it does
change the idiom, its outputs score about as well as theirs; it just fails the gate far more often (zero
rate 0.50 vs 0.20). Giving it the idiom from my finder fixes that (73.72).

**12. What is row 4, and can it be used at test time?**
The generator gets the gold expression: an upper bound that shows how much perfect finding would give. It
reads the gold span, so it is dev only; the script refuses it on any sentence without a gold span.

## Idiom finder

**13. How does your finder work?**
An XLM-RoBERTa token classifier marks the subwords that belong to the expression. Training labels come from
the `[[...]]` spans, mapped onto the plain sentence by a character alignment (98.6% exact). At decoding it
takes subwords above 0.5, widens partial words to whole words, and always returns at least one word, because
every sentence has exactly one idiom.

**14. Why a trained finder instead of a list of idioms?**
Only 14% of the dev expressions occur in the training data, so the lexicon finds something in 15% of the
sentences (span F1 21.2); the tagger generalises to unseen idioms (75.25). The test set has up to 50% unseen
idioms, so generalising matters even more there.

**15. How did you choose the hyperparameters?**
Standard values for fine-tuning a base-size encoder (learning rate 3e-5, batch 16, 10 epochs), fixed in
advance and not tuned on dev, so the dev numbers stay unbiased. Three seeds give 75.29, 75.05 and 75.40:
the result does not depend on one lucky run.

**16. Where does the finder fail?**
Japanese is the weakest language (span F1 61, 24% exact: no spaces, and the subword pieces run into verb
endings); Portuguese, Hebrew and Persian follow at about 68 to 69. Nominal expressions are missed most often
(27 of 135). Almost every remaining zero in row 3 is a finder error (62
of 63), not a generator error.

## Honesty about the results

**17. Is row 3 really better than the baseline?**
On the automatic metric, yes (73.72 vs 70.53, dev, 315 sentences). But the automatic metric overrates
paraphrases: a one-word swap that changes the meaning ("familles nobles" -> "familles aisées") still scores
high. In a 20-sentence check, only 4 of 20 outputs kept the idiom's meaning. So my finder solves the finding
step; the paraphrase quality of a 7B model is the next problem (M2's stronger model, M4's selection).

**18. Who rated those 20 sentences?**
An LLM, because no one in the team reads these languages. It is reported as an LLM-assisted judgement, not as
a manual evaluation, and declared in the README.

**19. How reproducible are your results?**
Package versions and model revisions are pinned, decoding is greedy, and a full rerun on a fresh Kaggle
session reproduced all 179 logged values exactly. `run_all.sh --smoke` runs end to end without a GPU.

**20. Did you use AI tools?**
Yes, as declared in the README's AI-assistant section. I reviewed the code, ran every experiment, checked the
scoring against the official evaluator, and changed models and code based on the results. *(Say this in your
own words, and be ready to explain any script line by line.)*

## The whole system (for the cross-explanations)

**21. How does your part connect to the others?**
- **M2 (prompted generator):** uses my dev split and scorer; my finder's expressions can go into M2's prompts
  (`--hint pred`), which is the plan's row 3 with few-shot prompting.
- **M3 (fine-tuned generator):** trains on my train split and is scored with my harness.
- **M4 (verifier, repair, selection):** the verifier needs to know which words are the idiom; my finder gives
  that at test time, and my error analysis shows the verifier is useless with a wrong expression (v3 + retry
  went down to 29.45).
- **Test set (January):** `find_spans.py --train-on all --predict-split test.blind` writes the test spans.

**22. What would you do next?**
Train the finder on the PARSEME 2.0 corpus (about 140,000 annotated expressions, allowed by the organizers),
mainly for Japanese and Persian; combine my finder with M2's best model and M4's selection; and a real manual
check by native speakers.
