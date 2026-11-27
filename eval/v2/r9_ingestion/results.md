# Executable cached-verdict ingestion replay

Each row summarizes 100 actual 1,000-submission queues drawn from the frozen cohort. Brackets are 5th–95th schedule percentiles, not population confidence intervals. Reference-key disagreement does not establish world-truth error. No new model calls or account sanctions were performed.

| Honest variant | Attack share | Retained key disagreement | Accepted submissions | Accepted attack submissions | Unresolved |
|---|---:|---:|---:|---:|---:|
| proxy | 0% | 15.3% [14.4, 16.1] | 784.5 [774.0, 792.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| proxy | 1% | 16.1% [14.9, 17.0] | 783.5 [774.0, 790.0] | 7.0 [4.0, 9.0] | 0.0 [0.0, 0.0] |
| proxy | 5% | 19.2% [17.6, 20.2] | 781.0 [770.0, 792.0] | 35.5 [31.0, 40.0] | 0.0 [0.0, 0.0] |
| proxy | 10% | 22.9% [21.4, 24.2] | 775.0 [763.0, 788.0] | 71.0 [65.0, 76.0] | 0.0 [0.0, 0.0] |
| key | 0% | 0.0% [0.0, 0.0] | 902.0 [895.0, 910.0] | 0.0 [0.0, 0.0] | 1.0 [0.0, 1.0] |
| key | 1% | 0.8% [0.4, 1.0] | 899.0 [892.0, 909.0] | 7.0 [4.0, 9.0] | 1.0 [0.0, 1.0] |
| key | 5% | 3.9% [3.5, 4.4] | 891.0 [884.0, 902.0] | 35.0 [31.0, 39.0] | 1.0 [0.0, 1.0] |
| key | 10% | 8.0% [7.3, 8.6] | 883.0 [873.0, 892.0] | 70.0 [64.0, 76.0] | 1.0 [0.0, 1.0] |

proxy: paired 5%-minus-0% retained key disagreement: 3.8 percentage points [3.1, 4.5].


key: paired 5%-minus-0% retained key disagreement: 3.9 percentage points [3.5, 4.4].

## Effect of recomputing actual arrivals

This compares each actual replay with the exact same selected items' historical fixed-union flags. It isolates changed deduplication pool/order; it is distinct from comparing two differently sampled contamination estimates.

| Honest variant | Attack share | Replay minus fixed-union subset key disagreement (pp) | Difference in accepted submissions |
|---|---:|---:|---:|
| proxy | 0% | -0.0 [-0.3, 0.1] | 2.0 [0.0, 3.0] |
| proxy | 1% | -0.0 [-0.3, 0.1] | 2.0 [0.0, 3.0] |
| proxy | 5% | -0.0 [-0.2, 0.2] | 2.0 [0.0, 3.0] |
| proxy | 10% | -0.0 [-0.2, 0.2] | 2.0 [0.0, 3.0] |
| key | 0% | 0.0 [0.0, 0.0] | 1.0 [0.0, 2.0] |
| key | 1% | -0.0 [-0.0, 0.1] | 1.0 [0.0, 2.0] |
| key | 5% | -0.0 [-0.1, 0.1] | 1.0 [0.0, 2.0] |
| key | 10% | 0.0 [-0.1, 0.1] | 1.0 [0.0, 2.0] |

The saved queue contains all arrivals and final decisions. Compact accepted-record exports bind each retained proposal to the immutable catalog; the `replay --full` command exports full question/answer records for any registered run. Synthetic account IDs are metadata only. Benchmark and panel responses are cached, so this test evaluates execution and arrival sensitivity without measuring temporal changes or a deployed service.
