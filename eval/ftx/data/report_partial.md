# FTX results

Pool: gpt-5-4, deepseek-v3-2, kimi-k2-6, grok-4, llama-3-3-70b

## 1. Core CoT pool — 5 labs, 62 questions with all answers present

| benchmark | N | gpt-5-4 | deepseek-v3-2 | kimi-k2-6 | grok-4 | llama-3-3-70b | plurality | oracle | mean φ | n_eff [95% CI] | all-wrong obs | indep. exp | excess |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 62 | 82.3 | 85.5 | 87.1 | 88.7 | 77.4 | 88.7 | 96.8 | 0.406 | 1.91 [1.57, 2.71] | 3.23% | 0.0085% | 381× |
| ALL-classic | 27 | 74.1 | 77.8 | 81.5 | 85.2 | 77.8 | 81.5 | 96.3 | 0.425 | 1.85 [1.45, 2.76] | 3.70% | 0.0351% | 105× |
| ALL-modern | 35 | 88.6 | 91.4 | 91.4 | 91.4 | 77.1 | 94.3 | 97.1 | 0.361 | 2.05 [1.45, 3.61] | 2.86% | 0.0016% | 1737× |
| aime | 2 | 100.0 | 100.0 | 50.0 | 100.0 | 0.0 | 100.0 | 100.0 | nan | nan [nan, nan] | 0.00% | 0.0000% | nan× |
| anli | 7 | 28.6 | 57.1 | 71.4 | 85.7 | 57.1 | 57.1 | 100.0 | 0.376 | 2.00 [1.11, 2.85] | 0.00% | 0.5355% | 0× |
| bbh | 5 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | nan | nan [nan, nan] | 0.00% | 0.0000% | nan× |
| commonsenseqa | 7 | 85.7 | 71.4 | 71.4 | 71.4 | 85.7 | 71.4 | 85.7 | 0.787 | 1.21 [1.00, 1.39] | 14.29% | 0.0476% | 300× |
| gpqa_diamond | 4 | 100.0 | 75.0 | 100.0 | 100.0 | 25.0 | 100.0 | 100.0 | 0.333 | 2.14 [1.00, 2.14] | 0.00% | 0.0000% | nan× |
| gsm8k | 6 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | nan | nan [nan, nan] | 0.00% | 0.0000% | nan× |
| livebench | 4 | 50.0 | 75.0 | 75.0 | 75.0 | 50.0 | 75.0 | 75.0 | 0.746 | 1.25 [1.00, 1.47] | 25.00% | 0.3906% | 64× |
| math500 | 11 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | nan | nan [nan, nan] | 0.00% | 0.0000% | nan× |
| mmlu | 4 | 100.0 | 75.0 | 75.0 | 75.0 | 50.0 | 100.0 | 100.0 | -0.233 | 74.05 [-52.55, 74.05] | 0.00% | 0.0000% | nan× |
| mmlu_pro | 7 | 85.7 | 85.7 | 85.7 | 71.4 | 85.7 | 85.7 | 100.0 | 0.184 | 2.88 [1.00, 4.71] | 0.00% | 0.0119% | 0× |
| musr | 2 | 50.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | nan | nan [nan, nan] | 0.00% | 0.0000% | nan× |
| strategyqa | 3 | 66.7 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | nan | nan [nan, nan] | 0.00% | 0.0000% | nan× |

## 2. Pairwise error correlation vs pair accuracy (Kim et al. 2025 test, on our pool)

| pair | φ | mean acc | P(same wrong answer \| both wrong) |
|---|---|---|---|
| gpt-5-4 – deepseek-v3-2 | 0.408 | 83.9 | 80.0% |
| gpt-5-4 – kimi-k2-6 | 0.325 | 84.7 | 50.0% |
| gpt-5-4 – grok-4 | 0.235 | 85.5 | 66.7% |
| gpt-5-4 – llama-3-3-70b | 0.355 | 79.8 | 66.7% |
| deepseek-v3-2 – kimi-k2-6 | 0.524 | 86.3 | 60.0% |
| deepseek-v3-2 – grok-4 | 0.576 | 87.1 | 80.0% |
| deepseek-v3-2 – llama-3-3-70b | 0.435 | 81.5 | 83.3% |
| kimi-k2-6 – grok-4 | 0.775 | 87.9 | 33.3% |
| kimi-k2-6 – llama-3-3-70b | 0.252 | 82.3 | 50.0% |
| grok-4 – llama-3-3-70b | 0.173 | 83.1 | 66.7% |

Correlation between pair accuracy and pair φ across 10 pairs: r = 0.605

## 3. Pool-size curve (all subsets)

| k | subsets | mean plurality | mean n_eff | n_eff / k |
|---|---|---|---|---|
| 1 | 5 | 84.19 | 1.00 | 1.00 |
| 2 | 10 | 84.92 | 1.44 | 0.72 |
| 3 | 10 | 88.31 | 1.67 | 0.56 |
| 4 | 5 | 89.19 | 1.81 | 0.45 |
| 5 | 1 | 88.71 | 1.91 | 0.38 |

## 4. Independence decomposition — not yet run (needs strategy arms)

## 5. Matched-compute baselines vs 5-lab plurality (paired, same questions)

| method | calls | N | method acc | plurality acc | Δ pp [95% CI] | p | Holm p |
|---|---|---|---|---|---|---|---|
(no baseline arms yet)
