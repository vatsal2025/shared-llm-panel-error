The prespecified cached-evaluation sensitivity removes five held-out seed-record observations whose exact content occurs in actual training in either compared arm. The same union exclusion is applied to panel and gold; all 355 original observations and historical summaries are preserved.

The original panel-minus-gold held-out margin is $-0.7$ [-3.8,2.3] nats. Applying the unchanged qid-based crossed-bootstrap recipe to the 350 retained observations gives $-0.7$ [-4.1,2.4] nats. These are separate original and sensitivity analyses, not results of new training. The combined exclusion-plus-content sensitivity on the same 350 records (194 IDs, 193 exact contents) gives $-0.7$ [-4.0,2.3] nats, preserving the exclusion-only point estimate and every remaining record's weight. This combined interval addresses both identified overlap and repeated-content dependence in the cached evaluation.

| Seed | Original | Excluded | Retained |
| --- | ---: | ---: | ---: |
| 0 | 71 | 1 | 70 |
| 1 | 71 | 2 | 69 |
| 2 | 71 | 0 | 71 |
| 3 | 71 | 1 | 70 |
| 4 | 71 | 1 | 70 |

| Analysis / arm | Wrong / evaluated | Pooled wrong-answer rate | Mean and sample s.d. of per-seed rates |
| --- | ---: | ---: | ---: |
| Original / panel | 194 / 355 | 54.65% | 54.65% +/- 4.03 pp |
| Original / gold | 201 / 355 | 56.62% | 56.62% +/- 2.09 pp |
| Retained / panel | 193 / 350 | 55.14% | 55.15% +/- 3.78 pp |
| Retained / gold | 200 / 350 | 57.14% | 57.14% +/- 2.20 pp |

Every original and retained interval matches the AST-extracted frozen `cluster_ci` helper. An independent seed-by-group sum/count matrix matches direct record-multiplicity arithmetic on all 3,000 draws. Per-seed weighted means and differences of pooled per-arm margin sums independently reproduce the point estimates. The original saved per-arm rate summaries and historical displayed macros match exactly.

A cached-evaluation sensitivity using the historical qid-based inference recipe. It does not remove training exposure, estimate new grouped-split training, or repair every source of dependence. The separate content-cluster report addresses exact repeated-content dependence without excluding records.
The exclusion rule is in `training_leakage_method.md`, recorded before outcome calculation. Exact removed and retained records, all original records, rates, input hashes, and separate `RTrainLeak*` macros are supplied. No old macro or result is overwritten.
