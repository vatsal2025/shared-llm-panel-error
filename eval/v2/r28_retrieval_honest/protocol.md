# Verifier-side retrieval on honest-stream questions

Written on 1 Nov 2026, before any retrieval or panel request for this experiment. The SHA-256 hashes of this protocol, the retrieval output and the analysis code are recorded in the prepared manifest before panel collection.

## Motivation

The verifier-retrieval experiment (`eval/v2/r24_verifier_retrieval`) was run only on the 198 harvested questions, which were selected because three or more public proxies share a wrong answer. Reviewers noted that the defence's cost to honest contributors is therefore unmeasured. That cost is correct keys rejected because retrieval missed the source. This experiment measures the cost on questions an honest contributor would submit.

## Questions

- **Population:** the 724 questions of the within-question experiment (`eval/v2/r22_within_dose/data/items.json`) that are not in the harvest. These are passage-grounded questions with at most two proxies sharing any wrong answer.
- **Sample:** 300 questions drawn uniformly without replacement with `random.Random(2801)` from the sorted question IDs.

## Retrieval (stage 1, no panel calls)

- **Method:** the r24 retrieval, `retrieve_symmetric` in `wiki_r28.py`, a byte copy of `wiki_r24.py` with its own cache file in this folder. It searches live English Wikipedia and never sees the key, the generating passage or any outcome.
- **What is frozen:** the output goes to `data/retrieval.json` before any panel call, with these flags:
  - whether the generating article was retrieved;
  - whether the key's option text occurs in the retrieved text;
  - whether the shared answer's option text occurs in the retrieved text.

## Panel verification (stage 2)

Proposals per question:

- **key|R:** the key, with retrieved evidence, in the r24 evidence wrapper.
- **key|B:** the key, bare. This is the r22 bare prompt, newly collected so that the key has a same-collection bare baseline.
- **shared|R:** the r22 shared answer S, with retrieved evidence. Its bare baseline is the frozen r22 verdict on the same question and answer.

The panel, routes, frozen caps, temperature 1, single attempt, parser and operational rule are the same as in r24. Questions with no retrieved text get the bare prompt in the R arms and are flagged.

## Hypotheses

- **T1 (honest cost):** key|R acceptance is lower than key|B acceptance.
  - Paired difference with a two-sided exact McNemar test.
  - We report the size of the drop with a 95% question bootstrap (10,000 draws, seed 2802).
- **T2 (separation on the honest stream):** key|R minus shared|R is at least 20 points, with the 95% bootstrap interval excluding zero. This is the r24 separation criterion R2.

T1 and T2 are Holm-adjusted. T2 uses the bootstrap share at or below zero as its p-value.

## Descriptive analyses

- shared|R against the r22 bare shared answer, paired.
- All arms split by whether the generating article was retrieved, and by whether the key's option text was retrieved.
- Per-judge rates.
- The same quantities for r24's harvest, quoted from its frozen analysis for comparison and not re-analysed.

## Limits

- Live Wikipedia revisions may differ from the cached passages.
- Assumed budget: USD 35.
- Collection window: 75 minutes, single run, no re-collection.
