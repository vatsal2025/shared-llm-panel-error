# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=subject: fit n=2184, test n=2204
fitted panel-vs-proxy logit shift delta=-1.25 (split A, max likelihood)
fitted mixing law on split A (n=2184): mass with panel-rate>0.5 = 3.31%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1817 | 0.0% | 0.1% |
| 1 | 226 | 1.6% | 5.3% |
| 2 | 80 | 8.8% | 20.0% |
| 3 | 39 | 33.7% | 38.5% |
| 4 | 42 | 76.3% | 81.0% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 55.3% | 64.2% |
| 3 | 55.8% | 63.5% |
| 5 | 56.3% | 60.5% |
k->inf limit (s>=3): 60.8%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 4.5%; independent-error k=5 majority = 0.09% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.01% | 0.0% | 0.1% |
| 1 | 3.35% | 1.6% | 5.3% |
| 2 | 7.67% | 8.8% | 20.0% |
| 3 | 10.77% | 33.7% | 38.5% |
| 4 | 12.83% | 76.3% | 81.0% |