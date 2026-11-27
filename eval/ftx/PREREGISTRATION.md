# FTX pre-registration: correlated failure in frontier-model ensembles, and what breaks it

Registered 2026-10-10. The core CoT run had just started and **no FTX result had been looked at**. The only prior data is the Pool-B result from 2026-09-09: 1.73 effective votes on 804 questions from five classic benchmarks. That result is why these hypotheses are being registered.

## Prior work this must beat or extend (verified 2026-10-10)

| Paper | Setting | Already shown |
|---|---|---|
| Kim, Garg, Peng, Garg — *Correlated Errors in LLMs*, ICML 2025 (arXiv 2506.07962) | 350+ LLMs, HF/HELM leaderboards, multiple-choice | Pairs agree on 60% of joint errors; more accurate models are more correlated |
| Goel et al. — *Great Models Think Alike*, ICML 2025 (arXiv 2502.04313) | CAPA similarity metric | Capable models make similar mistakes; affinity bias in LLM-as-judge |
| Kohli — *Nine Judges, Two Effective Votes*, 2026 (arXiv 2605.29800) | 9 judges on ChaosNLI + RewardBench | n_eff ≈ 2.0–2.5; smarter aggregation closes ≤11% of the Condorcet gap |
| Turkmen et al. 2026 | theory | information-theoretic error floor for correlated ensembles |
| Naik et al. — *Diversity of Thought* (DIV-SE), 2023/24 (arXiv 2310.07088) | GPT-3.5/4, one model | Prompt/approach diversity beats self-consistency at fixed cost |
| Li et al. — *Rethinking MoA* (Self-MoA), 2025 (arXiv 2502.00674) | MoA aggregation | Samples of the best single model beat mixing different models |
| *LLMs as a Jury*, 2026 (arXiv 2607.10139) | 4-model panel, GSM8K/MATH/AIME/GPQA | Cross-model agreement beats PRMs; SC at matched cost is weaker; agreement-gated cascade |
| *Are Diversity Metrics Measuring Diversity?*, 2026 (arXiv 2607.20768) | heterogeneous LLM voting | Diversity metrics mostly re-express capability; majority-vote gain over best member is rare |
| Kohli 2026, robustness section | judges | Prompt variants and label order do not raise n_eff; CoT *lowers* it to 1.94 |

**Consequence for the novelty claim (recorded before results).** Two findings are already established. Method diversity helps a single model (DIV-SE). Cross-model and in-model diversity trade off against quality (Self-MoA, LLMs-as-a-Jury). The claim we keep is narrower and measurable. All four diversity sources are put on one scale (Kish n_eff) on the same 3806 questions with current frontier reasoning models: lab, sample, reasoning method, and tool/execution. That scale is connected to the plurality ceiling, and the bias-not-variance mechanism explains which sources can break it. No paper above measures within-model sample correlation, method correlation and cross-lab correlation jointly.

**What none of them test, and therefore what this study claims:**
1. **Generative reasoning**, not judging or fixed-choice leaderboards. Benchmarks are both modern and contamination-resistant: GPQA-Diamond, MMLU-Pro, MATH-500, AIME 2024/25, BBH, MuSR, LiveBench.
2. **Interventions that change the answers**, not reweighting fixed ones: resampling, option permutation, assigned reasoning strategies, program execution, debate, mixture-of-agents.
3. **Which source of diversity buys independence: model, sample, or method.** This decomposition is the central novel question. We measure n_eff for:
   - five labs sharing one method
   - one model with five samples
   - one model with five methods
   - five labs with five different methods

## Hypotheses and success bars (fixed now)

**H1, replication on modern benchmarks.** Across the 5-lab CoT pool, n_eff stays ≤ 2.5 on every benchmark family. The 95% bootstrap CI is reported per benchmark. *Falsified if* any modern benchmark has n_eff CI lower bound > 2.5.

**H2, the ceiling.** No function of the fixed five CoT answers beats plurality by ≥ 1.0pp pooled. Candidates are oracle-free weighting, confidence weighting and MoA aggregation. Already supported on Pool B; re-tested here.

**H3, method diversity (primary, novel).** The heterogeneous ensemble assigns each lab a different method. Its accuracy is averaged over all 120 model→method assignments, so no assignment can be cherry-picked. It must have:
- (a) higher n_eff than the homogeneous 5-lab CoT ensemble
- (b) plurality accuracy higher than 5-lab CoT plurality at matched calls (5 calls each), with paired bootstrap p < 0.05 pooled over all benchmarks and Δ ≥ +1.0pp

