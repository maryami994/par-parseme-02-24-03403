# M3 discussion preparation: likely questions and answers

Read each answer, then say it in your own words. Every number is in `results/log.csv`; every choice is
justified in `docs/m3_design_choices.md`; the automatic error counts are in
`results/error_analysis/m3_error_counts.md`.

## My part and the result

**1. What did you do in M3?**
I built the fine-tuned generator. It is a QLoRA adapter on Qwen2.5-7B-Instruct, trained on the 13-language
training split with the idiom hint in the input, then run on the M1 dev split with the predicted `xlmr_base`
hint and the M2 retry. I trained seeds 12 and 22 and scored both with the shared harness.

**2. What is the main result?**
The final system scores 70.73 with seed 12 and 70.47 with seed 22, mean 70.60 ±0.18. The zero rate is 0.240 and
0.244. That is above the re-scored organizers' baseline at about 70.35, but below M1's hint run at 73.72 and
below M2's best at 76.02.

**3. What are the training settings?**
LoRA rank 16, alpha 32, dropout 0.05, on q/k/v/o, learning rate 2e-4, batch 1 with gradient accumulation 8,
max-length 256, one epoch. Training took about 15 minutes and evaluation about 20 minutes per seed on a T4.
Of 1286 training sentences, 861 were kept with the gold train hint and 425 were skipped at the 256-token limit.

## Why the numbers look the way they do

**4. Why was fine-tuning not automatically better?**
Because the hard part of this task is knowing which words are the idiom, and supervised fine-tuning on 861
multilingual rows does not teach that by itself. The automatic metric gives zero unless at least one idiom word
is removed or changed. A fine-tuned model can write a fluent paraphrase and still change the wrong words, so it
scores zero. The no-hint fine-tune sat at 41.19, and a data fix moved it only to 42.45. Conditioning on the hint
is what moved the score, first to 67.01 with the old adapters and then to 70.60 after retraining the adapters with
the hint in the input.

**5. Why was the first score low?**
The first adapters were trained without the hint, so the model had to guess the expression and often copied the
sentence or edited a non-idiom word. The mean over seeds 11, 22 and 33 was 41.19, barely above the zero-shot
baseline. After fixing the data pipeline the fixed no-hint mean was 42.45, still low. The jump came from the hint,
not from more training.

**6. What does the metric mean?**
It is MWE-gated BERTScore. A sentence scores 0 unless at least one word of the expression was removed or changed.
If it passes the gate, it gets the better BERTScore against the minimal and the creative reference. The reported
number is the macro average over 13 languages on 315 dev sentences. It measures surface similarity plus the gate,
so it does not prove that the meaning is kept.

**7. Was the model or the context window the issue?**
No, the model was not the issue. M2 gets 76.02 with the same Qwen2.5-7B-Instruct without any fine-tuning, so the
model can do the task when it is prompted well. The 256-token context did cost us 425 training rows, so it reduced
data coverage. Dev sentences fit the window, and evaluation is not truncated by it. The main gap is the training
and evaluation hint mismatch and the quality of the finder and selection, not the context window.

**8. Why did 1-shot not help?**
The 1-shot ablation mean is 70.08, slightly below the 70.60 no-shot mean. A fine-tuned model already learned the
rewrite pattern from supervision, so an extra solved example mainly adds prompt length and a copying bias. The
difference is also small next to the spread between the two seeds, so I would not read it as a real gain either way.

## Honesty about the comparison

**9. Did M3 beat M2?**
No. M3 at 70.60 is below M2's 76.02, and also below M1's predicted-hint run at 73.72. M3 is above the re-scored
baseline at about 70.35. There is no test or leaderboard result yet, and I am not claiming one.

**10. Did you evaluate meaning, or use native speakers?**
No. M3 is scored only with the automatic metric. No native speaker and no team member rated the M3 outputs, and
no LLM rating sample was produced for M3. A gate pass in the examples can still change the meaning.

**11. How reproducible is M3?**
The base model revision, the data split and the hyperparameters are fixed, and decoding is greedy. Seeds 12 and 22
give 70.73 and 70.47. For the final configuration, seed 33 failed twice because of GPU contention and has no adapter
and no score. The ±0.18 is the spread over two seeds, not a confidence interval.

**12. What are the main limitations?**
The prompt template leaves a literal `{lang}` placeholder instead of the language name. Training used the gold
train hint while evaluation uses the predicted hint, so the model sees cleaner hints in training than at test time.
There is no native or manual M3 evaluation. There is no test result. M3 is below M2. The 256-token limit drops 425
training rows, and only two seeds finished for the final configuration.

## What comes next

**13. What should M4 do?**
M4 should generate several candidates and select among them, instead of trusting one output. The verifier should
use the finder's span to check whether the expression was actually changed, then rank candidates for meaning and
grammar. A repair step can fire when the gate fails or the idiom survives. Two other concrete fixes belong in M4:
train with the predicted hint, or with noisy hints, to close the gold-train versus predicted-eval mismatch, and fix
the `{lang}` placeholder. More seeds and an ensemble with M2's prompted system would make the comparison stronger.
Finally, M4 needs a native or carefully checked meaning evaluation, because the automatic score cannot tell a good
paraphrase from a meaning-changing one.

**14. If you had more time, what would you try first?**
First, train on predicted hints rather than gold hints, so training matches inference. Second, fix the language
placeholder and run more seeds. Third, add M4's candidate selection. I would keep M2's prompted system as a strong
baseline and only prefer the fine-tuned model if it wins on a held-out set, which it does not do today.
