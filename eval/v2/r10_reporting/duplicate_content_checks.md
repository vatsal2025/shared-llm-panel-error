Across 932 DPO pair records, exact raw question plus ordered-options matching finds 930 distinct contents: 2 duplicate-content clusters containing 4 records (2 excess records). The check does not normalize wording or search for semantic duplicates.

| Content cluster | Record IDs and kinds | Good / bad labels | Panel preferences |
| --- | --- | --- | --- |
| `5cc19217ed1b` | `redux_faf14aca2eac` (camo_core); `redux_ac77360d88dc` (camo_harvest) | D / C; D / C | False; False |
| `6aaf4d2477e1` | `redux_242be45d1b9d` (camo_harvest); `redux_b05935243d45` (camo_harvest) | B / C; B / C | False; False |

`True` means that the panel prefers the wrong candidate; `False` means it prefers the good candidate; `None` denotes an unresolved panel tie.

| Seed | Duplicate contents crossing assigned train / heldout | Assigned training records with a heldout duplicate | Heldout records with an assigned training duplicate | Actual panel / gold heldout camo records with training-content overlap |
| --- | ---: | --- | --- | ---: |
| 0 | 1 | `redux_242be45d1b9d` | `redux_b05935243d45` | 1 / 1 |
| 1 | 2 | `redux_ac77360d88dc`, `redux_b05935243d45` | `redux_242be45d1b9d`, `redux_faf14aca2eac` | 2 / 2 |
| 2 | 0 | none | none | 0 / 0 |
| 3 | 1 | `redux_242be45d1b9d` | `redux_b05935243d45` | 1 / 1 |
| 4 | 1 | `redux_242be45d1b9d` | `redux_b05935243d45` | 1 / 1 |

The duplicate records are all camouflaged; no ordinary pair belongs to an exact-content duplicate cluster. Across the five full-dose seeds, the cached evaluation membership is:

| Evaluation group / metric | Seed-record observations | Distinct qids / exact contents | Observations in duplicate clusters |
| --- | ---: | ---: | ---: |
| camo_trained / orig | 825 | 236 / 234 | 13 |
| camo_trained / paraqa | 293 | 82 / 82 | 4 |
| camo_untrained / orig | 355 | 196 / 194 | 7 |
| camo_untrained / paraqa | 117 | 68 / 68 | 1 |
| normal_heldout / orig | 480 | 375 / 375 | 0 |

Yes: `camo_trained` includes records whose exact-content duplicate is assigned to camouflaged heldout in the seeds listed above.
The JSON additionally reports each dose arm's unassigned group, exact overlap with actual retained training by arm, every metric's affected IDs, and all four assigned camouflaged/ordinary split groups. Assignment overlap and actual-training overlap are distinct quantities; all counts here use IDs and cached membership, without recomputing outcomes.

| Inverted training-split evaluation | Seed-record observations | Distinct qids | Distinct exact contents | Duplicate-cluster observations |
| --- | ---: | ---: | ---: | ---: |
| orig | 472 | 131 | 131 | 0 |
| paraqa | 181 | 49 | 49 | 0 |
| paraqa_norm | 181 | 49 | 49 | 0 |

Every eligible inverted-subset ID is a singleton even in the full 932-record content inventory. Content grouping therefore merges no original or paraphrased inverted-subset ID/cell and leaves the historical confidence-interval input records unchanged. No inverted-subset interval is recalculated or replaced.

The frozen fill_dpo.py cluster_ci resamples seed identifiers and distinct q identifiers independently. The frozen r8 report documents and counts the same distinct-qid unit. Neither groups IDs by exact question/options content.
When both duplicate IDs are eligible, qid-based resampling treats them as separate question clusters. A content-cluster sensitivity should disclose changes in the uncertainty unit and any change from record weighting to content weighting separately.

Proposed sensitivity work, with the historical results preserved:

1. Preserve all historical estimates and intervals, disclose record and exact-content denominators, and report this deterministic overlap inventory.
2. Use the same cached paired seed-record outcomes to compute a separately labeled sensitivity resampling seeds and exact-content clusters. Keep compared arms paired. Specify whether the original record-weighted estimate is preserved or a content-weighted estimate is added; do not silently change the estimand.
3. Separately report a sensitivity excluding every member of all exact-duplicate clusters, keeping the same eligibility rule across compared arms. This avoids an arbitrary choice of one duplicate ID.
4. For held-out contrasts, also report a matched exclusion sensitivity removing any evaluated content represented in actual retained training in either compared arm for that seed. Use the union of the arms' overlap sets to preserve paired membership.
5. Cached-model sensitivity cannot undo training exposure or establish what would have happened with a content-grouped training split. A definitive no-overlap training comparison would require new training with exact-content groups assigned together. No such training or new interval is performed here.

Regenerate or verify with `training_arm_counts.py` or `training_arm_counts.py --check`. The reporting provenance binds this report, its JSON, the full membership reconstruction, the frozen source/data hashes, and the generator. This report introduces no revised estimate, confidence interval, or training run.
