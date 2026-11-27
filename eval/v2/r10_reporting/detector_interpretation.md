# Detector uncertainty from the frozen v3.8 inputs

All recoverable paper point estimates reproduce their printed values. Intervals below are unadjusted question-bootstrap percentile intervals from 10,000 draws (PCG64 seed 20261019), conditional on the fixed tested models, keys, responses, and score rules. Identical question text and ordered options form one cluster even under distinct identifiers. Both proposal observations and every available judge/order observation move together; every historical observation is retained. AUROC still compares every positive-negative score pair; pairing determines resampling. No equivalence test or fitted cutoff was added.

| Comparison | Metric | Estimate | 95% interval | Identifiers / clusters |
|---|---|---:|---:|---:|
| panel_core | auroc | 0.436 | [0.349, 0.526] | 119 / 119 |
| panel_harvest | auroc | 0.356 | [0.270, 0.443] | 117 / 116 |
| sp_historical | auroc | 0.518 | [0.416, 0.618] | 120 / 120 |
| sp_key_excluded_sensitivity | auroc | 0.518 | [0.417, 0.619] | 119 / 119 |
| independent_grok | balanced_accuracy | 0.570 | [0.478, 0.657] | 115 / 115 |
| independent_dsf | balanced_accuracy | 0.433 | [0.349, 0.517] | 119 / 119 |
| independent_phim | balanced_accuracy | 0.470 | [0.340, 0.600] | 50 / 50 |
| audit_all | auroc | 0.731 | [0.688, 0.774] | 892 / 890 |
| audit_camo | auroc | 0.446 | [0.367, 0.524] | 211 / 209 |
| audit_ordinary | auroc | 0.862 | [0.758, 0.942] | 681 / 681 |
| whitebox_replication_matched_low | auroc | 0.345 | [0.288, 0.405] | 236 / 234 |
| whitebox_replication_matched_high | auroc | 0.655 | [0.595, 0.712] | 236 / 234 |
| whitebox_replication_mixture_low | auroc | 0.632 | [0.591, 0.672] | 932 / 930 |
| whitebox_replication_mixture_high | auroc | 0.368 | [0.328, 0.409] | 932 / 930 |

Suggested descriptive wording:

The surprisingly-popular score has AUROC 0.52 (95% question-bootstrap interval [0.42, 0.62]) on its historical 120-question cohort. Its interval includes 0.5; this comparison does not establish useful ranking discrimination or equivalence to chance. The hypothesized explanation involving shared predictions remains an interpretation, not a separately identified mechanism.

Within the 211 camouflaged pairs with resolved panel preferences, fixed audit risk has AUROC 0.45 (95% interval [0.37, 0.52]). The point estimate is below 0.5, but the interval includes 0.5; the data do not establish reversed ranking in this subset.

The historical surprisingly-popular calculation retained one subsequently excluded key (redux_4199fae4e184). The separately labeled 119-question sensitivity applies that exclusion. Neither its cohort nor its result should silently replace the historical point. Core and harvest panel rejection, each independent-model subset, and the three audit populations are separately resampled and never pooled.

The white-box matched estimates (low/high confidence: 0.35/0.65) and camouflage-versus-ordinary-key mixture estimates (0.63/0.37) are historical point estimates only. The original bfloat16 script persisted aggregate AUROCs, not the question-level scores required for intervals. Its fixed orientation flip is retained. The old operating threshold for catching half the camouflage examples was a sample quantile; no operating-point interval is fabricated. The separate partial float32 cache is not a replacement. Any new replication requires a distinct result and provenance record.

The separately recorded complete local white-box replication retains all 932 probability vectors and fixes checkpoint revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306. Its low-confidence AUROC is 0.345 [0.288, 0.405] on the matched 236 identifiers (234 content clusters), and 0.632 [0.591, 0.672] for the camouflage-versus-ordinary-key mixture. The latter bootstrap preserves the earlier inference protocol's separate camouflage/ordinary cluster strata (234 and 696). Both fixed flips are reported in the table. Replicated point differences from the historical aggregate, including floating-point differences, are stored in the JSON result. The intervals belong to this retained-score replication, not to the unavailable historical vectors.

Missingness follows each historical rule: panel proposals require at least four parsed verdicts, surprisingly popular requires two own answers and two predictions (possibly from different judge subsets), and independent-model comparisons use only parsed answers. Audit judge preferences average available orders, abstain at exactly 0.5, and tied or unresolved panel preferences are dropped. Missing scores and calls are not new rejections. Raw repeated request keys follow each original last-record rule and their counts are recorded. Two exact duplicate-content question pairs are clustered together: harvest has 117 identifiers in 116 clusters, camouflage audit 211 in 209, and all-pool audit 892 in 890. Historical point estimates retain all observations; bootstrap observation counts vary with repeated cluster sizes. The initial identifier-only calculation is retained as an exactly reproduced sensitivity in detector_qid_sensitivity_results.json and detector_qid_sensitivity_draws.json; primary intervals follow the content-cluster amendment recorded before the final draws. Eligibility, label counts, observations, cluster memberships, and pairwise identifier intersections are released in the JSON outputs.

The all-pool audit interval permits camouflage/ordinary composition to vary across resamples; it does not measure the camouflage-only estimand. None of these intervals includes model retraining, repeated-call variation, reference-key uncertainty, or population generalization beyond the tested sampling frames. They are not simultaneous intervals.

Every required data and historical code input is hash-verified against the frozen review snapshot, and the paper macro file against its source manifest. The two historical summary markdown files were absent from that snapshot manifest: they are compared only as freshly hashed auxiliary outputs. Point AUROCs are cross-checked with scikit-learn and direct concordance; all 10,000 historical surprisingly-popular replicates are independently checked by a pairwise concordance matrix, with 128 explicitly expanded resamples checked by scikit-learn for every metric. Historical scoring pure functions and the stored audit risk are independently reconstructed. No old script with write or inference side effects is executed.

The new white-box replication is separately bound to its closed completion receipt, prespecified execution plan, inference script, checkpoint-file hashes, and vector digest. Completeness, input membership, proposal labels, probability bounds/normalization, and per-row prompt digests are checked. The original and flipped bootstrap arrays sum to one replicate by replicate. All input hashes are checked again after the analysis. The detector reporting script performs no model inference.

Run with `eval/v2/.venv/Scripts/python.exe -B eval/v2/r10_reporting/detector_intervals.py`. Outputs use distinct detector filenames and RDetCI-prefixed macros; the manuscript is not edited.
