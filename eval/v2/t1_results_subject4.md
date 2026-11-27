# T1 latent-misconception model, out-of-sample test
items (Redux-ok, all 9 models answered): 4388
split=subject: fit n=2146, test n=2242
fitted panel-vs-proxy logit shift delta=-1.00 (split A, max likelihood)
fitted mixing law on split A (n=2146): mass with panel-rate>0.5 = 2.62%

## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B
| s | n | predicted k=5 | observed k=5 |
|---|---|---|---|
| 0 | 1861 | 0.1% | 0.1% |
| 1 | 190 | 2.1% | 4.7% |
| 2 | 89 | 9.8% | 22.5% |
| 3 | 47 | 31.8% | 48.9% |
| 4 | 55 | 77.4% | 78.2% |

## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets
| k | predicted | observed |
|---|---|---|
| 1 | 54.9% | 64.1% |
| 3 | 54.2% | 65.6% |
| 5 | 54.1% | 64.7% |
k->inf limit (s>=3): 58.7%

## Prediction 3 (independence null): same selection under item-independent errors
mean per-model rate of picking c*: 4.9%; independent-error k=5 majority = 0.11% for every s (no amplification)

## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta=-0.75
| s | predicted under difficulty-only | latent-misconception | observed |
|---|---|---|---|
| 0 | 0.01% | 0.1% | 0.1% |
| 1 | 2.66% | 2.1% | 4.7% |
| 2 | 6.66% | 9.8% | 22.5% |
| 3 | 10.07% | 31.8% | 48.9% |
| 4 | 12.66% | 77.4% | 78.2% |