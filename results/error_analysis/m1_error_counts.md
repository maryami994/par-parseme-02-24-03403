# M1 error analysis: automatic counts (dev, 315 sentences)

Finder: `xlmr_base`. Row 3 = generator with the finder's expression. Gate = official MWE-deletion test (Japanese approximate).

## Finder outcome per language

| | FR | KA | EL | HE | JA | LV | FA | PL | PT | RO | SL | SV | UK | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| exact | 9 | 17 | 15 | 16 | 6 | 16 | 5 | 9 | 12 | 15 | 15 | 6 | 16 | 157 |
| partial | 5 | 11 | 11 | 6 | 12 | 8 | 8 | 5 | 12 | 6 | 8 | 4 | 11 | 107 |
| miss | 5 | 2 | 3 | 6 | 7 | 4 | 7 | 1 | 5 | 6 | 2 | 3 | 0 | 51 |

## Row 3 outcome per language

| | FR | KA | EL | HE | JA | LV | FA | PL | PT | RO | SL | SV | UK | all |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pass (passes the gate) | 14 | 22 | 25 | 20 | 17 | 23 | 16 | 14 | 23 | 20 | 22 | 9 | 27 | 252 |
| finder_miss (finder found no gold word, generator changed other words) | 5 | 2 | 3 | 5 | 7 | 4 | 4 | 1 | 5 | 6 | 2 | 3 | 0 | 47 |
| finder_partial (finder found part of the expression, generator changed the wrong part) | 0 | 6 | 1 | 2 | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 1 | 0 | 15 |
| generator_kept (finder found the expression, generator still kept all its words) | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |

## Gate pass rate per row (all languages)

- row1 (`2_zs_prompt_v2`): 155/315 pass
- row3 (`3_v2_predhint`): 252/315 pass
- row4 (`8_v2_goldhint`): 308/315 pass

## Row 3 outcome by MWE type

- VID (n=151): pass 129, finder_miss 12, finder_partial 10, generator_kept 0
- NID (n=135): pass 103, finder_miss 27, finder_partial 4, generator_kept 1
- AdjID (n=29): pass 20, finder_miss 8, finder_partial 1, generator_kept 0
