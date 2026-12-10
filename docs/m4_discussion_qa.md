# M4 discussion preparation: likely questions and answers

Read each answer, then say it in your own words. Every number is in `results/log.csv`; the method is
described in `paper/drafts/m4_selection.tex`; the slide and demo are in `docs/m4_slide.md`. The M4 owner must
be able to explain every line of the submitted code.

## My part and the result

**1. What did you do in M4?**
I built the selection stage on top of M2's generator. For every dev sentence I generate one greedy output and
seven sampled outputs with M2's exact prompt (prompt v2, one training example, predicted `xlmr_base` finder hint),
then rows 6–8 apply cumulative policies: filter, one repair round when nothing passes, and LaBSE/fluency reranking
with a diversity penalty. I did not train a model and I did not read gold expressions at test time.

**2. What is the main result?**
Over seeds 11, 22 and 33, row 6 (filter) scores 75.63 ± 0.65, row 7 (repair) scores 76.04 ± 0.56, and row 8
(rerank) scores 75.47 ± 0.38, macro over 13 languages. M2's best is 76.02 on one seed. Row 7 is only 0.02 above
M2 and its seed spread is larger than that, so I do not claim M4 beat M2.

**3. Why did you run Qwen if M4 was not training?**
Because filtering needs candidates. M4 is inference-only: the pretrained 7B model generates eight possible
paraphrases per sentence, and the filter, repair and reranker choose among them. No gradients or weights are
updated; 4-bit is used only to fit the model in memory.

## Why the numbers look the way they do

**4. Why did the filter not clearly beat M2?**
The verifier only knows the finder's expression. If the finder is wrong, a valid-looking candidate can delete the
wrong words and pass the gate, while the true idiom survives. Also, greedy decoding from M2 is already a strong
single candidate, so best-of-N only helps when sampling finds a genuinely better output. The 0.39-point gap below
M2 is within the seed spread.

**5. Why did repair help?**
Repair adds one M2-style retry when no candidate passes the filtered gate. It raises the mean by 0.41 points over
filtering alone (75.63 to 76.04) and cuts the fallback rate from about 0.045 to 0.028. It helps most where sampling
produced no valid answer; it does not fix Japanese, which still has a zero rate of 0.28.

**6. Why did the reranker hurt?**
The quality score combines LaBSE similarity, elimination and fluency, then applies an MMR diversity penalty. It
favours safe, probable, meaning-preserving rewrites. That helps Georgian, Ukrainian, Polish, Slovenian and Romanian,
but costs 7.28 points on Persian, 3.10 on Portuguese and Latvian and 1.69 on Greek. The zero rate rises from 0.177
to 0.189. This is a negative result for the current weights, not proof that reranking cannot work.

**7. Why generate the pool only once?**
Rows 6, 7 and 8 are cumulative selection policies over the same cached candidates. That makes the comparison fair:
any difference comes from selection, not from a different prompt or a bigger generation budget. The greedy candidate
is M2's own output, so M2 is always inside the pool.

**8. What exactly does the gate check?**
It mirrors the official MWE-deletion test: split source and output on spaces, diff them, and check whether a deleted
or replaced source token equals a token of the finder's expression, ignoring punctuation. Extra guards reject exact
copies, wrong scripts, implausible length, loops and answer-format leftovers. If the expression is not in the source,
the gate is marked unknown and the candidate is rejected rather than accepted blindly.

**9. What happens when the finder is wrong?**
For seed 11, 95.5% of sentences have at least one filtered candidate; repair and rerank raise that to 97.2%, and
2.8% still fall back to the best-elimination candidate. A wrong hint can still delete the wrong words, so I compare
`m4_valid_rate` with the official `zero_rate` before interpreting a score.

## Honesty about the comparison

**10. Did M4 beat M2?**
Not reliably. Row 7's 76.04 is 0.02 above M2's 76.02, but M2 is one seed and M4's standard deviation over three
seeds is 0.56. Row 6 is below M2 and row 8 is lower again. I report the three rows as an ablation, not as a win.

**11. What did diversity show?**
System entropy is about 3.72 in all three rows. For seed 11, the minimal and creative human references reach 3.817
and 4.300, so M4 is about as varied as the minimal references and less varied than creative ones. The official metric
counts only inserted or replaced tokens, which is why the dry smoke test reported zeros: deleting words creates no
changed tokens.

**12. Why do seeds 22 and 33 have fewer logged metrics?**
The Kaggle notebook used for the logged runs copied code from an earlier `trials` dataset snapshot. Seed 11 logged the
full diagnostics; seeds 22 and 33 logged only the score, zero rate, system diversity and three summary rates. The
official scores and system diversity are complete for all three seeds. Reference diversity and reranker internals are
reported for seed 11 only, and this is stated in the paper. Rerunning seeds 22 and 33 from the final repository code
would close the gap.

**13. Did you change the official evaluator?**
Only its two crash paths. If no sentence passes the gate, BERTScore gets an empty list and the official script crashes;
the patch prints the official formula's score of zero. If no token changed, the diversity graph is empty and the official
script crashes; the patch reports zero diversity. Non-empty performance computation is unchanged.

**14. Do you have a test or leaderboard result?**
No. Blind test data is not released until January 2027. All numbers are dev results on 315 sentences across 13
languages; English and Italian have no dev data. I make no test-set claim.

## Reproducibility and next steps

**15. How can someone reproduce M4?**
Use the pinned Qwen revision in `configs/config.yaml`, LaBSE revision `836121a…`, seeds 11/22/33, and the commands in
README rows 6–8 or `notebooks/m4_run.ipynb`. One candidate pool per seed is cached under
`results/preds/_m4_pool_s<seed>`, and rows 7/8 reuse it. All metrics are in `results/log.csv`.

**16. What was AI assistance, and what did you personally check?**
An OpenCode agent drafted `src/filter_rerank.py`, `src/m4_prompt.py`, `src/m4_verify.py`, `src/m4_rank.py`,
`scripts/score_diversity.py`, the config/pipeline integration, the paper section, slide and documentation. I reviewed
the prompt parity against M2, the gate logic, the merged log and every number in the paper and slide. I can explain
each submitted line.

**17. What remains?**
Rerun seeds 22/33 with the final code for complete diagnostics, add a team-level bibliography with the task overview
paper and model/library citations, add the author contribution statement to the paper appendix, and record Kaggle
runtime. None of these blocks the reported M4 dev results.
