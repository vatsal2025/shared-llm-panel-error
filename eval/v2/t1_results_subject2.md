# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=subject: fit n=2168, test n=2220
fitted panel-vs-proxy logit shift delta=-1.25 (split A, max likelihood)
fitted mixing law on split A (n=2168): mass with panel-rate>0.5 = 1.62%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1793 | 0.0% | 0.1% |
| 1 | 215 | 1.4% | 5.6% |
| 2 | 103 | 9.9% | 20.4% |
| 3 | 52 | 28.4% | 44.2% |
| 4 | 57 | 69.9% | 86.0% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 52.0% | 64.6% |
| 3 | 50.2% | 66.3% |
| 5 | 49.0% | 66.1% |
k->inf limit (s>=3): 40.6%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 5.5%; independent-error k=5 majority = 0.16% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.00% | 0.0% | 0.1% |
| 1 | 2.64% | 1.4% | 5.6% |
| 2 | 6.92% | 9.9% | 20.4% |
| 3 | 10.30% | 28.4% | 44.2% |
| 4 | 12.80% | 69.9% | 86.0% |