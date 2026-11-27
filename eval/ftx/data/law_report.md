# FTX law + selection

## H7. Correlated-Condorcet law: fit on half A (pairs only), predict ensembles on half B

| pool | size | subsets | mean observed | mean predicted | MAE pp |
|---|---|---|---|---|---|
| labs×cot | 3 | 10 | 85.55 | 83.64 | 1.90 |
| labs×cot | 4 | 5 | 86.57 | 84.46 | 2.12 |
| labs×cot | 5 | 1 | 87.23 | 85.25 | 1.98 |
| gpt-5-4×methods | 3 | 30 | 84.55 | 83.25 | 1.30 |
| gpt-5-4×methods | 4 | 30 | 84.80 | 83.39 | 1.41 |
| gpt-5-4×methods | 5 | 21 | 85.09 | 83.71 | 1.38 |
| gpt-5-4×methods | 6 | 7 | 85.16 | 83.77 | 1.39 |
| gpt-5-4×methods | 7 | 1 | 85.14 | 83.97 | 1.17 |
| gpt-5-4×samples | 3 | 10 | 77.21 | 78.64 | 1.43 |
| gpt-5-4×samples | 4 | 5 | 77.54 | 78.82 | 1.28 |
| gpt-5-4×samples | 5 | 1 | 77.48 | 78.98 | 1.51 |
| deepseek-v3-2×methods | 3 | 30 | 86.04 | 83.83 | 2.21 |
| deepseek-v3-2×methods | 4 | 30 | 86.42 | 84.13 | 2.28 |
| deepseek-v3-2×methods | 5 | 21 | 86.84 | 84.48 | 2.36 |
| deepseek-v3-2×methods | 6 | 7 | 86.99 | 84.66 | 2.33 |
| deepseek-v3-2×methods | 7 | 1 | 87.14 | 84.74 | 2.40 |
| deepseek-v3-2×samples | 3 | 10 | 83.69 | 82.36 | 1.33 |
| deepseek-v3-2×samples | 4 | 5 | 84.11 | 82.53 | 1.58 |
| deepseek-v3-2×samples | 5 | 1 | 84.55 | 82.72 | 1.82 |
| kimi-k2-6×methods | 3 | 30 | 88.72 | 87.46 | 1.26 |
| kimi-k2-6×methods | 4 | 30 | 88.83 | 87.42 | 1.41 |
| kimi-k2-6×methods | 5 | 21 | 89.08 | 87.56 | 1.52 |
| kimi-k2-6×methods | 6 | 7 | 89.11 | 87.64 | 1.47 |
| kimi-k2-6×methods | 7 | 1 | 89.31 | 87.77 | 1.54 |
| kimi-k2-6×samples | 3 | 10 | 88.05 | 86.57 | 1.48 |
| kimi-k2-6×samples | 4 | 5 | 88.31 | 86.54 | 1.77 |
| kimi-k2-6×samples | 5 | 1 | 88.64 | 86.78 | 1.85 |
| mai-thinking-1×methods | 3 | 30 | 82.03 | 78.62 | 3.41 |
| mai-thinking-1×methods | 4 | 30 | 82.66 | 78.84 | 3.81 |
| mai-thinking-1×methods | 5 | 21 | 83.19 | 79.18 | 4.01 |
| mai-thinking-1×methods | 6 | 7 | 83.48 | 79.30 | 4.18 |
| mai-thinking-1×methods | 7 | 1 | 83.85 | 79.22 | 4.63 |
| mai-thinking-1×samples | 3 | 10 | 76.30 | 70.74 | 5.56 |
| mai-thinking-1×samples | 4 | 5 | 77.23 | 70.96 | 6.27 |
| mai-thinking-1×samples | 5 | 1 | 77.90 | 71.48 | 6.42 |
| llama-3-3-70b×methods | 3 | 30 | 75.00 | 71.64 | 3.37 |
| llama-3-3-70b×methods | 4 | 30 | 75.55 | 71.92 | 3.62 |
| llama-3-3-70b×methods | 5 | 21 | 75.84 | 72.33 | 3.51 |
| llama-3-3-70b×methods | 6 | 7 | 76.06 | 72.47 | 3.59 |
| llama-3-3-70b×methods | 7 | 1 | 76.05 | 72.22 | 3.83 |
| llama-3-3-70b×samples | 3 | 10 | 67.05 | 65.16 | 1.89 |
| llama-3-3-70b×samples | 4 | 5 | 67.16 | 65.06 | 2.10 |
| llama-3-3-70b×samples | 5 | 1 | 67.62 | 64.95 | 2.66 |
| all-configs | 3 | 30 | 82.33 | 79.63 | 2.70 |
| all-configs | 5 | 30 | 83.38 | 79.84 | 3.55 |
| all-configs | 7 | 30 | 84.39 | 80.87 | 3.52 |
| all-configs | 10 | 30 | 84.40 | 80.79 | 3.61 |
| all-configs | 15 | 30 | 84.61 | 81.11 | 3.50 |
| all-configs | 20 | 30 | 85.02 | 81.63 | 3.39 |
| all-configs | 25 | 30 | 84.86 | 81.57 | 3.29 |
| all-configs | 30 | 30 | 85.02 | 81.64 | 3.38 |
| all-configs | 40 | 1 | 84.86 | 81.83 | 3.04 |

