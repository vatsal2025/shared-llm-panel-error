# FTX law + selection

## H7. Correlated-Condorcet law: fit on half A (pairs only), predict ensembles on half B

| pool | size | subsets | mean observed | mean predicted | MAE pp |
|---|---|---|---|---|---|
| labs×cot | 3 | 10 | 85.55 | 83.37 | 2.18 |
| labs×cot | 4 | 5 | 86.57 | 83.97 | 2.60 |
| labs×cot | 5 | 1 | 87.23 | 84.27 | 2.96 |
| gpt-5-4×methods | 3 | 30 | 84.57 | 83.25 | 1.31 |
| gpt-5-4×methods | 4 | 30 | 84.84 | 83.38 | 1.46 |
| gpt-5-4×methods | 5 | 21 | 85.09 | 83.59 | 1.50 |
| gpt-5-4×methods | 6 | 7 | 85.16 | 83.81 | 1.34 |
| gpt-5-4×methods | 7 | 1 | 85.14 | 83.74 | 1.39 |
| gpt-5-4×samples | 3 | 10 | 77.21 | 78.51 | 1.30 |
| gpt-5-4×samples | 4 | 5 | 77.54 | 79.02 | 1.48 |
| gpt-5-4×samples | 5 | 1 | 77.48 | 78.82 | 1.34 |
| deepseek-v3-2×methods | 3 | 30 | 86.11 | 84.01 | 2.10 |
| deepseek-v3-2×methods | 4 | 30 | 86.43 | 84.03 | 2.40 |
| deepseek-v3-2×methods | 5 | 21 | 86.84 | 84.30 | 2.53 |
| deepseek-v3-2×methods | 6 | 7 | 86.99 | 84.51 | 2.48 |
| deepseek-v3-2×methods | 7 | 1 | 87.14 | 84.33 | 2.81 |
| deepseek-v3-2×samples | 3 | 10 | 83.69 | 82.30 | 1.39 |
| deepseek-v3-2×samples | 4 | 5 | 84.11 | 82.66 | 1.45 |
| deepseek-v3-2×samples | 5 | 1 | 84.55 | 82.77 | 1.78 |
| kimi-k2-6×methods | 3 | 30 | 88.71 | 87.44 | 1.28 |
| kimi-k2-6×methods | 4 | 30 | 88.88 | 87.47 | 1.42 |
| kimi-k2-6×methods | 5 | 21 | 89.08 | 87.52 | 1.57 |
| kimi-k2-6×methods | 6 | 7 | 89.11 | 87.52 | 1.59 |
| kimi-k2-6×methods | 7 | 1 | 89.31 | 87.51 | 1.80 |
| kimi-k2-6×samples | 3 | 10 | 88.05 | 86.52 | 1.53 |
| kimi-k2-6×samples | 4 | 5 | 88.31 | 86.53 | 1.77 |
| kimi-k2-6×samples | 5 | 1 | 88.64 | 87.14 | 1.50 |
| mai-thinking-1×methods | 3 | 30 | 82.04 | 78.68 | 3.36 |
| mai-thinking-1×methods | 4 | 30 | 82.68 | 78.81 | 3.87 |
| mai-thinking-1×methods | 5 | 21 | 83.19 | 79.12 | 4.08 |
| mai-thinking-1×methods | 6 | 7 | 83.48 | 79.18 | 4.30 |
| mai-thinking-1×methods | 7 | 1 | 83.85 | 79.17 | 4.68 |
| mai-thinking-1×samples | 3 | 10 | 76.30 | 70.72 | 5.58 |
| mai-thinking-1×samples | 4 | 5 | 77.23 | 70.89 | 6.34 |
| mai-thinking-1×samples | 5 | 1 | 77.90 | 71.17 | 6.73 |
| llama-3-3-70b×methods | 3 | 30 | 74.93 | 71.14 | 3.79 |
| llama-3-3-70b×methods | 4 | 30 | 75.51 | 71.48 | 4.03 |
| llama-3-3-70b×methods | 5 | 21 | 75.84 | 71.94 | 3.91 |
| llama-3-3-70b×methods | 6 | 7 | 76.06 | 71.92 | 4.14 |
| llama-3-3-70b×methods | 7 | 1 | 76.05 | 71.93 | 4.12 |
| llama-3-3-70b×samples | 3 | 10 | 67.05 | 65.06 | 2.00 |
| llama-3-3-70b×samples | 4 | 5 | 67.16 | 64.99 | 2.17 |
| llama-3-3-70b×samples | 5 | 1 | 67.62 | 65.27 | 2.35 |
| all-configs | 3 | 30 | 83.12 | 80.08 | 3.05 |
| all-configs | 5 | 30 | 83.97 | 80.33 | 3.63 |
| all-configs | 7 | 30 | 83.62 | 79.67 | 3.95 |
| all-configs | 10 | 30 | 84.53 | 80.51 | 4.02 |
| all-configs | 15 | 30 | 84.70 | 80.94 | 3.76 |
| all-configs | 20 | 30 | 84.95 | 81.31 | 3.64 |
| all-configs | 25 | 30 | 84.94 | 81.06 | 3.88 |
| all-configs | 30 | 30 | 84.98 | 81.18 | 3.80 |
| all-configs | 40 | 1 | 84.86 | 81.43 | 3.43 |

