# M4 error analysis counts

Generated from `results/log.csv` by `scripts/export_error_analysis_m4.py`.
Dev split: 315 sentences, 13 languages. Macro values are unweighted means over the 13 languages.

## Summary by variant and seed

| Variant | Score | Zero rate | Valid rate | Fallback | Repair rate |
|---|---:|---:|---:|---:|---:|
| m4_filter_s11 | 76.29 | 0.174 | 0.955 | 0.045 | 0.000 |
| m4_filter_s22 | 74.99 | 0.188 | 0.953 | 0.047 | 0.000 |
| m4_filter_s33 | 75.60 | 0.182 | 0.952 | 0.048 | 0.000 |
| m4_repair_s11 | 76.56 | 0.171 | 0.972 | 0.028 | 0.022 |
| m4_repair_s22 | 75.45 | 0.183 | 0.969 | 0.031 | 0.025 |
| m4_repair_s33 | 76.11 | 0.177 | 0.964 | 0.036 | 0.020 |
| m4_rerank_s11 | 75.84 | 0.184 | 0.972 | 0.028 | 0.022 |
| m4_rerank_s22 | 75.08 | 0.193 | 0.969 | 0.031 | 0.025 |
| m4_rerank_s33 | 75.48 | 0.189 | 0.964 | 0.036 | 0.020 |

## Seed-11 diagnostics

Only seed 11 logged the full diagnostic set; a run copied from an earlier code snapshot produced
seeds 22 and 33 with the reduced metric set.

| Variant | Hint known | Elimination | Unique candidates | Repair success | LaBSE cosine | Fluency | MMR penalty |
|---|---:|---:|---:|---:|---:|---:|---:|
| m4_filter_s11 | 0.983 | 0.883 | 5.099 | 0.000 | -- | -- | -- |
| m4_repair_s11 | 0.983 | 0.896 | 5.171 | 0.423 | -- | -- | -- |
| m4_rerank_s11 | 0.983 | 0.893 | 5.171 | 0.423 | 0.960 | 0.067 | 0.005 |

The finder expression is located in 98.3% of dev sentences. Although eight candidates are sampled,
deduplication leaves about 5.1 unique candidates per sentence. Repair is attempted on 2.2% of
sentences and succeeds in 42.3% of those attempts. The reranker's mean LaBSE cosine is 0.960,
mean token probability is 0.067, and the mean MMR penalty is only 0.005.

## Per-language failures, row 7 (repair), mean over seeds 11/22/33

| Lang. | Score | Zero rate | Valid rate | Fallback |
|---|---:|---:|---:|---:|
| FR | 70.29 | 0.261 | 0.949 | 0.051 |
| KA | 80.77 | 0.123 | 0.921 | 0.079 |
| EL | 77.07 | 0.128 | 0.980 | 0.020 |
| HE | 67.97 | 0.263 | 0.975 | 0.025 |
| JA | 66.37 | 0.280 | 0.840 | 0.160 |
| LV | 80.01 | 0.141 | 1.000 | 0.000 |
| FA | 68.41 | 0.217 | 0.950 | 0.050 |
| PL | 85.34 | 0.069 | 1.000 | 0.000 |
| PT | 78.30 | 0.171 | 1.000 | 0.000 |
| RO | 71.30 | 0.260 | 1.000 | 0.000 |
| SL | 81.39 | 0.120 | 1.000 | 0.000 |
| SV | 73.37 | 0.230 | 0.973 | 0.027 |
| UK | 87.89 | 0.039 | 1.000 | 0.000 |

The highest zero rates are Japanese (0.280), French (0.261), Hebrew (0.263) and Romanian (0.260);
the lowest are Ukrainian (0.039), Polish (0.069), Slovenian (0.120) and Georgian (0.123).
The mean zero rate of 0.177 corresponds to roughly 56 of 315 outputs failing the official gate.

## What is not measured here

- No native-speaker or manual quality rating was performed for M4.
- No qualitative examples are listed: the Kaggle prediction files are not committed, so examples
  cannot be verified from the repository.
- The official evaluator crash paths are handled by `scripts/patch_evaluator.py`; scores on
  non-empty inputs are unchanged.
- Seeds 22 and 33 lack the extra diagnostics and reference-diversity values; rerun them with the
  final repository code to close that gap.
- No test or leaderboard result: blind test data is not released until January 2027.
