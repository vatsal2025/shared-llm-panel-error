# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=subject: fit n=2124, test n=2264
fitted panel-vs-proxy logit shift delta=-1.25 (split A, max likelihood)
fitted mixing law on split A (n=2124): mass with panel-rate>0.5 = 1.86%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1848 | 0.0% | 0.0% |
| 1 | 219 | 1.6% | 5.9% |
| 2 | 97 | 7.8% | 24.7% |
| 3 | 49 | 23.1% | 49.0% |
| 4 | 51 | 76.1% | 78.4% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 53.5% | 63.2% |
| 3 | 51.8% | 64.9% |
| 5 | 50.4% | 64.0% |
k->inf limit (s>=3): 43.5%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 5.1%; independent-error k=5 majority = 0.12% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.01% | 0.0% | 0.0% |
| 1 | 2.85% | 1.6% | 5.9% |
| 2 | 7.25% | 7.8% | 24.7% |
| 3 | 10.67% | 23.1% | 49.0% |
| 4 | 13.03% | 76.1% | 78.4% |