**H7 overall MAE = 2.91pp** over 782 ensemble evaluations (bar ≤ 1.5pp)

## Infinite-ensemble ceilings (law, full data), per benchmark

| benchmark | pool | N | p̄ | ρ | w | observed plurality | predicted N-plurality | ceiling A∞ | oracle (any correct) |
|---|---|---|---|---|---|---|---|---|---|
| aime | labs×cot | 60 | 55.3 | 0.407 | 0.03 | 78.3 | 75.1 | 90.4 | 91.7 |
| anli | labs×cot | 300 | 73.5 | 0.479 | 0.92 | 77.5 | 75.2 | 77.1 | 91.3 |
| bbh | labs×cot | 398 | 90.8 | 0.519 | 0.90 | 93.7 | 92.0 | 93.0 | 96.5 |
| commonsenseqa | labs×cot | 300 | 81.3 | 0.580 | 0.84 | 83.7 | 82.9 | 84.2 | 92.7 |
| fresh2026 | labs×cot | 63 | 46.7 | 0.413 | 0.05 | 69.1 | 65.2 | 81.5 | 82.5 |
| gpqa_diamond | labs×cot | 197 | 69.3 | 0.339 | 0.67 | 80.2 | 75.2 | 80.7 | 96.4 |
| gsm8k | labs×cot | 300 | 97.1 | 0.539 | 0.91 | 97.7 | 97.6 | 98.0 | 99.0 |
| livebench | labs×cot | 346 | 71.1 | 0.290 | 0.16 | 90.1 | 87.0 | 94.6 | 96.8 |
| math500 | labs×cot | 500 | 90.3 | 0.264 | 0.25 | 98.5 | 96.9 | 99.2 | 99.4 |
| mmlu | labs×cot | 300 | 89.6 | 0.576 | 0.89 | 91.4 | 90.9 | 91.5 | 96.7 |
| mmlu_pro | labs×cot | 504 | 80.2 | 0.583 | 0.68 | 85.2 | 83.0 | 84.3 | 91.3 |
| musr | labs×cot | 300 | 63.0 | 0.411 | 0.94 | 66.8 | 66.8 | 67.5 | 88.7 |
| strategyqa | labs×cot | 300 | 82.4 | 0.527 | 1.00 | 84.7 | 83.1 | 84.8 | 93.7 |
| aime | gpt-5-4×samples | 60 | 65.0 | 0.711 | 0.31 | 69.3 | 69.4 | 71.1 | 80.0 |
| anli | gpt-5-4×samples | 100 | 66.2 | 0.947 | 0.99 | 66.0 | 66.4 | 65.8 | 68.0 |
| bbh | gpt-5-4×samples | 100 | 85.0 | 0.876 | 0.96 | 84.5 | 84.7 | 85.2 | 89.0 |
| commonsenseqa | gpt-5-4×samples | 100 | 82.0 | 0.832 | 1.00 | 82.0 | 82.7 | 82.4 | 87.0 |
| fresh2026 | gpt-5-4×samples | 63 | 54.0 | 0.587 | 0.22 | 60.0 | 61.4 | 66.9 | 74.6 |
| gpqa_diamond | gpt-5-4×samples | 100 | 75.6 | 0.721 | 0.78 | 75.0 | 77.2 | 78.0 | 87.0 |
| gsm8k | gpt-5-4×samples | 100 | 95.8 | 0.953 | 1.00 | 96.0 | 95.9 | 95.7 | 96.0 |
| livebench | gpt-5-4×samples | 100 | 72.4 | 0.550 | 0.35 | 78.0 | 78.1 | 81.9 | 88.0 |
| math500 | gpt-5-4×samples | 100 | 91.8 | 0.473 | 0.80 | 93.7 | 94.2 | 94.6 | 99.0 |
| mmlu | gpt-5-4×samples | 100 | 85.0 | 0.900 | 0.97 | 85.0 | 85.9 | 85.0 | 87.0 |
| mmlu_pro | gpt-5-4×samples | 100 | 84.4 | 0.821 | 0.73 | 85.0 | 84.2 | 85.3 | 90.0 |
| musr | gpt-5-4×samples | 100 | 51.2 | 0.705 | 0.98 | 50.0 | 51.0 | 51.3 | 67.0 |
| strategyqa | gpt-5-4×samples | 100 | 82.0 | 0.744 | 1.00 | 84.0 | 82.3 | 82.9 | 88.0 |
| aime | deepseek-v3-2×samples | 60 | 67.7 | 0.617 | 0.16 | 74.8 | 76.2 | 80.0 | 83.3 |
| anli | deepseek-v3-2×samples | 100 | 69.8 | 0.689 | 1.00 | 69.0 | 70.7 | 70.8 | 82.0 |
| bbh | deepseek-v3-2×samples | 100 | 93.6 | 0.935 | 1.00 | 94.0 | 93.8 | 93.7 | 94.0 |
| commonsenseqa | deepseek-v3-2×samples | 100 | 81.6 | 0.689 | 0.93 | 84.5 | 83.0 | 82.9 | 90.0 |
| fresh2026 | deepseek-v3-2×samples | 63 | 58.7 | 0.587 | 0.20 | 66.3 | 67.8 | 71.7 | 81.0 |
| gpqa_diamond | deepseek-v3-2×samples | 100 | 78.6 | 0.663 | 0.75 | 79.5 | 79.5 | 81.1 | 90.0 |
| gsm8k | deepseek-v3-2×samples | 100 | 96.0 | 0.825 | 1.00 | 96.0 | 96.4 | 96.1 | 97.0 |
| livebench | deepseek-v3-2×samples | 100 | 85.0 | 0.578 | 0.33 | 88.7 | 89.5 | 90.9 | 95.0 |
| math500 | deepseek-v3-2×samples | 100 | 96.4 | 0.595 | 0.62 | 98.0 | 97.3 | 97.5 | 98.0 |
| mmlu | deepseek-v3-2×samples | 100 | 85.6 | 0.805 | 0.98 | 87.5 | 85.8 | 85.9 | 89.0 |
| mmlu_pro | deepseek-v3-2×samples | 100 | 85.6 | 0.748 | 0.79 | 87.0 | 86.3 | 86.7 | 92.0 |
| musr | deepseek-v3-2×samples | 100 | 66.6 | 0.651 | 0.96 | 70.0 | 67.3 | 68.0 | 82.0 |
| strategyqa | deepseek-v3-2×samples | 100 | 86.2 | 0.637 | 1.00 | 89.0 | 87.4 | 87.2 | 93.0 |
| aime | kimi-k2-6×samples | 60 | 85.3 | 0.716 | 0.50 | 91.7 | 87.0 | 88.0 | 91.7 |
| anli | kimi-k2-6×samples | 100 | 76.2 | 0.751 | 0.97 | 77.5 | 76.0 | 77.2 | 85.0 |
| bbh | kimi-k2-6×samples | 100 | 92.0 | 0.999 | 1.00 | 92.0 | 92.4 | 91.8 | 92.0 |
| commonsenseqa | kimi-k2-6×samples | 100 | 84.2 | 0.746 | 0.97 | 87.5 | 85.6 | 84.7 | 90.0 |
| fresh2026 | kimi-k2-6×samples | 63 | 78.1 | 0.760 | 0.00 | 83.3 | 84.7 | 93.6 | 85.7 |
| gpqa_diamond | kimi-k2-6×samples | 100 | 83.0 | 0.784 | 1.00 | 88.5 | 83.2 | 83.5 | 90.0 |
| gsm8k | kimi-k2-6×samples | 100 | 95.4 | 0.935 | 0.86 | 95.0 | 94.9 | 95.5 | 96.0 |
| livebench | kimi-k2-6×samples | 100 | 91.2 | 0.725 | 0.74 | 93.0 | 92.0 | 92.0 | 95.0 |
| math500 | kimi-k2-6×samples | 100 | 99.0 | 0.999 | 1.00 | 99.0 | 99.1 | 99.1 | 99.0 |
| mmlu | kimi-k2-6×samples | 100 | 89.6 | 0.845 | 0.91 | 90.0 | 89.4 | 89.8 | 92.0 |
| mmlu_pro | kimi-k2-6×samples | 100 | 88.0 | 0.890 | 0.90 | 88.5 | 88.8 | 88.2 | 90.0 |
| musr | kimi-k2-6×samples | 100 | 70.4 | 0.626 | 0.92 | 72.5 | 71.5 | 72.3 | 84.0 |
| strategyqa | kimi-k2-6×samples | 100 | 88.4 | 0.835 | 1.00 | 89.0 | 89.3 | 88.6 | 92.0 |
| aime | mai-thinking-1×samples | 60 | 39.7 | 0.690 | 0.50 | 55.0 | 42.4 | 43.7 | 55.0 |
| anli | mai-thinking-1×samples | 100 | 61.4 | 0.811 | 1.00 | 61.0 | 60.2 | 62.2 | 69.0 |
| bbh | mai-thinking-1×samples | 100 | 92.2 | 0.593 | 0.96 | 95.0 | 93.3 | 93.4 | 97.0 |
| commonsenseqa | mai-thinking-1×samples | 100 | 80.8 | 0.833 | 0.98 | 81.0 | 81.0 | 81.0 | 86.0 |
| fresh2026 | mai-thinking-1×samples | 63 | 24.4 | 0.584 | 0.25 | 38.1 | 29.3 | 32.5 | 41.3 |
| gpqa_diamond | mai-thinking-1×samples | 100 | 58.8 | 0.635 | 1.00 | 73.5 | 59.2 | 59.8 | 74.0 |
| gsm8k | mai-thinking-1×samples | 100 | 86.6 | 0.301 | 1.00 | 97.0 | 91.2 | 93.2 | 97.0 |
| livebench | mai-thinking-1×samples | 100 | 60.4 | 0.524 | 0.77 | 80.0 | 64.0 | 64.6 | 82.0 |
| math500 | mai-thinking-1×samples | 100 | 83.4 | 0.431 | 0.36 | 91.0 | 89.2 | 92.6 | 96.0 |
| mmlu | mai-thinking-1×samples | 100 | 83.2 | 0.618 | 0.99 | 88.0 | 83.0 | 85.3 | 91.0 |
| mmlu_pro | mai-thinking-1×samples | 100 | 78.8 | 0.673 | 0.93 | 82.5 | 80.3 | 80.2 | 88.0 |
| musr | mai-thinking-1×samples | 100 | 56.0 | 0.685 | 0.97 | 55.0 | 57.3 | 56.3 | 73.0 |
| strategyqa | mai-thinking-1×samples | 100 | 82.6 | 0.685 | 1.00 | 84.0 | 83.1 | 83.7 | 90.0 |
| aime | llama-3-3-70b×samples | 60 | 16.7 | 0.692 | 0.25 | 19.0 | 19.9 | 20.6 | 28.3 |
| anli | llama-3-3-70b×samples | 100 | 71.6 | 0.838 | 0.98 | 71.0 | 72.4 | 72.4 | 79.0 |
| bbh | llama-3-3-70b×samples | 100 | 87.0 | 0.727 | 0.99 | 88.0 | 87.3 | 87.4 | 92.0 |
| commonsenseqa | llama-3-3-70b×samples | 100 | 85.0 | 0.845 | 1.00 | 85.0 | 86.0 | 85.5 | 88.0 |
| fresh2026 | llama-3-3-70b×samples | 63 | 7.3 | 0.255 | 0.36 | 10.0 | 7.2 | 6.7 | 22.2 |
| gpqa_diamond | llama-3-3-70b×samples | 100 | 52.2 | 0.725 | 0.89 | 55.5 | 51.4 | 52.8 | 65.0 |
| gsm8k | llama-3-3-70b×samples | 100 | 94.0 | 0.933 | 1.00 | 94.0 | 94.1 | 93.9 | 95.0 |
| livebench | llama-3-3-70b×samples | 100 | 35.8 | 0.643 | 0.53 | 38.7 | 38.5 | 39.5 | 52.0 |
| math500 | llama-3-3-70b×samples | 100 | 72.6 | 0.749 | 0.57 | 74.2 | 74.1 | 75.4 | 83.0 |
| mmlu | llama-3-3-70b×samples | 100 | 78.2 | 0.857 | 0.95 | 79.0 | 78.6 | 78.3 | 83.0 |
| mmlu_pro | llama-3-3-70b×samples | 100 | 75.6 | 0.773 | 0.70 | 77.5 | 76.2 | 76.9 | 83.0 |
| musr | llama-3-3-70b×samples | 100 | 58.2 | 0.750 | 0.91 | 59.0 | 58.1 | 59.5 | 70.0 |
| strategyqa | llama-3-3-70b×samples | 100 | 85.0 | 0.690 | 1.00 | 84.0 | 85.5 | 86.4 | 92.0 |
| bbh | all-configs | 200 | 89.9 | 0.595 | 0.89 | 94.0 | 91.5 | 91.4 | 97.5 |
| commonsenseqa | all-configs | 300 | 79.6 | 0.517 | 0.80 | 85.2 | 82.0 | 84.1 | 97.0 |
| gpqa_diamond | all-configs | 197 | 69.6 | 0.364 | 0.67 | 86.0 | 78.9 | 80.2 | 98.5 |
| mmlu | all-configs | 300 | 87.7 | 0.545 | 0.88 | 91.2 | 90.0 | 90.3 | 97.3 |
| mmlu_pro | all-configs | 504 | 79.3 | 0.555 | 0.67 | 86.6 | 83.4 | 83.6 | 96.0 |
| musr | all-configs | 300 | 63.0 | 0.390 | 0.94 | 66.8 | 66.0 | 67.5 | 98.3 |

