# Belief stability: do the panel-belief results survive repeated own-answer draws?

Written on 2 Nov 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

The panel-belief experiment (`eval/v2/r26_panel_belief`) classified each judge's belief from one own answer sampled at temperature 1. Reviewers noted that a single draw can misclassify belief: a judge whose single draw is the key may still give the shared answer S on other draws. If such misclassified judges carry the effect, the claim that judges accept agreed wrong answers they would not give themselves is not supported. This experiment draws each relevant own answer twice more and repeats both r26 tests on judges whose answer is stable.

## Fixed inputs

- **Items:** the 922 questions of `eval/v2/r26_panel_belief/data/items.json`, unchanged.
- **First draw:** the frozen r26 own answers, parsed with `scoring.extract` from `eval/v2/r26_panel_belief/data/collection.sqlite3`.
- **Verdicts:** the frozen r22 verdicts, joined exactly as in r26.
- **Pairs redrawn:** every judge-question pair whose first draw is parsed and is not S. Pairs whose first draw is S are already excluded from both r26 tests and are not redrawn.
- **Requests:** two new own-answer requests per redrawn pair (draws 2 and 3), with the identical r26 system prompt, user prompt, panel, routes (Kimi split by the same hash rule keyed on the draw label), frozen caps, temperature 1 and one physical attempt.
- **Collection:** one shuffled collection (seed 3010), assumed budget USD 45, 90-minute deadline, no retry and no re-collection.

## Definitions

For a redrawn pair, the three draws are the r26 answer and the two new answers. Unparsed draws are missing.

- **Stable not-S:** all three draws parsed and none is S.
- **Stable key:** all three draws parsed and all are the key.
- **Ever S:** at least one parsed draw is S.

## Primary hypotheses

Both use the r26 statistics, the r22 verdicts, d = v_j(S) − v_j(U), and the question-cluster bootstrap with 10,000 draws.

- **R1 (dose beyond stable own belief):** among usable stable not-S pairs, the least-squares slope of d on stratum score 1, 2, 3 exceeds 0. Seed 3011.
- **R2 (acceptance by stable key holders):** among usable stable-key pairs, the mean of d exceeds 0. Seed 3012.

Each holds if its one-sided 95% lower bound exceeds 0 and its Holm-adjusted p-value (family R1, R2; p is the share of bootstrap draws at or below zero, floored at 1/10,000) is below 0.05.

## Descriptive analyses

- **Misclassification rate:** among pairs whose first draw is the key (and among first-draw not-S pairs), the share with S on draw 2 or 3, by stratum and by judge.
- **Belief-conditioned acceptance by stratum** for stable-key, stable not-S and ever-S pairs.
- **Sensitivity:** R1 and R2 with belief taken as the modal answer of the parsed draws.
- **Coverage:** parsed draws per judge and pairs with three parsed draws.

## Stopping

Collection stops at the assumed budget, the stage deadline, or eight consecutive transport failures for a model. Missing draws stay missing; pairs without three parsed draws are excluded from the stable classes and counted in coverage.
