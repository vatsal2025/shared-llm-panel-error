# FTX law + selection

## H7. Correlated-Condorcet law: fit on half A (pairs only), predict ensembles on half B

| pool | size | subsets | mean observed | mean predicted | MAE pp |
|---|---|---|---|---|---|
| labs×cot | 3 | 10 | 87.73 | 85.04 | 2.69 |
| labs×cot | 4 | 5 | 88.33 | 85.78 | 2.55 |
| labs×cot | 5 | 1 | 88.71 | 85.93 | 2.78 |
| gpt-5-4×methods | 3 | 30 | 81.65 | 80.03 | 1.63 |
| gpt-5-4×methods | 4 | 30 | 82.10 | 80.38 | 1.72 |
| gpt-5-4×methods | 5 | 21 | 82.31 | 80.67 | 1.63 |
| gpt-5-4×methods | 6 | 7 | 82.48 | 80.91 | 1.57 |
| gpt-5-4×methods | 7 | 1 | 82.22 | 80.91 | 1.31 |
| deepseek-v3-2×methods | 3 | 30 | 83.37 | 77.09 | 6.34 |
| deepseek-v3-2×methods | 4 | 30 | 84.12 | 78.32 | 5.81 |
| deepseek-v3-2×methods | 5 | 21 | 84.50 | 78.47 | 6.03 |
| deepseek-v3-2×methods | 6 | 7 | 84.76 | 78.73 | 6.02 |
| deepseek-v3-2×methods | 7 | 1 | 85.07 | 78.87 | 6.20 |
| llama-3-3-70b×methods | 3 | 30 | 71.03 | 64.26 | 6.77 |
| llama-3-3-70b×methods | 4 | 30 | 71.46 | 64.83 | 6.63 |
| llama-3-3-70b×methods | 5 | 21 | 71.68 | 64.73 | 6.95 |
| llama-3-3-70b×methods | 6 | 7 | 71.79 | 64.81 | 6.98 |
| llama-3-3-70b×methods | 7 | 1 | 71.76 | 65.07 | 6.69 |

**H7 overall MAE = 4.71pp** over 283 ensemble evaluations (bar ≤ 1.5pp)

## Infinite-ensemble ceilings (law, full data), per benchmark

| benchmark | pool | N | p̄ | ρ | w | observed plurality | predicted N-plurality | ceiling A∞ | oracle (any correct) |
|---|---|---|---|---|---|---|---|---|---|
| anli | labs×cot | 24 | 73.3 | 0.432 | 0.59 | 79.2 | 79.0 | 82.8 | 91.7 |
| bbh | labs×cot | 24 | 91.7 | 0.701 | 1.00 | 91.7 | 93.0 | 92.5 | 95.8 |
| commonsenseqa | labs×cot | 23 | 71.3 | 0.692 | 0.90 | 73.9 | 71.2 | 73.7 | 82.6 |
| gpqa_diamond | labs×cot | 21 | 80.0 | 0.202 | 0.67 | 90.5 | 89.7 | 94.8 | 100.0 |
| gsm8k | labs×cot | 24 | 100.0 | 0.000 | 0.50 | 100.0 | 100.0 | 100.0 | 100.0 |
| livebench | labs×cot | 21 | 70.5 | 0.391 | 0.20 | 83.3 | 83.2 | 90.1 | 95.2 |
| math500 | labs×cot | 45 | 96.0 | 0.205 | 0.00 | 100.0 | 99.7 | 100.0 | 100.0 |
| mmlu | labs×cot | 23 | 70.4 | 0.553 | 0.83 | 76.1 | 73.4 | 73.3 | 87.0 |
| mmlu_pro | labs×cot | 32 | 79.4 | 0.446 | 0.91 | 87.5 | 82.8 | 83.3 | 93.8 |
| musr | labs×cot | 20 | 75.0 | 0.374 | 0.82 | 85.0 | 79.6 | 84.5 | 95.0 |

## H8 (law) — insufficient complete questions (0)

## H8 (law) — insufficient complete questions (0)

## H8 (empirical) — insufficient complete questions (0)
