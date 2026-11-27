# FTX results

Pool: gpt-5-4, deepseek-v3-2, llama-3-3-70b

## 1. Core CoT pool — 3 labs, 3805 questions with all answers present

| benchmark | N | gpt-5-4 | deepseek-v3-2 | llama-3-3-70b | plurality | oracle | mean φ | n_eff [95% CI] | all-wrong obs | indep. exp | excess |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 3805 | 81.0 | 85.0 | 73.4 | 84.2 | 92.1 | 0.447 | 1.58 [1.54, 1.63] | 7.88% | 0.7568% | 10× |
| ALL-classic | 1500 | 84.1 | 85.8 | 84.7 | 87.1 | 93.5 | 0.502 | 1.50 [1.43, 1.57] | 6.47% | 0.3455% | 19× |
| ALL-modern | 2305 | 78.9 | 84.6 | 66.1 | 82.3 | 91.2 | 0.423 | 1.62 [1.57, 1.68] | 8.81% | 1.1048% | 8× |
| aime | 60 | 66.7 | 58.3 | 15.0 | 59.4 | 71.7 | 0.445 | 1.59 [1.43, 1.82] | 28.33% | 11.8056% | 2× |
| anli | 300 | 72.0 | 76.7 | 76.3 | 77.8 | 89.7 | 0.440 | 1.60 [1.46, 1.77] | 10.33% | 1.5462% | 7× |
| bbh | 398 | 87.2 | 93.0 | 86.9 | 93.0 | 95.0 | 0.478 | 1.53 [1.37, 1.77] | 5.03% | 0.1178% | 43× |
| commonsenseqa | 300 | 80.7 | 80.3 | 81.3 | 84.0 | 91.3 | 0.492 | 1.51 [1.37, 1.69] | 8.67% | 0.7097% | 12× |
| gpqa_diamond | 197 | 72.6 | 78.2 | 51.8 | 70.4 | 91.9 | 0.301 | 1.87 [1.67, 2.11] | 8.12% | 2.8853% | 3× |
| gsm8k | 300 | 97.7 | 97.3 | 96.7 | 97.8 | 98.7 | 0.594 | 1.37 [1.16, 1.82] | 1.33% | 0.0021% | 643× |
| livebench | 346 | 68.5 | 84.4 | 42.5 | 76.3 | 90.2 | 0.291 | 1.90 [1.75, 2.07] | 9.83% | 2.8278% | 3× |
| math500 | 500 | 95.4 | 96.4 | 76.0 | 95.9 | 99.0 | 0.244 | 2.02 [1.81, 2.31] | 1.00% | 0.0397% | 25× |
| mmlu | 300 | 91.0 | 90.0 | 85.3 | 91.3 | 95.3 | 0.511 | 1.48 [1.34, 1.67] | 4.67% | 0.1320% | 35× |
| mmlu_pro | 504 | 81.5 | 81.7 | 71.4 | 82.1 | 89.1 | 0.549 | 1.43 [1.35, 1.52] | 10.91% | 0.9624% | 11× |
| musr | 300 | 54.7 | 68.0 | 59.7 | 64.8 | 81.3 | 0.401 | 1.66 [1.53, 1.81] | 18.67% | 5.8510% | 3× |
| strategyqa | 300 | 79.3 | 84.7 | 83.7 | 84.7 | 92.7 | 0.489 | 1.52 [1.38, 1.70] | 7.33% | 0.5176% | 14× |

## 2. Pairwise error correlation vs pair accuracy (Kim et al. 2025 test, on our pool)

| pair | same lab | φ | mean acc | P(same wrong answer \| both wrong) |
|---|---|---|---|---|
| gpt-5-4 – deepseek-v3-2 | no | 0.516 | 83.0 | 70.0% |
| gpt-5-4 – llama-3-3-70b | no | 0.423 | 77.2 | 58.7% |
| deepseek-v3-2 – llama-3-3-70b | no | 0.411 | 79.2 | 62.6% |

Correlation between pair accuracy and pair φ across 3 pairs: r = 0.897

## 3. Pool-size curve (subsets; at most 60 random per size)

| k | subsets | mean plurality | mean n_eff | n_eff / k |
|---|---|---|---|---|
| 1 | 3 | 79.81 | 1.00 | 1.00 |
| 2 | 3 | 80.04 | 1.38 | 0.69 |
| 3 | 1 | 84.18 | 1.58 | 0.53 |

## 4. Where does independence come from? Model vs sample vs method — 1160 questions

| ensemble | voters | calls | plurality | mean φ | n_eff |
|---|---|---|---|---|---|
| 5 labs × CoT | 3 | 3 | 81.08 | 0.473 | 1.54 |
| gpt-5-4 × 6 methods | 6 | 6 | 81.89 | 0.666 | 1.39 |
| deepseek-v3-2 × 6 methods | 6 | 6 | 85.27 | 0.600 | 1.50 |
| llama-3-3-70b × 6 methods | 6 | 6 | 70.75 | 0.738 | 1.28 |
| 5 labs × 5 methods (mean of 6 assignments) | 5 | 5 | 81.95 | 0.472 | 1.54 |

**H3 test** hetero − homogeneous CoT plurality: Δ = +0.87pp [-0.05, +1.78], p = 0.0662 (bar: p<0.05 and Δ≥+1.0)


## 5. Matched-compute baselines vs 5-lab plurality (paired, same questions)

| method | calls | N | method acc | plurality acc | Δ pp [95% CI] | p | Holm p |
|---|---|---|---|---|---|---|---|
| perm | 5 | 543 | 78.64 | 77.87 | +0.77 [-1.44, +2.98] | 0.4972 | 0.4972 |
| pot | 5 | 1115 | 71.05 | 81.18 | -10.13 [-12.30, -8.01] | 0.0000 | 0.0000 |

## 6. Tool grounding (H5) — numeric/math items, N=291

| model | CoT acc | PoT acc | φ(own CoT, own PoT) |
|---|---|---|---|
| gpt-5-4 | 88.7 | 64.3 | 0.231 |
| deepseek-v3-2 | 87.6 | 33.3 | 0.155 |
| llama-3-3-70b | 65.3 | 23.4 | 0.215 |

Mean within-model CoT↔PoT φ = 0.200; mean cross-lab CoT φ = 0.483  (H5 holds if the first is lower)
