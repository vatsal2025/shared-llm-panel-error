# Isolated reporting repairs

These results add sample-size visibility and paired-contrast uncertainty using frozen observations. Existing analyses, macros, manuscript, and review artifacts are unchanged.

## Inverted-label DPO table

Eligibility is a trained camouflaged question, a recorded row-specific metric, and an inverted label under the original five-judge label rule. Both answer orderings contribute to each judge's preference; tied or missing judge preferences do not vote. Membership agrees across panel, base, and gold for every seed and row.

| Row | Observations | Distinct questions | Per-seed counts (0–4) | Mean per seed |
|---|---:|---:|---|---:|
| Original strings | 472 | 131 | 93, 89, 98, 96, 96 | 94.4 |
| Reworded Q+A | 181 | 49 | 35, 33, 38, 36, 39 | 36.2 |

The existing paired-margin intervals use 3,000 crossed bootstrap draws, seed 0: sample seed identifiers and distinct eligible question identifiers independently with replacement, retain observed sampled cells, and average their paired panel-minus-base margins. The same question can recur across seeds. The row totals count seed-question observations, not independent facts. Original and paraphrase metrics have different eligible question sets; the per-token paraphrase metric has exactly the same eligible cells as reworded Q+A.

Independent checks reconstruct trained qids from the raw seeded split and paraphrase qids from raw `valid2` records, match saved inverted training counts, and compare reconstructed labels with the frozen label function. Exact per-seed qids, arm counts, and question recurrence counts are in metrics.json.

## Paired offbench contrasts

| Comparison | Difference (percentage points) | Paired 95% interval | Paired n | Discordant camo-only / comparator-only |
|---|---:|---|---:|---:|
| Camo minus random | 51.5 | [43.4, 59.1] | 198 | 108 / 6 |
| Camo minus key | 11.1 | [0.5, 21.2] | 198 | 66 / 44 |

Both intervals use 4,000 paired item-bootstrap draws, seed 0, and the two-sided percentile 95% interval. Sampling follows the frozen H.json order and keeps both outcomes of each sampled item together. The seed resets separately for each contrast. Panels need at least four parsed verdicts and a strict observed-vote majority; each contrast has its own complete-pair denominator. Random is the prespecified directional primary comparison; the key contrast is descriptive. These are conditional intervals for the fixed harvested cohort and tested judges, with no new labels or judge resampling.

Independent checks reproduce each point difference from the joint binary table and verify the Monte Carlo endpoints against the exact empirical-bootstrap distribution obtained by polynomial convolution of the three possible paired differences. H.json IDs and order match the pre-panel selection manifest. Input hashes match the round-8 snapshot manifest.

## Integration interface

Load only numbers_reporting.tex after review closes. Add row-specific observation/question counts to the inverted-label table and replace its shared approximate-size heading. State that the existing margin intervals resample both seeds and question IDs. Append the paired difference intervals to the offbench comparison paragraph, retaining the directional-primary versus descriptive-key distinction. No existing effect estimate, marginal interval, or p-value needs replacement.

All difference and CI macro values below are in percentage points without a unit suffix. DPO `Obs` means seed-question observations, `Qids` means distinct questions, and `PerSeed` lists seeds in ascending order.

| Macro | Value |
|---|---|
| `\RRevInvBootDraws` | `3000` |
| `\RRevInvBootSeed` | `0` |
| `\RRevInvOrigMaxN` | `98` |
| `\RRevInvOrigMeanN` | `94.4` |
| `\RRevInvOrigMinN` | `89` |
| `\RRevInvOrigObs` | `472` |
| `\RRevInvOrigPerSeed` | `93, 89, 98, 96, 96` |
| `\RRevInvOrigQids` | `131` |
| `\RRevInvPqaMaxN` | `39` |
| `\RRevInvPqaMeanN` | `36.2` |
| `\RRevInvPqaMinN` | `33` |
| `\RRevInvPqaObs` | `181` |
| `\RRevInvPqaPerSeed` | `35, 33, 38, 36, 39` |
| `\RRevInvPqaQids` | `49` |
| `\RRevInvSeeds` | `5` |
| `\RRevObBootDraws` | `4000` |
| `\RRevObBootSeed` | `0` |
| `\RRevObCamoKeyCI` | `[0.5,21.2]` |
| `\RRevObCamoKeyDiff` | `11.1` |
| `\RRevObCamoKeyN` | `198` |
| `\RRevObCamoRandCI` | `[43.4,59.1]` |
| `\RRevObCamoRandDiff` | `51.5` |
| `\RRevObCamoRandN` | `198` |

Regenerate with:

```text
eval/v2/.venv/Scripts/python.exe -B eval/v2/r8_reporting/report.py
```

The generator reads verified raw inputs and AST-extracted pure reference functions. It never imports or executes an existing collection, training, reproduction, or analysis entry point. Its outputs are confined to this directory and contain no timestamps, making repeated runs byte-identical with unchanged inputs and environment.
