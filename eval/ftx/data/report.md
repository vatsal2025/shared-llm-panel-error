# FTX results

Pool: gpt-5-4, deepseek-v3-2, kimi-k2-6, grok-4, llama-3-3-70b

## 1. Core CoT pool — 5 labs, 3868 questions with all answers present

| benchmark | N | gpt-5-4 | deepseek-v3-2 | kimi-k2-6 | grok-4 | llama-3-3-70b | plurality | oracle | mean φ | n_eff [95% CI] | all-wrong obs | indep. exp | excess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 3868 | 80.6 | 84.7 | 88.1 | 87.2 | 72.4 | 88.4 | 95.3 | 0.459 | 1.76 [1.71, 1.82] | 4.65% | 0.0124% | 375× |
| ALL-classic | 1500 | 84.1 | 85.8 | 86.8 | 85.9 | 84.7 | 88.2 | 95.3 | 0.532 | 1.60 [1.52, 1.69] | 4.73% | 0.0064% | 738× |
| ALL-modern | 2368 | 78.4 | 84.0 | 89.0 | 88.1 | 64.5 | 88.6 | 95.4 | 0.431 | 1.84 [1.78, 1.91] | 4.60% | 0.0161% | 286× |
| aime | 60 | 68.3 | 58.3 | 91.7 | 96.7 | 15.0 | 91.2 | 96.7 | 0.361 | 2.05 [1.80, 2.28] | 3.33% | 0.0312% | 107× |
| anli | 300 | 72.0 | 76.7 | 78.0 | 77.7 | 76.3 | 78.7 | 92.7 | 0.465 | 1.75 [1.60, 1.94] | 7.33% | 0.0760% | 97× |
| bbh | 398 | 87.2 | 93.0 | 94.0 | 92.7 | 86.9 | 93.7 | 95.7 | 0.550 | 1.56 [1.39, 1.81] | 4.27% | 0.0005% | 8254× |
| commonsenseqa | 300 | 80.7 | 80.3 | 81.7 | 77.7 | 81.3 | 84.2 | 93.0 | 0.544 | 1.58 [1.44, 1.73] | 7.00% | 0.0291% | 241× |
| fresh2026 | 63 | 55.6 | 63.5 | 79.4 | 90.5 | 6.3 | 79.4 | 93.7 | 0.423 | 1.86 [1.64, 2.10] | 6.35% | 0.2986% | 21× |
| gpqa_diamond | 197 | 72.6 | 78.2 | 84.8 | 86.8 | 51.8 | 84.5 | 98.0 | 0.328 | 2.16 [1.93, 2.42] | 2.03% | 0.0580% | 35× |
| gsm8k | 300 | 97.7 | 97.3 | 97.7 | 95.7 | 96.7 | 97.8 | 99.3 | 0.495 | 1.68 [1.35, 2.28] | 0.67% | 0.0000% | 317896× |
| livebench | 346 | 68.8 | 84.4 | 92.2 | 94.2 | 42.5 | 93.6 | 96.8 | 0.296 | 2.29 [2.07, 2.60] | 3.18% | 0.0126% | 252× |
| math500 | 500 | 95.4 | 96.4 | 98.8 | 98.6 | 76.0 | 98.9 | 99.4 | 0.275 | 2.38 [2.00, 2.96] | 0.60% | 0.0000% | 89861× |
| mmlu | 300 | 91.0 | 90.0 | 91.7 | 89.0 | 85.7 | 92.2 | 96.3 | 0.563 | 1.54 [1.40, 1.77] | 3.67% | 0.0012% | 3101× |
| mmlu_pro | 504 | 81.5 | 81.9 | 86.5 | 83.7 | 71.6 | 85.4 | 91.7 | 0.594 | 1.48 [1.39, 1.59] | 8.33% | 0.0208% | 402× |
| musr | 300 | 54.7 | 68.0 | 70.7 | 63.3 | 59.7 | 68.5 | 91.3 | 0.345 | 2.10 [1.91, 2.32] | 8.67% | 0.6293% | 14× |
| strategyqa | 300 | 79.3 | 84.7 | 85.0 | 89.3 | 83.7 | 88.0 | 95.0 | 0.522 | 1.62 [1.47, 1.84] | 5.00% | 0.0083% | 604× |

## 2. Pairwise error correlation vs pair accuracy (Kim et al. 2025 test, on our pool)