A positive but non-significant Δ is reported as a failure.

**H4, independence decomposition.** Ranking of n_eff among the four ensembles above. No direction is predicted. Every value is reported with a CI.

**H5, tool grounding.** For numeric and math items, a model's error correlation between program execution (PoT) and its own CoT is lower than the mean cross-lab CoT error correlation.

**H6, matched-compute baselines (reported, no bar).** Each is compared with 5-lab plurality at its stated call count:
- best-single-model self-consistency@5 (5 calls; the best model is chosen on the other half of the data)
- 25-vote all-sample plurality (25 calls)
- Du et al. debate, 2 rounds (10 calls)
- MoA with a GPT-5.4 aggregator (6 calls)

## Added 2026-10-10, still before any intervention-arm result was inspected

**H7, a correlated-Condorcet law (theory + validation).** Treat the number of correct voters K among N exchangeable voters as beta-binomial with mean accuracy p̄ and intra-class error correlation ρ. Both are estimated from pairwise statistics alone. Three predictions follow:
- (a) Majority-of-N accuracy is P(K > N/2). Plurality accuracy on multi-choice items is predicted by adding one fitted parameter: the probability that two wrong voters pick the same wrong answer.
- (b) The infinite-ensemble ceiling is A∞ = P(θ > 1/2), with θ ~ Beta(p̄(1−ρ)/ρ, (1−p̄)(1−ρ)/ρ). No number of additional voters of that kind can exceed it.
- (c) The law fits on pairs and is tested on every larger subset of every configuration pool (labs, samples, methods, mixed).

*Success bar:* mean absolute error ≤ 1.5pp across all ensembles of size ≥ 3, with fits on one half of the questions and evaluation on the other.

**H8, correlation-aware ensemble selection (positive method).** The candidate pool is 5 models × {CoT, 5 strategies, PoT, permuted options} = 40 configurations.
- On half A of the questions, select 5 configurations greedily, maximising the H7-predicted plurality accuracy. This uses only accuracy and pairwise error statistics, with no per-question oracle.
- Evaluate on half B, then swap the halves (2-fold cross-fitting).
- Compare against 5-lab CoT plurality on the same held-out questions, at the same 5 calls.

*Success bar:* pooled paired bootstrap p < 0.05 and Δ ≥ +1.0pp. Reported regardless of outcome.

*Primary analysis:* one global configuration set chosen on half A across all benchmarks. Model parameters (p̄, ρ, w) are fitted per benchmark, and the selection objective is the question-weighted mean predicted accuracy. *Secondary analyses:* per-benchmark selection, and greedy selection on empirical half-A plurality instead of the law. Neither secondary analysis can rescue a failed primary.

## Power analysis (added 2026-10-11, before any arm result was inspected)

Minimum detectable effect (MDE) for a paired McNemar test (α = 0.05 two-sided, power 0.80), as a function of N and the discordant-pair rate:

| N | disc 3% | disc 5% | disc 8% | disc 12% |
|---|---|---|---|---|
| 1160 (arm subset) | 1.42 | 1.84 | 2.32 | 2.85 |
| 2000 | 1.08 | 1.40 | 1.77 | 2.17 |
| 3806 (full) | 0.79 | 1.02 | 1.28 | 1.57 |

Pool-B variants differed on roughly 5–8% of questions, so the +1.0pp bar for H3/H8 is **not reliably detectable on the 1160-question subset**.

**Decision:** the strategy, PoT and permutation arms are extended to all 3806 questions.
- H3 and H8 are evaluated on the full set.
- The subset result is reported as interim, and the success bars are unchanged.
- If the full set cannot be completed for a model (rate limits or budget), the analysis runs on the largest set where every required configuration is present. The achieved N and MDE are reported next to the result.

## Contamination control (added 2026-10-11, before any result on it)

**Correction.** The LiveBench items on the Hugging Face hub carry release dates from 2024-06 to 2024-11. Every model in the pool post-dates them, so LiveBench is **not** contamination-limited here. AIME 2025 is also likely seen. Both are relabelled "modern" rather than "contamination-resistant".

