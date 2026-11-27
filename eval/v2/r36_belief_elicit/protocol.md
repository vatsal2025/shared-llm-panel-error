# Elicited belief: is the residual acceptance explained by shared runner-up belief?

Written on 2 Nov 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

The belief-stability experiment (`eval/v2/r30_belief_stability`) showed that judges whose three own answers never include the shared answer S still accept S more often than the unchosen answer U, and more so with proxy agreement. Three draws record only each judge's top answer. A reviewer noted that the residual fits ordinary shared belief in a runner-up option: a judge may rate S as its second choice and accept it for that reason. This experiment elicits each such judge's probability for every option and tests whether acceptance of S over U persists among judges who rate S no more likely than U.

## Fixed inputs

- **Pairs:** every judge-question pair that is stable not-S in r30 (three parsed own answers, none S), computed from the frozen r26 and r30 ledgers with the r30 definitions.
- **Panel, routes and settings:** the r26 judges and routes (Kimi split by the r26 hash rule keyed on the label `elicit`), the frozen caps from `eval/v2/r9_evidence/data/caps.json`, temperature 1, one physical attempt per request.
- **Prompt:** the r26 system prompt; the user prompt is the question with its four options in original order, followed by: "For each option, give the probability (0 to 100) that it is the correct answer. The four probabilities must sum to 100. End with exactly four final lines:" and the lines `A: <number>`, `B: <number>`, `C: <number>`, `D: <number>`.
- **Parsing:** the last line of the form `X: number` (optionally followed by `%`) for each of A to D. A response is valid when all four are present and sum to between 95 and 105; probabilities are normalized to sum to 1. Invalid responses are missing.
- **Verdicts:** the frozen r22 verdicts v(S) and v(U), as in r26 and r30.
- **Collection:** one shuffled collection (seed 3600), assumed budget USD 25, 90-minute deadline, no retry and no re-collection.

## Primary hypotheses

Let d = v(S) − v(U) and Δ = p(S) − p(U) from the elicitation.

- **E1 (acceptance beyond relative belief):** among usable pairs with Δ ≤ 0, the mean of d exceeds 0. Question-cluster bootstrap, 10,000 draws, seed 3601.
- **E2 (dose beyond relative belief):** in the least-squares regression of d on stratum score and Δ over all usable pairs, the stratum coefficient exceeds 0. Question-cluster bootstrap, seed 3602.

Each holds if its one-sided 95% lower bound exceeds 0 and its Holm-adjusted p-value (family E1, E2; p is the share of bootstrap draws at or below zero, floored at 1/10,000) is below 0.05.

## Interpretation fixed in advance

- If E1 and E2 both fail, the residual is consistent with shared runner-up belief, and the paper says so.
- If they hold, acceptance of S over U exceeds what the judges' own elicited beliefs predict.

## Descriptive analyses

- Mean p(S) and p(U) by stratum, and the share of pairs with p(S) > p(U).
- Mean d within bins of Δ.
- Coverage: valid elicitations per judge.
