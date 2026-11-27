# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=subject: fit n=2162, test n=2226
fitted panel-vs-proxy logit shift delta=-1.00 (split A, max likelihood)
fitted mixing law on split A (n=2162): mass with panel-rate>0.5 = 4.52%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1888 | 0.1% | 0.0% |
| 1 | 201 | 3.0% | 2.0% |
| 2 | 74 | 15.8% | 14.9% |
| 3 | 27 | 38.2% | 22.2% |
| 4 | 36 | 73.9% | 91.7% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 56.5% | 64.4% |
| 3 | 56.0% | 65.7% |
| 5 | 56.0% | 61.9% |
k->inf limit (s>=3): 64.7%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 3.4%; independent-error k=5 majority = 0.04% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.01% | 0.1% | 0.0% |
| 1 | 3.52% | 3.0% | 2.0% |
| 2 | 7.50% | 15.8% | 14.9% |
| 3 | 10.50% | 38.2% | 22.2% |
| 4 | 12.93% | 73.9% | 91.7% |