**H7 overall MAE = 2.73pp** over 782 ensemble evaluations (bar ≤ 1.5pp)

## Infinite-ensemble ceilings (law, full data), per benchmark

| benchmark | pool | N | p̄ | ρ | w | observed plurality | predicted N-plurality | ceiling A∞ | oracle (any correct) |
|---|---|---|---|---|---|---|---|---|---|
| aime | labs×cot | 60 | 55.3 | 0.284 | 0.03 | 78.3 | 80.2 | 96.3 | 91.7 |
| anli | labs×cot | 300 | 73.5 | 0.471 | 0.92 | 77.5 | 76.8 | 78.0 | 91.3 |
| bbh | labs×cot | 398 | 90.8 | 0.500 | 0.90 | 93.7 | 92.6 | 93.3 | 96.5 |
| commonsenseqa | labs×cot | 300 | 81.3 | 0.580 | 0.84 | 83.7 | 82.5 | 84.2 | 92.7 |
| fresh2026 | labs×cot | 63 | 46.7 | 0.284 | 0.05 | 69.1 | 70.5 | 90.3 | 82.5 |
| gpqa_diamond | labs×cot | 197 | 69.3 | 0.311 | 0.67 | 80.2 | 75.6 | 81.5 | 96.4 |
| gsm8k | labs×cot | 300 | 97.1 | 0.533 | 0.91 | 97.7 | 97.3 | 97.8 | 99.0 |
| livebench | labs×cot | 346 | 71.1 | 0.237 | 0.16 | 90.1 | 88.2 | 96.7 | 96.8 |
| math500 | labs×cot | 500 | 90.3 | 0.191 | 0.25 | 98.5 | 97.7 | 99.8 | 99.4 |
| mmlu | labs×cot | 300 | 89.6 | 0.568 | 0.89 | 91.4 | 90.6 | 92.0 | 96.7 |
| mmlu_pro | labs×cot | 504 | 80.2 | 0.568 | 0.68 | 85.2 | 83.1 | 85.1 | 91.3 |
| musr | labs×cot | 300 | 63.0 | 0.404 | 0.94 | 66.8 | 65.7 | 67.6 | 88.7 |
| strategyqa | labs×cot | 300 | 82.4 | 0.523 | 1.00 | 84.7 | 83.5 | 85.4 | 93.7 |
| aime | gpt-5-4×samples | 60 | 65.0 | 0.708 | 0.31 | 69.3 | 70.1 | 71.3 | 80.0 |
| anli | gpt-5-4×samples | 100 | 66.2 | 0.946 | 0.99 | 66.0 | 66.1 | 65.8 | 68.0 |
| bbh | gpt-5-4×samples | 100 | 85.0 | 0.875 | 0.96 | 84.5 | 85.3 | 85.0 | 89.0 |
| commonsenseqa | gpt-5-4×samples | 100 | 82.0 | 0.825 | 1.00 | 82.0 | 81.9 | 82.4 | 87.0 |
| fresh2026 | gpt-5-4×samples | 63 | 54.0 | 0.585 | 0.22 | 60.0 | 63.2 | 67.2 | 74.6 |
| gpqa_diamond | gpt-5-4×samples | 100 | 75.6 | 0.719 | 0.78 | 75.0 | 76.5 | 76.7 | 87.0 |
| gsm8k | gpt-5-4×samples | 100 | 95.8 | 0.950 | 1.00 | 96.0 | 95.7 | 95.9 | 96.0 |
| livebench | gpt-5-4×samples | 100 | 72.4 | 0.550 | 0.35 | 78.0 | 78.9 | 82.1 | 88.0 |
| math500 | gpt-5-4×samples | 100 | 91.8 | 0.457 | 0.80 | 93.7 | 94.7 | 94.7 | 99.0 |
| mmlu | gpt-5-4×samples | 100 | 85.0 | 0.898 | 0.97 | 85.0 | 85.6 | 85.0 | 87.0 |
| mmlu_pro | gpt-5-4×samples | 100 | 84.4 | 0.818 | 0.73 | 85.0 | 84.7 | 85.5 | 90.0 |
| musr | gpt-5-4×samples | 100 | 51.2 | 0.704 | 0.98 | 50.0 | 51.4 | 51.5 | 67.0 |
| strategyqa | gpt-5-4×samples | 100 | 82.0 | 0.743 | 1.00 | 84.0 | 81.9 | 82.8 | 88.0 |
| aime | deepseek-v3-2×samples | 60 | 67.7 | 0.601 | 0.16 | 74.8 | 76.3 | 80.6 | 83.3 |
| anli | deepseek-v3-2×samples | 100 | 69.8 | 0.687 | 1.00 | 69.0 | 70.7 | 70.7 | 82.0 |
| bbh | deepseek-v3-2×samples | 100 | 93.6 | 0.933 | 1.00 | 94.0 | 94.3 | 94.0 | 94.0 |
| commonsenseqa | deepseek-v3-2×samples | 100 | 81.6 | 0.687 | 0.93 | 84.5 | 82.8 | 82.6 | 90.0 |
| fresh2026 | deepseek-v3-2×samples | 63 | 58.7 | 0.583 | 0.20 | 66.3 | 68.1 | 72.8 | 81.0 |
| gpqa_diamond | deepseek-v3-2×samples | 100 | 78.6 | 0.661 | 0.75 | 79.5 | 80.2 | 81.3 | 90.0 |
| gsm8k | deepseek-v3-2×samples | 100 | 96.0 | 0.818 | 1.00 | 96.0 | 96.2 | 96.1 | 97.0 |
| livebench | deepseek-v3-2×samples | 100 | 85.0 | 0.577 | 0.33 | 88.7 | 88.8 | 91.0 | 95.0 |
| math500 | deepseek-v3-2×samples | 100 | 96.4 | 0.569 | 0.62 | 98.0 | 96.8 | 97.7 | 98.0 |
| mmlu | deepseek-v3-2×samples | 100 | 85.6 | 0.798 | 0.98 | 87.5 | 86.6 | 85.7 | 89.0 |
| mmlu_pro | deepseek-v3-2×samples | 100 | 85.6 | 0.741 | 0.79 | 87.0 | 86.5 | 86.8 | 92.0 |
| musr | deepseek-v3-2×samples | 100 | 66.6 | 0.650 | 0.96 | 70.0 | 68.9 | 68.4 | 82.0 |
| strategyqa | deepseek-v3-2×samples | 100 | 86.2 | 0.631 | 1.00 | 89.0 | 87.4 | 87.4 | 93.0 |
| aime | kimi-k2-6×samples | 60 | 85.3 | 0.696 | 0.50 | 91.7 | 87.2 | 88.3 | 91.7 |
| anli | kimi-k2-6×samples | 100 | 76.2 | 0.747 | 0.97 | 77.5 | 77.1 | 76.6 | 85.0 |
| bbh | kimi-k2-6×samples | 100 | 92.0 | 0.999 | 1.00 | 92.0 | 92.6 | 92.4 | 92.0 |
| commonsenseqa | kimi-k2-6×samples | 100 | 84.2 | 0.738 | 0.97 | 87.5 | 85.3 | 84.9 | 90.0 |
| fresh2026 | kimi-k2-6×samples | 63 | 78.1 | 0.759 | 0.00 | 83.3 | 84.8 | 93.7 | 85.7 |
| gpqa_diamond | kimi-k2-6×samples | 100 | 83.0 | 0.781 | 1.00 | 88.5 | 83.5 | 83.3 | 90.0 |
| gsm8k | kimi-k2-6×samples | 100 | 95.4 | 0.932 | 0.86 | 95.0 | 95.4 | 95.6 | 96.0 |
| livebench | kimi-k2-6×samples | 100 | 91.2 | 0.714 | 0.74 | 93.0 | 91.9 | 92.8 | 95.0 |
| math500 | kimi-k2-6×samples | 100 | 99.0 | 0.999 | 1.00 | 99.0 | 99.1 | 99.0 | 99.0 |
| mmlu | kimi-k2-6×samples | 100 | 89.6 | 0.840 | 0.91 | 90.0 | 89.9 | 90.0 | 92.0 |
| mmlu_pro | kimi-k2-6×samples | 100 | 88.0 | 0.887 | 0.90 | 88.5 | 88.4 | 88.2 | 90.0 |
| musr | kimi-k2-6×samples | 100 | 70.4 | 0.622 | 0.92 | 72.5 | 72.2 | 72.3 | 84.0 |
| strategyqa | kimi-k2-6×samples | 100 | 88.4 | 0.834 | 1.00 | 89.0 | 88.0 | 88.7 | 92.0 |
| aime | mai-thinking-1×samples | 60 | 39.7 | 0.687 | 0.50 | 55.0 | 42.7 | 43.7 | 55.0 |
| anli | mai-thinking-1×samples | 100 | 61.4 | 0.810 | 1.00 | 61.0 | 61.4 | 61.0 | 69.0 |
| bbh | mai-thinking-1×samples | 100 | 92.2 | 0.584 | 0.96 | 95.0 | 93.5 | 93.3 | 97.0 |
| commonsenseqa | mai-thinking-1×samples | 100 | 80.8 | 0.832 | 0.98 | 81.0 | 81.2 | 81.1 | 86.0 |
| fresh2026 | mai-thinking-1×samples | 63 | 24.4 | 0.580 | 0.25 | 38.1 | 28.9 | 31.6 | 41.3 |
| gpqa_diamond | mai-thinking-1×samples | 100 | 58.8 | 0.633 | 1.00 | 73.5 | 58.6 | 59.3 | 74.0 |
| gsm8k | mai-thinking-1×samples | 100 | 86.6 | 0.274 | 1.00 | 97.0 | 90.6 | 94.0 | 97.0 |
| livebench | mai-thinking-1×samples | 100 | 60.4 | 0.524 | 0.77 | 80.0 | 63.5 | 64.3 | 82.0 |
| math500 | mai-thinking-1×samples | 100 | 83.4 | 0.430 | 0.36 | 91.0 | 89.1 | 92.9 | 96.0 |
| mmlu | mai-thinking-1×samples | 100 | 83.2 | 0.608 | 0.99 | 88.0 | 83.9 | 84.5 | 91.0 |
| mmlu_pro | mai-thinking-1×samples | 100 | 78.8 | 0.671 | 0.93 | 82.5 | 79.7 | 80.0 | 88.0 |
| musr | mai-thinking-1×samples | 100 | 56.0 | 0.684 | 0.97 | 55.0 | 56.4 | 56.7 | 73.0 |
| strategyqa | mai-thinking-1×samples | 100 | 82.6 | 0.681 | 1.00 | 84.0 | 82.7 | 83.5 | 90.0 |
| aime | llama-3-3-70b×samples | 60 | 16.7 | 0.678 | 0.25 | 19.0 | 19.9 | 20.7 | 28.3 |
| anli | llama-3-3-70b×samples | 100 | 71.6 | 0.834 | 0.98 | 71.0 | 72.4 | 72.3 | 79.0 |
| bbh | llama-3-3-70b×samples | 100 | 87.0 | 0.726 | 0.99 | 88.0 | 87.5 | 87.8 | 92.0 |
| commonsenseqa | llama-3-3-70b×samples | 100 | 85.0 | 0.843 | 1.00 | 85.0 | 85.2 | 85.1 | 88.0 |
| fresh2026 | llama-3-3-70b×samples | 63 | 7.3 | 0.230 | 0.36 | 10.0 | 7.7 | 6.5 | 22.2 |
| gpqa_diamond | llama-3-3-70b×samples | 100 | 52.2 | 0.724 | 0.89 | 55.5 | 52.9 | 52.4 | 65.0 |
| gsm8k | llama-3-3-70b×samples | 100 | 94.0 | 0.929 | 1.00 | 94.0 | 95.0 | 93.8 | 95.0 |
| livebench | llama-3-3-70b×samples | 100 | 35.8 | 0.640 | 0.53 | 38.7 | 39.3 | 39.3 | 52.0 |
| math500 | llama-3-3-70b×samples | 100 | 72.6 | 0.749 | 0.57 | 74.2 | 73.3 | 75.2 | 83.0 |
| mmlu | llama-3-3-70b×samples | 100 | 78.2 | 0.854 | 0.95 | 79.0 | 78.0 | 78.5 | 83.0 |
| mmlu_pro | llama-3-3-70b×samples | 100 | 75.6 | 0.773 | 0.70 | 77.5 | 77.1 | 76.9 | 83.0 |
| musr | llama-3-3-70b×samples | 100 | 58.2 | 0.749 | 0.91 | 59.0 | 58.9 | 58.6 | 70.0 |
| strategyqa | llama-3-3-70b×samples | 100 | 85.0 | 0.687 | 1.00 | 84.0 | 86.1 | 86.0 | 92.0 |
| bbh | all-configs | 200 | 89.9 | 0.560 | 0.89 | 94.0 | 92.2 | 91.9 | 97.5 |
| commonsenseqa | all-configs | 300 | 79.6 | 0.503 | 0.80 | 85.2 | 83.9 | 84.9 | 97.0 |
| gpqa_diamond | all-configs | 197 | 69.6 | 0.331 | 0.67 | 86.0 | 80.3 | 81.1 | 98.5 |
| mmlu | all-configs | 300 | 87.7 | 0.535 | 0.88 | 91.2 | 90.9 | 90.2 | 97.3 |
| mmlu_pro | all-configs | 504 | 79.3 | 0.538 | 0.67 | 86.6 | 85.3 | 84.5 | 96.0 |
| musr | all-configs | 300 | 63.0 | 0.382 | 0.94 | 66.8 | 67.2 | 68.3 | 98.3 |

