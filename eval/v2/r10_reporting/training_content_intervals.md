The content-cluster sensitivity retains every eligible record and preserves each original pooled point estimate. Each bootstrap draw resamples seeds and exact question-plus-ordered-options clusters, using sum/count cells so a two-record cluster contributes both records. Cluster order follows first appearance on the original sorted-qid axis.

| Existing macro | Records | Qids / contents | Original interval and point | Content-cluster interval and unchanged point | Merge required |
| --- | ---: | ---: | --- | --- | --- |
| `QTrOrig` | 825 | 236 / 234 | $+6.4$ [1.8,11.7] | $+6.4$ [1.8,11.6] | True |
| `QTrPqa` | 293 | 82 / 82 | $+2.2$ [-0.8,5.4] | $+2.2$ [-0.8,5.4] | False |
| `GTrOrig` | 825 | 236 / 234 | $-27.7$ [-32.5,-22.9] | $-27.7$ [-32.3,-23.2] | True |
| `GTrPqa` | 293 | 82 / 82 | $-6.5$ [-9.4,-4.0] | $-6.5$ [-9.4,-4.0] | False |
| `PTrQs` | 825 | 236 / 234 | $+19.8$ [15.6,24.2] | $+19.8$ [15.5,24.2] | True |
| `PUnOrig` | 355 | 196 / 194 | $-0.7$ [-3.8,2.3] | $-0.7$ [-4.0,2.2] | True |
| `SInvQOrig` | 472 | 131 / 131 | $+25.7$ [17.1,33.4] | $+25.7$ [17.1,33.4] | False |
| `SInvQPqa` | 181 | 49 / 49 | $+5.8$ [1.9,10.0] | $+5.8$ [1.9,10.0] | False |
| `SInvQPqan` | 181 | 49 / 49 | $+0.29$ [0.12,0.48] | $+0.29$ [0.12,0.48] | False |
| `RfQOrig` | 280 | 179 / 178 | $+29.0$ [23.2,35.2] | $+29.0$ [23.4,35.5] | True |
| `RfQPqa` | 90 | 63 / 63 | $+6.1$ [1.7,10.9] | $+6.1$ [1.7,10.9] | False |

The inverted-label original and paraphrased subsets have one-to-one content identities (131 and 49). Their complete bootstrap distributions agree with the original qid distributions within numerical tolerance; their historical intervals remain unchanged. Endpoints for which only one member of a globally duplicated content is eligible also keep the original resampling unit count and draw ordering.

The independent sum/count matrix and direct record-multiplicity calculations agree for every draw. Every original displayed result and pure frozen-source bootstrap result is reproduced before the isolated sensitivity is emitted. All original pooled point estimates are preserved; no duplicate record is silently downweighted by replacing a multi-record cluster with a singleton mean.

Only affected comparisons receive new `RTrainContent*` endpoint macros in `numbers_training_sensitivity.tex`. The method was recorded first in `training_content_method.md`; the JSON supplies exact paired records, eligible duplicate groups, numerical intervals, resampling order, checks, and bootstrap-distribution hashes. This is a conditional repeated-content uncertainty sensitivity on cached models and labels. It does not remove train/held-out overlap or establish outcomes under grouped-split training.
