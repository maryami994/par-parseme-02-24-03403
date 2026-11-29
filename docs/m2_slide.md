# M2 slide draft (one slide)

**Title:** A hint helps far more than more examples

| Prompt (Qwen2.5-7B, dev, 13 languages) | Score |
|---|---|
| 0 shots, no hint (M1) | 44.63 |
| 1 / 3 / 5 shots, no hint | 40.45 / 36.69 / 31.71 |
| 0 shots + predicted hint | 70.29 |
| 1 shot + hint (mean of 3 seeds) | 71.84 +/- 0.13 |
| 1 shot + hint, instruction in the target language (seed 4417; English: 73.41) | 66.50 |
| **1 shot + hint + retry (seed 4417)** | **76.02** |

**Speaker notes:** I tested how to prompt the model. Adding examples alone made it worse. Naming the idiom, using
M1's finder, gave the large gain. English instructions worked better than our translated ones. With a retry the
system reaches 76.02 on dev, above the organizers' baseline at 70.53. Most remaining zeros come from the finder.