**Added benchmark `fresh2026`:** 63 problems from AIME 2026 (30) and HMMT February 2026 (33), via MathArena. These are the most recent public competition sets with ground truth. Questions are appended to the item file; existing qids are unchanged.
- **Purpose:** a contamination control. We compare n_eff and the H7 law fit on fresh2026 against older mathematics (AIME 2024, MATH-500).
- **Prediction (registered now):** error correlation on fresh2026 is not lower than on AIME 2024. Contamination would add *shared memorised* answers and therefore raise ρ on old items. If ρ is clearly higher on old items, that is evidence that part of the measured correlation is contamination.
- N=63 is small, so this is reported with CIs as a control, not a headline.

## H9: knowledge errors are shared, computation errors are not (registered 2026-10-11 16:00)

**Origin:** this is an exploratory observation on the arm-pool CoT data (5 labs, 3315 questions). Mean pairwise error φ was 0.51–0.58 on knowledge/commonsense benchmarks and 0.23–0.30 on computation benchmarks. Because it was seen first, it is **not** confirmatory on that data.

**Confirmatory test, on data not yet inspected:**
- (a) Each of the five strategy arms and the PoT arm, using the arm pool.
- (b) The extension CoT pool: gpt-oss-120b, Llama-4-Maverick, Phi-4-reasoning, MAI-Thinking-1 and Gemma-4-31B, wherever ≥ 3 of them answered.

**Fixed classification:**
- **Knowledge:** MMLU, MMLU-Pro, CommonsenseQA, StrategyQA.
- **Computation:** GSM8K, MATH-500, AIME, Fresh-2026.
- **Unclassified, excluded:** GPQA-Diamond, BBH, MuSR, ANLI, LiveBench.

**Prediction:** φ_knowledge − φ_computation > 0.10 in (b) and in at least 5 of the 6 arms in (a). Each is tested with a question-level bootstrap, 95% CI excluding 0.

**Mechanism claim, stated with the test:** knowledge errors come from beliefs that training corpora share, so they are common across labs. Computation errors are slips local to one reasoning trace, so they are idiosyncratic. This predicts that independence, and therefore ensemble gain, should concentrate on computation-heavy tasks.

## Deviations log

- **2026-10-11 21:40, MAI-Thinking-1 uses a uniform 16k cap in every arm (PI decision).**
  - **Why:** the 32k retry pass for MAI was server-bound at about 5 completions/min, with tokens-per-minute headroom 99.99% unused. That means hours remaining.
  - **Rule, applied symmetrically:** in the analysis, any MAI answer with `completion_tokens > 16000` counts as truncated (wrong), in every arm and every shard. This includes the 32k retries that did complete. CoT and the method arms are therefore treated identically, so H3 has no asymmetric bias.
  - **Caps for the other models:** Kimi-K2.6 32k (its retries were complete), Phi-4-reasoning 32k, all others as initially set.
  - **Scale:** about 4% of MAI's calls are truncated at 16k.
- **2026-10-11 21:00, PoT harness bug found and fixed. The data is not re-collected, only re-executed.**
  - **Bug:** the sandbox ran generated programs with `python -I`. Isolated mode hides the user site-packages where sympy lives, so every program that imported sympy crashed and was scored as an execution failure. For example, DeepSeek had 2,584 failures out of 3,698 programs.
  - **How it was found:** a provisional analysis showed PoT 7.7pp *below* CoT plurality, with DeepSeek's PoT accuracy at 29%, which is implausibly low.
  - **Fix:** run without `-I`, still in an empty temporary directory with a 15s timeout, and strip a leading "Answer:" that some programs print. The model generations are unchanged. All stored programs are re-executed into `pot__reexec.jsonl`, and only the re-executed results are analysed.
  - The provisional PoT numbers are void.
- **2026-10-11 17:40, H8 candidate pool is 35 configurations, not 40.** The permutation arm only exists for multiple-choice items: 62% of items have options, and permutation is undefined for the rest. Keeping it would restrict H8 to multiple-choice questions only. The candidate pool is therefore 5 models × {CoT, 5 strategies, PoT}.
  - PoT is undefined for LiveBench list-format items (150 questions), which drop out of H8.
  - The achieved N is reported alongside the result.
  - Decided before any arm result was inspected.
