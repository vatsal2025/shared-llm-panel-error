# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=subject: fit n=2188, test n=2200
fitted panel-vs-proxy logit shift delta=-1.00 (split A, max likelihood)
fitted mixing law on split A (n=2188): mass with panel-rate>0.5 = 3.50%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1831 | 0.1% | 0.0% |
| 1 | 216 | 2.7% | 4.2% |
| 2 | 76 | 12.4% | 21.1% |
| 3 | 35 | 36.2% | 42.9% |
| 4 | 42 | 78.4% | 78.6% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 57.9% | 62.3% |
| 3 | 57.9% | 63.5% |
| 5 | 58.0% | 62.3% |
k->inf limit (s>=3): 61.6%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 4.1%; independent-error k=5 majority = 0.06% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.01% | 0.1% | 0.0% |
| 1 | 3.56% | 2.7% | 4.2% |
| 2 | 7.94% | 12.4% | 21.1% |
| 3 | 11.22% | 36.2% | 42.9% |
| 4 | 13.47% | 78.4% | 78.6% |