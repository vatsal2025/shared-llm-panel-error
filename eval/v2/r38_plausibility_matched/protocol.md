# Plausibility-matched within-question test

Written on 3 Nov 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

In the within-question experiment (`eval/v2/r22_within_dose`), the comparison answer U is a random wrong option that no proxy gives. A reviewer noted that the shared answer S may simply be the most plausible wrong option, so the S−U contrast could reflect plausibility rather than agreement among public models. Judges never see the proxies, so agreement can act only through properties of the answer. This experiment measures each wrong option's plausibility with two models outside every other role in the main design, and tests whether the panel still prefers S where these raters find U at least as plausible.

## Raters

`mistral-large-3` and `cohere-command-a`, on the Azure endpoint, at temperature 0, at most 2,000 output tokens, up to six attempts after HTTP 429, HTTP 5xx or an empty response. They are neither panel judges nor proxies nor question writers (they are the out-of-family audit readers and second-panel judges).

## Prompt and parsing

The r36 elicitation prompt (the question with its four options and the instruction to give a probability from 0 to 100 for each option, summing to 100, ending with four lines `A: <number>` to `D: <number>`), with the r26 system prompt. A response is valid when all four values are present and sum to between 95 and 105; values are normalized. A question's plausibility for option X is the mean of the two raters' normalized probabilities, over valid raters; a question needs at least one valid rater.

## Primary hypotheses

Using the frozen r22 operational panel decisions on S and U:

- **P1:** on questions where the raters' plausibility of U is at least that of S, panel acceptance of S exceeds that of U (one-sided exact McNemar).
- **P2:** in the least-squares regression of the question-level difference acc(S) − acc(U) on stratum score and the plausibility difference p(S) − p(U), the stratum coefficient exceeds 0 (question bootstrap, 10,000 draws, seed 3801; holds if the one-sided 95% lower bound exceeds 0).

P1 and P2 are Holm-adjusted at family-wise α = 0.05 (P2's p-value is the share of bootstrap draws at or below zero, floored at 1/10,000).

## Descriptive analyses

- Mean rater plausibility of S and U by stratum, and the share of questions with p(U) ≥ p(S).
- P1 by stratum.
- Panel acceptance of S and U within bins of p(S) − p(U).
- Coverage per rater.

## Interpretation fixed in advance

If P1 and P2 hold, agreement among public models predicts panel acceptance beyond the plausibility two outside models assign. If both fail, the dose is consistent with acceptance of whichever wrong option is most plausible to models in general.

## Budget

USD 15 assumed; single run.