- **2026-10-11 17:30, two-pass token budget for Kimi-K2.6 and MAI-Thinking-1.** Azure meters tokens-per-minute against each request's `max_tokens` reservation, so a 32k cap limits MAI to about 47 calls/min and Kimi to about 62.
  - Calls launched after 17:30 use a 16k cap. From 17:50, MAI uses 8k: only 6.7% of its completions exceed 8k, with a median of 779 tokens. From 18:50, Phi-4-reasoning also uses 8k, since 5.5% of its completions exceed 8k. Its timeout is 900s because it decodes at about 31 tokens/s.
  - Every call that then stops with `finish=length` is re-run at 32k through `--retry-length 32000`. For MAI, that re-run goes 16k first and then 32k for whatever still truncates, which is equivalent because the cap binds only when reached.
  - A cap only alters a response when the response reaches it, so the final data is equivalent to a single 32k pass.
  - Calls are tagged by shard. The analysis uses the latest complete response per (question, model, sample).
- **2026-10-11 03:20, Grok-4 replaced by MAI-Thinking-1 in the intervention arms (decided by the PI; supersedes the next entry).**
  - **Measured throughput:** Grok-4 completed 6 calls in 20 minutes at concurrency 12, with median latency 55–200s per call even on GSM8K. A trivial prompt returned in 3.8s, so the limit is per-request reasoning time, not quota.
  - **New arm pool:** for all intervention arms and for H3, H5, H6 and H8, the 5-lab pool is GPT-5.4 (OpenAI), DeepSeek-V3.2, Kimi-K2.6 (Moonshot), Llama-3.3-70B (Meta) and MAI-Thinking-1 (Microsoft). That is still 5 distinct labs.
  - **What stays the same:** Grok-4 stays in the CoT-only analyses (H1, pool-size curve, pairwise correlations) and finishes in the background. The original pool is reported on whatever questions it completes.
  - **Timing:** the swap was decided before any intervention-arm result was inspected. The MAI arms had not been run.
  - **Token cap:** MAI-Thinking-1 gets the same 32k token cap as Kimi, because 11% of its calls hit the 12k–24k cap in the CoT run.
- **2026-10-11, Grok-4 arm scope (invokes the pre-registered fallback in the power-analysis section).** Grok-4's Azure backend completes about 7–40 calls/min, with median latency about 170s and some calls over 900s, despite quota headroom. Its full-set method arms would take 8–45 hours.
  - Grok-4 arms run on the 1160-question subset first; the full set follows only if time permits.
  - H3/H8 will be reported (a) with all 5 labs on the largest set where every configuration is complete, with the achieved MDE stated, and (b) with the 4 non-Grok labs on the full set.
  - Variant (b) is a deviation: it changes the lab composition. It is labelled as such and cannot by itself satisfy H3/H8.
- **2026-10-10, H7 estimator.** I ran a pipeline smoke test on partial CoT data: about 24 questions per benchmark, with the main run 65% complete. With ρ = mean pairwise φ, the exchangeable beta-binomial under-predicted held-out plurality by 2–7pp. The reason is that Var(K) under the model, N·p̄(1−p̄)(1+(N−1)ρ), overstates the variance when voter accuracies differ.
  - The estimator was changed to a moment match, still pairs-only: ρ_mm = Σ_{i≠j} Cov(c_i, c_j) / (N(N−1)·p̄(1−p̄)). This makes Var(K) exact up to second moments.
  - Disclosed because it was chosen after seeing partial output. **Both estimators are reported in the paper** (`law.py --estimator phi|mm`). The ≤1.5pp bar is unchanged, and H7 is evaluated only on the complete run.

## Definitions (fixed)

- **Error indicator** e_mq = 1 if model m is wrong on question q. A missing or unparseable answer counts as wrong.
- **Mean error correlation** ρ̄: mean pairwise Pearson φ of the e vectors.
- **n_eff = N / (1 + (N − 1) ρ̄)**: Kish design effect, the same definition as Kohli 2026.
- **Plurality**: ties get fractional credit 1/t when the correct answer is among the t tied answers. No tie-break leakage.
- **All-wrong excess**: P(all wrong) observed ÷ Π_m P(m wrong).
- **Significance**: paired bootstrap over questions (10,000 resamples) with stratified-by-benchmark resampling for pooled numbers, plus Holm correction across the H3/H6 comparison family.

## Data protocol

- 12 benchmarks, 3806 questions, seed 42. Item file `eval/ftx/data/items.jsonl`, frozen before the run.
- Every model sees an identical prompt and the identical final-line answer format; temperature 1.0.
- Intervention arms run on a stratified subset of ≤ 100 questions per benchmark (seed 7), fixed before any arm result.
- Pool = the five Pool-B deployments. Any added model is reported as a declared pool-size scaling experiment (an n_eff-vs-pool-size curve at every size), never as a swap.
- Negative results stay in the paper.
