# Completing the second-panel collection

Written on 2 Nov 2026 (IST, UTC+5:30), before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

The prespecified second-panel replication (`r29_second_panel`) was stopped by its frozen 90-minute deadline after the host killed its collector: 4,969 of 8,298 requests were admitted, and `gpt-4o` supplied most usable verdicts. Reviewers asked for the collection to be completed so that the replication is not driven by one judge. This experiment sends every request that `r29` never admitted, unchanged, and analyses the completed collection with the `r29` analysis.

## Inputs

- **Inventory:** `eval/v2/r29_second_panel/data/main_requests.json` (8,298 requests) and `items.json`, hash-bound below.
- **Already collected:** `eval/v2/r29_second_panel/data/collection.sqlite3`, read with SQLite's `immutable=1` so the file is not changed; its SHA-256 is bound below. Requests present there, whether they succeeded or failed, are not sent again (the `r29` protocol allows one physical attempt).
- **Requests sent here:** every inventory request absent from that ledger, with the identical system prompt, user prompt, model, temperature 1 and output cap 4,000 tokens from `r29`'s frozen `caps.json`, in the `r29` shuffled order, on the same Azure route. One physical attempt per request.
- **Budget:** USD 25 assumed at the `r29` list prices. There is no deadline; a stopped collector may be restarted, and it never re-sends an admitted request.

## Analysis

The `r29` analysis (`analyze.py`, same tests, seeds and panel rule) is run on the union of both ledgers, each request taking the single record that exists for it. The four prespecified tests and their Holm family are unchanged:

- **D1:** pooled over questions, panel acceptance of S exceeds that of U (one-sided exact McNemar).
- **D2:** the paired difference acc(S) − acc(U) increases with stratum (question bootstrap, seed 2911; one-sided 95% lower bound above 0).
- **B1:** among judge–question pairs whose own answer is not S, v(S) − v(U) increases with stratum (question-cluster bootstrap, seed 2912).
- **B2:** among pairs whose own answer is the key, the mean of v(S) − v(U) exceeds 0 (question-cluster bootstrap, seed 2913).

Descriptive: coverage per model, per-judge versions of each test, and the same tests on requests collected here only.

## Caveats fixed in advance

The two parts of the collection were sent about a day apart, and hosted models can change between days; the per-collection split is reported. Each request has exactly one attempt across both parts.

## Interpretation fixed in advance

If D1, D2 and B2 hold on the completed collection, the paper reports that the second panel replicates the central dose and the key-holder preference with all three judges contributing; B1 is reported as it falls. If any of D1, D2 or B2 fails, the paper reports the failure in place of the partial result.
