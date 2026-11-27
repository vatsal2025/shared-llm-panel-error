# Second-panel replication of the within-question dose and panel-belief tests

Written on 1 Nov 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

Every bare-verification result so far uses one five-model panel. This experiment tests whether the two central findings hold on a second panel drawn from different providers:

1. **Within-question dose** (r22): acceptance of the shared wrong answer exceeds that of the unchosen wrong answer, and the gap grows with proxy agreement.
2. **Panel belief** (r26): the dose persists among judges whose own answer is not the shared one, and judges who answer the key still prefer the shared answer to the unchosen one.

## Panel

Three Azure-sold models, all outside the proxies and the question writers:

- `gpt-4o` (OpenAI);
- `mistral-large-3` (Mistral);
- `cohere-command-a` (Cohere).

They are also the gate-replica checkers, and Mistral and Cohere are the audit readers. This experiment does not use their audit labels.

- **Calls:** all go through the primary Azure route.
- **Settings:** temperature 1, one physical attempt per request, output cap 4,000 tokens, frozen in `data/caps.json` before collection.
- **Budget:** assumed USD 45.

## Items and prompts

- **Items:** all 922 questions of `eval/v2/r22_within_dose/data/items.json`, with the same shared answer S, unchosen answer U and stratum.
- **Verification prompts:** the r22 system prompt and verification prompt (`common.VERIFY`), bare, with all options. Each question gets two verification requests, one for S and one for U.
- **Own-answer prompt:** the r26 own-answer prompt (`scoring.render`).
- **Collection:** all requests are interleaved in one shuffled collection (seed 2910).

## Panel rule

A proposal is accepted when, among the three judges:

- at least two give parsed verdicts; and
- CORRECT verdicts are a strict majority of the parsed verdicts.

So two parsed verdicts that split 1–1 reject. Fewer than two parsed verdicts is unresolved.

## Hypotheses

Four primary tests, Holm-adjusted at family-wise α = 0.05.

- **D1:** pooled over questions, panel acceptance of S exceeds that of U.
  - Test: one-sided exact McNemar.
- **D2:** the paired difference acc(S) − acc(U) increases with stratum.
  - Method: least-squares slope on stratum scores 1, 2, 3.
  - Uncertainty: question bootstrap, 10,000 draws, seed 2911.
  - Holds if the one-sided 95% lower bound exceeds 0.
- **B1:** among judge–question pairs whose own answer is not S, the judge-level difference v(S) − v(U) increases with stratum.
  - Method: slope, question-cluster bootstrap, seed 2912.
- **B2:** among pairs whose own answer is the key, the mean of v(S) − v(U) exceeds 0.
  - Method: question-cluster bootstrap, seed 2913.

For the bootstrap tests, the p-value is the share of draws at or below zero, floored at 1/10,000.

## Descriptive analyses

- Acceptance by stratum.
- Own-answer shares by stratum (holds S, holds U, holds key).
- Belief-conditioned acceptance by stratum.
- Per-judge versions of all four tests.
- Coverage.

## Stopping

- Collection stops at the assumed budget, at the 90-minute deadline, or after eight consecutive transport failures for a model.
- There is no retry or re-collection.
- Missing outcomes stay missing.