## H8 global selection, objective=law — 3718 questions, 2-fold cross-fitted

- fold0:all: kimi-k2-6/strat_decompose, kimi-k2-6/cot, kimi-k2-6/strat_backward, kimi-k2-6/pot, kimi-k2-6/strat_formal
- fold1:all: kimi-k2-6/cot, kimi-k2-6/strat_backward, kimi-k2-6/strat_formal, kimi-k2-6/strat_decompose, kimi-k2-6/pot

selected 89.21 vs 5-lab CoT plurality 86.69: Δ = +2.52pp [+1.77, +3.29], p = 0.0000  (bar p<0.05, Δ≥+1.0)

## H8 per-benchmark selection, objective=law — 3718 questions, 2-fold cross-fitted

- fold0:aime: kimi-k2-6/cot, kimi-k2-6/strat_backward, deepseek-v3-2/pot, deepseek-v3-2/strat_backward, kimi-k2-6/strat_elimination
- fold0:anli: gpt-5-4/pot, gpt-5-4/strat_decompose, llama-3-3-70b/strat_elimination, llama-3-3-70b/strat_skeptic, deepseek-v3-2/strat_backward
- fold0:bbh: deepseek-v3-2/cot, deepseek-v3-2/strat_elimination, kimi-k2-6/strat_formal, kimi-k2-6/strat_elimination, gpt-5-4/strat_skeptic
- fold0:commonsenseqa: deepseek-v3-2/strat_formal, kimi-k2-6/pot, mai-thinking-1/pot, kimi-k2-6/strat_formal, gpt-5-4/strat_elimination
- fold0:fresh2026: kimi-k2-6/strat_backward, kimi-k2-6/strat_decompose, gpt-5-4/pot, gpt-5-4/strat_backward, kimi-k2-6/pot
- fold0:gpqa_diamond: kimi-k2-6/strat_formal, kimi-k2-6/strat_backward, kimi-k2-6/strat_skeptic, kimi-k2-6/pot, gpt-5-4/strat_elimination
- fold0:gsm8k: gpt-5-4/cot, kimi-k2-6/cot, kimi-k2-6/strat_formal, deepseek-v3-2/cot, kimi-k2-6/pot
- fold0:livebench: kimi-k2-6/strat_backward, kimi-k2-6/cot, kimi-k2-6/strat_elimination, kimi-k2-6/strat_decompose, kimi-k2-6/strat_skeptic
- fold0:math500: kimi-k2-6/cot, kimi-k2-6/strat_formal, deepseek-v3-2/strat_elimination, kimi-k2-6/strat_backward, gpt-5-4/strat_decompose
- fold0:mmlu: kimi-k2-6/cot, gpt-5-4/strat_decompose, kimi-k2-6/strat_decompose, gpt-5-4/pot, kimi-k2-6/pot
- fold0:mmlu_pro: kimi-k2-6/cot, kimi-k2-6/strat_formal, gpt-5-4/strat_formal, kimi-k2-6/strat_skeptic, deepseek-v3-2/strat_decompose
- fold0:musr: kimi-k2-6/strat_formal, deepseek-v3-2/pot, kimi-k2-6/strat_skeptic, kimi-k2-6/strat_backward, mai-thinking-1/strat_decompose
- fold0:strategyqa: kimi-k2-6/pot, llama-3-3-70b/strat_backward, kimi-k2-6/strat_backward, llama-3-3-70b/strat_elimination, gpt-5-4/strat_formal
- fold1:aime: kimi-k2-6/strat_formal, kimi-k2-6/cot, kimi-k2-6/pot, kimi-k2-6/strat_backward, kimi-k2-6/strat_elimination
- fold1:anli: kimi-k2-6/cot, llama-3-3-70b/strat_decompose, llama-3-3-70b/cot, llama-3-3-70b/strat_skeptic, deepseek-v3-2/cot
- fold1:bbh: kimi-k2-6/strat_backward, kimi-k2-6/cot, gpt-5-4/strat_decompose, mai-thinking-1/cot, kimi-k2-6/strat_skeptic
- fold1:commonsenseqa: kimi-k2-6/pot, kimi-k2-6/strat_formal, kimi-k2-6/cot, deepseek-v3-2/strat_backward, gpt-5-4/strat_backward
- fold1:fresh2026: kimi-k2-6/cot, kimi-k2-6/strat_formal, kimi-k2-6/strat_decompose, gpt-5-4/strat_decompose, kimi-k2-6/strat_backward
- fold1:gpqa_diamond: kimi-k2-6/cot, kimi-k2-6/strat_decompose, gpt-5-4/strat_skeptic, gpt-5-4/strat_formal, kimi-k2-6/strat_formal
- fold1:gsm8k: deepseek-v3-2/strat_decompose, deepseek-v3-2/cot, gpt-5-4/cot, mai-thinking-1/strat_backward, deepseek-v3-2/strat_backward
- fold1:livebench: kimi-k2-6/strat_elimination, kimi-k2-6/strat_backward, deepseek-v3-2/strat_backward, kimi-k2-6/cot, kimi-k2-6/strat_skeptic
- fold1:math500: kimi-k2-6/cot, kimi-k2-6/strat_skeptic, kimi-k2-6/strat_backward, kimi-k2-6/strat_elimination, kimi-k2-6/strat_formal
- fold1:mmlu: gpt-5-4/cot, deepseek-v3-2/cot, gpt-5-4/strat_decompose, mai-thinking-1/pot, deepseek-v3-2/pot
- fold1:mmlu_pro: kimi-k2-6/cot, deepseek-v3-2/strat_elimination, kimi-k2-6/strat_elimination, mai-thinking-1/strat_elimination, gpt-5-4/strat_backward
- fold1:musr: deepseek-v3-2/strat_decompose, kimi-k2-6/strat_formal, mai-thinking-1/strat_decompose, kimi-k2-6/pot, kimi-k2-6/strat_skeptic
- fold1:strategyqa: kimi-k2-6/strat_decompose, llama-3-3-70b/strat_formal, kimi-k2-6/strat_formal, gpt-5-4/strat_elimination, kimi-k2-6/pot

selected 89.18 vs 5-lab CoT plurality 86.69: Δ = +2.49pp [+1.80, +3.21], p = 0.0000  (bar p<0.05, Δ≥+1.0)

## H8 global selection, objective=empirical — 3718 questions, 2-fold cross-fitted

- fold0:all: kimi-k2-6/strat_decompose, kimi-k2-6/pot, deepseek-v3-2/pot, kimi-k2-6/strat_skeptic, mai-thinking-1/cot
- fold1:all: kimi-k2-6/cot, kimi-k2-6/strat_decompose, kimi-k2-6/pot, llama-3-3-70b/strat_decompose, gpt-5-4/strat_elimination

selected 88.89 vs 5-lab CoT plurality 86.69: Δ = +2.20pp [+1.50, +2.91], p = 0.0000  (bar p<0.05, Δ≥+1.0)