## H8 global selection, objective=law — 3718 questions, 2-fold cross-fitted

- fold0:all: kimi-k2-6/strat_decompose, kimi-k2-6/pot, kimi-k2-6/strat_formal, deepseek-v3-2/pot, gpt-5-4/strat_decompose
- fold1:all: kimi-k2-6/cot, kimi-k2-6/strat_decompose, kimi-k2-6/strat_formal, deepseek-v3-2/strat_elimination, gpt-5-4/strat_elimination

selected 88.69 vs 5-lab CoT plurality 86.69: Δ = +2.00pp [+1.28, +2.75], p = 0.0000  (bar p<0.05, Δ≥+1.0)

## H8 per-benchmark selection, objective=law — 3718 questions, 2-fold cross-fitted

- fold0:aime: kimi-k2-6/cot, kimi-k2-6/strat_backward, deepseek-v3-2/pot, gpt-5-4/cot, kimi-k2-6/strat_skeptic
- fold0:anli: gpt-5-4/pot, llama-3-3-70b/strat_elimination, kimi-k2-6/pot, gpt-5-4/strat_decompose, llama-3-3-70b/strat_backward
- fold0:bbh: deepseek-v3-2/cot, kimi-k2-6/cot, deepseek-v3-2/strat_formal, gpt-5-4/strat_formal, mai-thinking-1/pot
- fold0:commonsenseqa: deepseek-v3-2/strat_formal, kimi-k2-6/strat_formal, mai-thinking-1/strat_elimination, gpt-5-4/strat_elimination, kimi-k2-6/strat_elimination
- fold0:fresh2026: kimi-k2-6/strat_backward, kimi-k2-6/strat_elimination, kimi-k2-6/strat_formal, gpt-5-4/pot, deepseek-v3-2/strat_elimination
- fold0:gpqa_diamond: kimi-k2-6/strat_formal, kimi-k2-6/strat_skeptic, gpt-5-4/strat_decompose, gpt-5-4/strat_elimination, deepseek-v3-2/strat_skeptic
- fold0:gsm8k: gpt-5-4/cot, mai-thinking-1/cot, kimi-k2-6/strat_elimination, kimi-k2-6/pot, llama-3-3-70b/cot
- fold0:livebench: kimi-k2-6/strat_backward, kimi-k2-6/cot, kimi-k2-6/strat_decompose, mai-thinking-1/strat_decompose, gpt-5-4/strat_elimination
- fold0:math500: kimi-k2-6/cot, kimi-k2-6/strat_formal, gpt-5-4/strat_decompose, kimi-k2-6/strat_backward, mai-thinking-1/strat_decompose
- fold0:mmlu: kimi-k2-6/cot, kimi-k2-6/strat_skeptic, gpt-5-4/strat_decompose, gpt-5-4/strat_elimination, deepseek-v3-2/strat_elimination
- fold0:mmlu_pro: kimi-k2-6/cot, kimi-k2-6/strat_formal, gpt-5-4/strat_formal, gpt-5-4/strat_backward, deepseek-v3-2/strat_formal
- fold0:musr: kimi-k2-6/strat_formal, kimi-k2-6/cot, deepseek-v3-2/pot, mai-thinking-1/strat_decompose, kimi-k2-6/pot
- fold0:strategyqa: kimi-k2-6/pot, llama-3-3-70b/strat_backward, kimi-k2-6/strat_backward, deepseek-v3-2/strat_elimination, deepseek-v3-2/pot
- fold1:aime: kimi-k2-6/strat_formal, kimi-k2-6/cot, kimi-k2-6/strat_backward, kimi-k2-6/pot, kimi-k2-6/strat_elimination
- fold1:anli: kimi-k2-6/cot, llama-3-3-70b/strat_decompose, llama-3-3-70b/strat_skeptic, llama-3-3-70b/strat_formal, gpt-5-4/strat_backward
- fold1:bbh: kimi-k2-6/strat_backward, kimi-k2-6/strat_formal, kimi-k2-6/pot, mai-thinking-1/strat_elimination, deepseek-v3-2/strat_formal
- fold1:commonsenseqa: kimi-k2-6/pot, mai-thinking-1/cot, llama-3-3-70b/strat_backward, gpt-5-4/strat_backward, kimi-k2-6/strat_elimination
- fold1:fresh2026: kimi-k2-6/cot, kimi-k2-6/strat_formal, kimi-k2-6/strat_skeptic, gpt-5-4/strat_decompose, deepseek-v3-2/strat_skeptic
- fold1:gpqa_diamond: kimi-k2-6/cot, kimi-k2-6/strat_decompose, gpt-5-4/strat_formal, deepseek-v3-2/strat_backward, kimi-k2-6/strat_backward
- fold1:gsm8k: deepseek-v3-2/strat_decompose, deepseek-v3-2/cot, gpt-5-4/cot, deepseek-v3-2/pot, kimi-k2-6/strat_elimination
- fold1:livebench: kimi-k2-6/strat_elimination, kimi-k2-6/strat_backward, kimi-k2-6/strat_skeptic, llama-3-3-70b/strat_elimination, kimi-k2-6/strat_decompose
- fold1:math500: kimi-k2-6/cot, kimi-k2-6/strat_backward, deepseek-v3-2/strat_elimination, deepseek-v3-2/strat_backward, kimi-k2-6/strat_formal
- fold1:mmlu: gpt-5-4/cot, deepseek-v3-2/strat_backward, kimi-k2-6/cot, kimi-k2-6/strat_elimination, kimi-k2-6/pot
- fold1:mmlu_pro: kimi-k2-6/cot, gpt-5-4/strat_skeptic, kimi-k2-6/strat_decompose, gpt-5-4/strat_backward, deepseek-v3-2/cot
- fold1:musr: deepseek-v3-2/strat_decompose, kimi-k2-6/strat_elimination, deepseek-v3-2/strat_formal, gpt-5-4/strat_formal, mai-thinking-1/strat_decompose
- fold1:strategyqa: kimi-k2-6/strat_decompose, kimi-k2-6/cot, deepseek-v3-2/pot, llama-3-3-70b/strat_formal, kimi-k2-6/strat_formal

selected 88.57 vs 5-lab CoT plurality 86.69: Δ = +1.88pp [+1.21, +2.58], p = 0.0000  (bar p<0.05, Δ≥+1.0)

## H8 global selection, objective=empirical — 3718 questions, 2-fold cross-fitted

- fold0:all: kimi-k2-6/strat_decompose, kimi-k2-6/pot, deepseek-v3-2/pot, kimi-k2-6/strat_skeptic, mai-thinking-1/cot
- fold1:all: kimi-k2-6/cot, kimi-k2-6/strat_decompose, kimi-k2-6/pot, llama-3-3-70b/strat_decompose, gpt-5-4/strat_elimination

selected 88.89 vs 5-lab CoT plurality 86.69: Δ = +2.20pp [+1.50, +2.91], p = 0.0000  (bar p<0.05, Δ≥+1.0)
