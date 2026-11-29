# M2 error analysis: automatic counts (dev, 315 sentences)

Gate = official MWE-deletion test (Japanese approximate).

## Zeros per language and run

| | FR | KA | EL | HE | JA | LV | FA | PL | PT | RO | SL | SV | UK | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `m2_fs1` | 15 | 24 | 13 | 20 | 12 | 16 | 12 | 7 | 15 | 17 | 9 | 5 | 13 | 178 |
| `m2_fs1_hint` | 6 | 7 | 4 | 8 | 8 | 5 | 4 | 2 | 3 | 10 | 3 | 3 | 1 | 64 |
| `m2_fs1_hint_tgt` | 5 | 15 | 9 | 12 | 8 | 5 | 9 | 2 | 6 | 10 | 3 | 3 | 1 | 88 |
| `m2_fs1_hint_retry` | 5 | 4 | 4 | 6 | 7 | 4 | 5 | 1 | 5 | 7 | 3 | 3 | 1 | 55 |

## Flags of `m2_fs1_hint_retry` (one sentence can have several)

| | FR | KA | EL | HE | JA | LV | FA | PL | PT | RO | SL | SV | UK | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| zero_finder_miss | 5 | 1 | 3 | 4 | 7 | 3 | 4 | 1 | 5 | 6 | 2 | 3 | 0 | 44 |
| zero_finder_partial | 0 | 3 | 1 | 2 | 0 | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 1 | 11 |
| zero_finder_exact | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| unchanged | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 2 |
| cut_off | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| new_script | 0 | 1 | 1 | 5 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 9 |

## `m2_fs1_hint_retry` zeros by MWE type

- VID: 17 of 151
- NID: 30 of 135
- AdjID: 8 of 29
