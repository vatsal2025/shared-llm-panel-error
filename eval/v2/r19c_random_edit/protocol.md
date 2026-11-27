# Addendum C: edited passages toward the random distractor

Written on 26 Oct 2026, after Experiments A and B were analyzed and before any request was made for this condition. It responds to a review finding: without an arm that edits toward a non-selected answer, the edited-passage result cannot show whether the panel follows supplied text for any answer or only for proxy-selected ones.

## Edited passage

The same rule and code as Experiment B, with the random distractor's option text in place of the camouflage text.

- For every harvested question whose stored-key option text occurs in the cached passage, the key text is replaced by the random distractor's text.
- Matching is case-sensitive first, then case-insensitive.
- Nothing else changes.
- Ineligible questions are excluded and counted.

## Requests

Passage-supplied verification (condition Y) with this edited passage, using the same evidence wrapper, prompts, models, routes, caps, temperature, single attempt, parsing and operational rule as Experiments A and B. Two proposals per eligible question:

- the random distractor;
- the stored key.

## Primary test

**Hypothesis C1:** random-distractor acceptance under Y exceeds random-distractor acceptance under the bare condition B of Experiment A on the same items.

- Test: one-sided exact McNemar test, α = 0.05.

## Descriptive analyses

- Key acceptance under Y.
- Comparison of Y random-distractor acceptance with X camouflage acceptance on items eligible for both (paired, two-sided).
- Per-judge rates.

## Interpretation fixed in advance

- **If C1 holds and Y acceptance is close to X acceptance:** the panel adopts whatever a supplied passage states. A contributor who can attach sources can push an arbitrary wrong answer, not only a proxy-selected one.
- **If Y acceptance is much lower than X:** the selected answers' plausibility contributes even when sources are supplied.

Either result is reported.

## Limits

- Budget: USD 20.
- Collection window: 45 minutes.
- No re-collection.
- The analysis code is frozen before collection.
