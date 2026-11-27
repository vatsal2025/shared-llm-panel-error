The six original dose endpoints and assigned fractions reproduce the frozen source and historical macro file exactly at displayed precision. All six original intervals were reproduced before any revised content-cluster interval was computed.

These are descriptive seed-0 panel-dose minus full-dose-gold margin differences on all common assigned camouflage evaluation facts, with metric-specific availability. The training pipelines differ in labels, retained membership, and exposure; this is not a clean label-only dose-response. The intervals address cached evaluation-content dependence conditional on one saved model and seed per arm, not variability across training seeds.

| Dose | Assigned camo | Retained camo | Inverted camo | Retained ordinary | Assigned camo / assigned total |
|---|---:|---:|---:|---:|---:|
| A | 41 | 35 | 21 | 588 | 41/641 (6%) |
| B | 82 | 71 | 42 | 588 | 82/682 (12%) |
| C | 165 | 146 | 93 | 588 | 165/765 (22%) |

Every panel dose assigns 600 ordinary examples and retains 588. Full-dose gold assigns and retains 165 camouflage and 600 ordinary examples. The saved 6%, 12%, and 22% macros are fractions of all assigned examples, including dropped ties; they are not mislabeled fractions.

| Endpoint | Paired rows | Content groups | Eligible duplicate groups | Original qid bootstrap | Content-cluster bootstrap |
|---|---:|---:|---:|---|---|
| XDoseAOrig | 41 | 41 | 0 | $+30.6$ [19.9,40.8] | $+30.6$ [19.9,40.8] |
| XDoseAPqa | 12 | 12 | 0 | $+12.5$ [3.7,23.2] | $+12.5$ [3.7,23.2] |
| XDoseBOrig | 82 | 82 | 0 | $+33.6$ [24.3,43.4] | $+33.6$ [24.3,43.4] |
| XDoseBPqa | 24 | 24 | 0 | $+6.6$ [-0.1,13.4] | $+6.6$ [-0.1,13.4] |
| XDoseCOrig | 165 | 165 | 0 | $+36.9$ [30.0,44.5] | $+36.9$ [30.0,44.5] |
| XDoseCPqa | 56 | 56 | 0 | $+8.2$ [3.8,13.0] | $+8.2$ [3.8,13.0] |

All intervals use 4,000 percentile bootstrap draws with RNG seed 0, reset for every endpoint. Group order follows first occurrence in the original endpoint iteration. Sampled group sums are divided by sampled original-row counts; no two-row group is replaced by an equally weighted group mean. All original pooled point estimates are preserved.

The 932 preference IDs contain exactly two repeated-content pairs:

- `redux_faf14aca2eac` and `redux_ac77360d88dc`.
- `redux_242be45d1b9d` and `redux_b05935243d45`.

Eligible merged groups by endpoint:

- `XDoseAOrig`: none.
- `XDoseAPqa`: none.
- `XDoseBOrig`: none.
- `XDoseBPqa`: none.
- `XDoseCOrig`: none.
- `XDoseCPqa`: none.

Neither global duplicate pair has both IDs eligible in any dose endpoint. All six complete content-cluster bootstrap distributions are therefore exactly unchanged. The JSON lists the eligible and ineligible members of each global duplicate pair for every endpoint.

Every original and revised sum/count draw matches an independent expanded-original-row calculation within 1e-12. Original qid draws match singleton sum/count draws exactly. Endpoints with one-to-one eligible content mappings retain the complete original draw distribution. Exact rows, content identities, group order, and both distributions are supplied in the JSON files.

The method was recorded first in `dose_method.md`. `dose_provenance.json` binds source and raw inputs to their frozen manifests and records pre/post input checks. `numbers_dose_sensitivity.tex` supplies separate `RTrainDoseCI{A,B,C}{Orig,Pqa}` macros, paired-row counts, group counts, duplicate-group counts, and bootstrap metadata. Existing original results and macros are untouched.
