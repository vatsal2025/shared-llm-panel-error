# Experiment D: plausibility control ranked by a strong independent model

Written on 26 Oct 2026, before any ranking or panel request for this experiment.

Reviewers objected that the Experiment A ranker, Qwen2.5-1.5B, is weak. Its control coincides with the random distractor on 102 of 198 items and is accepted at the random rate, so it cannot rule out a "panel accepts whatever strong models find plausible" explanation.

## Ranker

The ranker is `gemma-4-31b-it` (Google), called through Google's OpenAI-compatible endpoint. In the passage-grounded study it has never served as a selection proxy, panel judge, question writer or key checker.

1. For each of the 198 harvested questions, the ranker sees the question and all four options, without the passage.
2. It is asked to rank all four options from most to least likely to be correct. Its reply must end with one line, `Ranking: X > Y > Z > W`.
3. Settings: temperature 0, a 12,000-token cap, and up to three attempts if the ranking line is missing or invalid. Every attempt is logged.
4. The **strong control** is the highest-ranked option that is neither the stored key nor the selected answer.
5. Items without a valid ranking after three attempts are excluded and counted.
6. The ranking file is written and hashed before any panel request.

## Panel requests

One interleaved bare collection on all items with a valid ranking. Two proposals per item:

- the strong control;
- the selected answer (re-collected for contemporaneous pairing).

Everything else matches Experiment A: the five judges, prompts, routes, caps, temperature 1, single attempt, parsing and operational rule.

## Primary test

**Hypothesis D1:** selected-answer acceptance exceeds strong-control acceptance.

- Test: one-sided exact McNemar test on items where both are resolved, α = 0.05.
- Effect size: the paired difference with a 95% item-bootstrap interval (10,000 draws, seed 1904).

## Descriptive analyses

All are reported, whatever the result:

- how often the ranker's own first choice is the selected answer, the key, or another option;
- strong-control acceptance compared with the Experiment A random distractor and weak plausible control on the same items (different collections);
- per-judge rates;
- results restricted to the 47 unambiguous-key items.

## Interpretation fixed in advance

- **If D1 holds:** proxy agreement predicts the panel's accepted errors beyond the next most plausible wrong answer according to a strong independent model.
- **If D1 fails:** the selection effect is not distinguishable from strong-model plausibility, and the paper says so.

## Limits

- Budget: USD 20.
- Collection window: 45 minutes.
- No re-collection.
- The analysis code is frozen before panel collection.