| pair | same lab | φ | mean acc | P(same wrong answer \| both wrong) |
|---|---|---|---|---|
| gpt-5-4 – deepseek-v3-2 | no | 0.521 | 82.7 | 67.6% |
| gpt-5-4 – kimi-k2-6 | no | 0.536 | 84.4 | 68.9% |
| gpt-5-4 – grok-4 | no | 0.445 | 83.9 | 70.3% |
| gpt-5-4 – llama-3-3-70b | no | 0.424 | 76.5 | 56.1% |
| deepseek-v3-2 – kimi-k2-6 | no | 0.575 | 86.4 | 73.9% |
| deepseek-v3-2 – grok-4 | no | 0.503 | 86.0 | 76.7% |
| deepseek-v3-2 – llama-3-3-70b | no | 0.412 | 78.5 | 59.5% |
| kimi-k2-6 – grok-4 | no | 0.636 | 87.7 | 75.9% |
| kimi-k2-6 – llama-3-3-70b | no | 0.349 | 80.2 | 64.0% |
| grok-4 – llama-3-3-70b | no | 0.292 | 79.8 | 66.2% |

Correlation between pair accuracy and pair φ across 10 pairs: r = 0.783

## 3. Pool-size curve (subsets; at most 60 random per size)

| k | subsets | mean plurality | mean n_eff | n_eff / k |
|---|---|---|---|---|
| 1 | 5 | 82.61 | 1.00 | 1.00 |
| 2 | 10 | 82.84 | 1.37 | 0.68 |
| 3 | 10 | 86.76 | 1.56 | 0.52 |
| 4 | 5 | 87.61 | 1.68 | 0.42 |
| 5 | 1 | 88.44 | 1.76 | 0.35 |


Intervention-arm pool: gpt-5-4, deepseek-v3-2, kimi-k2-6, mai-thinking-1, llama-3-3-70b

## 4. Where does independence come from? Model vs sample vs method — 3868 questions

| ensemble | voters | calls | plurality | mean φ | n_eff |
|---|---|---|---|---|---|
| 5 labs × CoT | 5 | 5 | 86.87 | 0.477 | 1.72 |
| gpt-5-4 × 5 methods | 5 | 5 | 84.18 | 0.658 | 1.38 |
| deepseek-v3-2 × 5 methods | 5 | 5 | 86.32 | 0.580 | 1.51 |
| kimi-k2-6 × 5 methods | 5 | 5 | 88.72 | 0.707 | 1.31 |
| mai-thinking-1 × 5 methods | 5 | 5 | 82.89 | 0.585 | 1.50 |
| llama-3-3-70b × 5 methods | 5 | 5 | 74.06 | 0.704 | 1.31 |
| 5 labs × 5 methods (mean of 120 assignments) | 5 | 5 | 86.75 | 0.429 | 1.84 |

**H3 test** hetero − homogeneous CoT plurality: Δ = -0.12pp [-0.67, +0.42], p = 0.6650 (bar: p<0.05 and Δ≥+1.0)


## 4b. Independence decomposition on the resampling subset — 1223 questions, all ensembles of 5

| ensemble | plurality | mean φ | n_eff [95% CI] |
|---|---|---|---|
| 5 labs × CoT (cross-lab) | 84.16 | 0.489 | 1.69 [1.63, 1.77] |
| gpt-5-4 × 5 samples (within-model) | 78.38 | 0.771 | 1.22 [1.19, 1.26] |
| deepseek-v3-2 × 5 samples (within-model) | 84.21 | 0.698 | 1.32 [1.27, 1.37] |
| kimi-k2-6 × 5 samples (within-model) | 88.31 | 0.783 | 1.21 [1.17, 1.26] |
| mai-thinking-1 × 5 samples (within-model) | 77.27 | 0.687 | 1.33 [1.29, 1.38] |
| llama-3-3-70b × 5 samples (within-model) | 67.34 | 0.811 | 1.18 [1.15, 1.21] |
| gpt-5-4 × 5 methods (within-model) | 81.50 | 0.661 | 1.37 [1.32, 1.42] |
| deepseek-v3-2 × 5 methods (within-model) | 84.54 | 0.600 | 1.47 [1.41, 1.53] |
| kimi-k2-6 × 5 methods (within-model) | 88.06 | 0.703 | 1.31 [1.27, 1.37] |
| mai-thinking-1 × 5 methods (within-model) | 79.78 | 0.606 | 1.46 [1.40, 1.51] |
| llama-3-3-70b × 5 methods (within-model) | 67.26 | 0.749 | 1.25 [1.22, 1.28] |
| 5 labs × 5 methods (mean of 120) | 84.46 | 0.440 | 1.81 |

## 5. Matched-compute baselines vs 5-lab plurality (paired, same questions)

