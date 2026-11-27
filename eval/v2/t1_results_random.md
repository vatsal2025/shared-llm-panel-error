# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=random: fit n=2194, test n=2194
fitted panel-vs-proxy logit shift delta=-1.00 (split A, max likelihood)
fitted mixing law on split A (n=2194): mass with panel-rate>0.5 = 2.50%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1813 | 0.1% | 0.0% |
| 1 | 203 | 2.4% | 5.9% |
| 2 | 94 | 14.1% | 19.1% |
| 3 | 40 | 35.3% | 45.0% |
| 4 | 44 | 76.8% | 79.5% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 58.1% | 62.9% |
| 3 | 57.6% | 64.5% |
| 5 | 56.8% | 63.1% |
k->inf limit (s>=3): 49.0%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 4.5%; independent-error k=5 majority = 0.09% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.01% | 0.1% | 0.0% |
| 1 | 3.46% | 2.4% | 5.9% |
| 2 | 8.15% | 14.1% | 19.1% |
| 3 | 11.56% | 35.3% | 45.0% |
| 4 | 14.01% | 76.8% | 79.5% |