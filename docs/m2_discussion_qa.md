# M2 discussion preparation

Read each answer, then say it in your own words.

**1. What is your part?**
The prompted generator: an open model that rewrites the sentence without training. I tested the number of examples,
the idiom hint, the instruction language and a retry step.

**2. Why Qwen2.5-7B-Instruct?**
It is open, multilingual and fits a free GPU in 4-bit. It is also M1's model, so the comparison is fair.

**3. What is zero-shot, few-shot, a hint?**
Zero-shot: only the instruction. Few-shot: the instruction plus solved examples as earlier chat turns. Hint: one
extra line naming the expression that M1's finder predicted.

**4. What is the metric?**
MWE-gated BERTScore: 0 if no word of the idiom was removed or changed, otherwise the best BERTScore against the two
references.

**5. Did examples help?**
Without a hint they hurt (44.63 with 0, 31.71 with 5). With a hint, 1 example adds about 1.5 points on average over
three seeds.

**6. Why might examples hurt without a hint?**
A guess, not tested: the model copies the small edits of the examples and changes the wrong words. The zero rate
does rise with few-shot (0.55 with 1 example).

**7. What helped most?**
The predicted hint: about 26 points with 0 examples and 33 with 1.

**8. English or target-language instructions?**
English was better (73.41 vs 66.50). I cannot separate the effect of the language from the quality of the
translations, which no native speaker checked.

**9. What does the retry do? Is it allowed at test time?**
If the output is a copy or keeps all hinted words, the model is asked once more. It uses no gold labels. 73.41 to 76.02.

**10. Why seeds if decoding is greedy?**
Greedy gives the same output every time. The random part is which training examples go into the prompt.

**11. Your best score, and how much do you trust it?**
76.02 on dev with seed 4417. That seed is the best of the four for the 1-shot hint run, and the setup was chosen on
dev, so expect a lower test score.

**12. Where does it fail?**
Mostly because the finder points at the wrong words: 44 of the 55 zeros are finder misses and 11 are partial.
Passing the gate also does not mean the meaning is kept.

**13. What would you try next?**
A better finder, a larger or other multilingual model, native-speaker checked instructions, and several candidates
with M4's selection.