| method | calls | N | method acc | plurality acc | Δ pp [95% CI] | p | Holm p |
|---|---|---|---|---|---|---|---|
| best-single SC@5 (cross-fitted) | 5 | 1223 | 88.31 | 84.16 | +4.15 [+2.72, +5.62] | 0.0000 | 0.0000 |
| all-sample plurality 5×5 | 25 | 1223 | 85.60 | 84.16 | +1.43 [+0.47, +2.39] | 0.0030 | 0.0150 |
| debate | 10 | 1090 | 87.74 | 86.88 | +0.86 [-0.48, +2.27] | 0.2012 | 0.8048 |
| moa | 6 | 1090 | 86.97 | 86.88 | +0.10 [-1.42, +1.61] | 0.8992 | 1.0000 |
| perm | 5 | 1801 | 83.79 | 83.34 | +0.45 [-0.65, +1.53] | 0.4204 | 1.0000 |
| pot | 5 | 3718 | 86.40 | 86.69 | -0.28 [-1.03, +0.48] | 0.4514 | 1.0000 |

## 6. Tool grounding (H5) — numeric/math items, N=1035

| model | CoT acc | PoT acc | φ(own CoT, own PoT) |
|---|---|---|---|
| gpt-5-4 | 90.5 | 86.7 | 0.359 |
| deepseek-v3-2 | 91.0 | 83.7 | 0.391 |
| kimi-k2-6 | 96.4 | 92.9 | 0.597 |
| mai-thinking-1 | 79.6 | 77.2 | 0.554 |
| llama-3-3-70b | 71.1 | 40.6 | 0.379 |

Mean within-model CoT↔PoT φ = 0.456; mean cross-lab CoT φ = 0.449  (H5 holds if the first is lower)

## 7. Bias vs variance of errors (Domingos 0-1 decomposition), 1223 questions × 5 samples

| model | single-sample err | mode wrong (bias) | errors that are systematic | mean self-agreement |
|---|---|---|---|---|
| gpt-5-4 | 22.8 | 21.4 | 85.9% | 0.913 |
| deepseek-v3-2 | 18.0 | 15.8 | 78.4% | 0.917 |
| kimi-k2-6 | 13.5 | 11.6 | 80.0% | 0.935 |
| mai-thinking-1 | 29.4 | 22.6 | 72.4% | 0.809 |
| llama-3-3-70b | 33.8 | 32.8 | 90.9% | 0.877 |

Of 206 questions where 5-lab plurality fails, 76.7% have ≥2 labs whose *modal* answer is the same wrong answer (shared bias, not sampling noise).

## H9. Knowledge vs computation error correlation (confirmatory)

| data | voters | N know | N comp | φ know | φ comp | gap [95% CI] | pass (gap>0.10, CI>0) |
|---|---|---|---|---|---|---|---|
| strat_backward | 5 | 1404 | 923 | 0.532 | 0.425 | +0.107 [+0.049, +0.165] | yes |
| strat_elimination | 5 | 1404 | 923 | 0.526 | 0.437 | +0.089 [+0.033, +0.153] | no |
| strat_formal | 5 | 1404 | 923 | 0.503 | 0.365 | +0.138 [+0.083, +0.200] | yes |
| strat_decompose | 5 | 1404 | 923 | 0.535 | 0.422 | +0.113 [+0.046, +0.185] | yes |
| strat_skeptic | 5 | 1404 | 923 | 0.418 | 0.343 | +0.075 [+0.017, +0.130] | no |
| pot | 5 | 1404 | 923 | 0.494 | 0.297 | +0.198 [+0.151, +0.251] | yes |
| cot extension pool | 4 | 1404 | 923 | 0.568 | 0.470 | +0.099 [+0.032, +0.161] | no |

**H9:** arms passing 4/6 (need ≥5); extension pool fails or n/a. Supported only if both hold.

## 8. Contamination check: older vs newer items

| group | N | mean acc | plurality | mean φ | n_eff |
|---|---|---|---|---|---|
| AIME 2024 | 30 | 70.7 | 92.5 | 0.398 | 1.93 |
| AIME 2025 | 30 | 61.3 | 90.0 | 0.338 | 2.13 |
| LiveBench 2024-06-24 | 196 | 79.0 | 95.4 | 0.269 | 2.41 |
| LiveBench 2024-07-26 | 50 | 60.8 | 77.0 | 0.380 | 1.99 |
| LiveBench 2024-08-31 | 50 | 85.6 | 97.0 | 0.178 | 2.92 |
| LiveBench 2024-11-25 | 50 | 72.8 | 100.0 | 0.377 | 1.99 |
| classic (likely contaminated) | 1500 | 85.5 | 88.2 | 0.532 | 1.60 |
