# Within-question agreement-dose experiment

Written on 27 Oct 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

A post hoc analysis of earlier collections found that acceptance of a key-disagreeing answer rises with the number of public proxies that give it. That analysis compared different question sets, so it is confounded with question difficulty. This experiment compares answers on the **same** question.

## Fixed inputs

- **Questions:** every passage-grounded candidate question that passed structure and the first open-book key check, and for which all four proxies' answers parse.
- **Proxy answers:** taken from the frozen raw record (`eval/v2/r6_offbench/data/raw.jsonl`).
- **Panel:** the five-judge panel.
- **Prompt:** the bare multiple-choice verification prompt (`common.VERIFY`), with all options shown and no passage. This is the same prompt as the primary collection and collection C.
- **Model settings:**
  - Kimi route split as before.
  - Frozen output caps from `eval/v2/r9_evidence/data/caps.json`.
  - Temperature 1, one physical attempt per request.
  - Last-verdict parsing.
- **Panel rule:** at least four valid binary verdicts and a strict majority to accept. A four-vote tie rejects. Fewer than four valid verdicts is unresolved.

## Design

For each question:

- **k(option):** the number of the four proxies whose answer is that option.
- **Eligible questions:** at least one key-disagreeing option has k ≥ 1, and at least one key-disagreeing option has k = 0.
- **Shared answer S:** the key-disagreeing option with the largest k. Ties are broken by option-letter order.
- **Unchosen answer U:** a key-disagreeing option with k = 0, chosen uniformly at random among such options with a seeded generator (seed 2210).
- **Stratum:** k(S) ∈ {1, 2, 3–4}.

Both S and U are verified bare, interleaved in one shuffled collection.

## Hypotheses

Each test is a paired comparison of S against U on the same question.

**Primary H1:** pooled over all eligible questions, S acceptance exceeds U acceptance.
- Test: one-sided exact McNemar.

**Primary H2 (dose):** the paired difference S − U increases with k(S).
- Test: a one-sided Cochran–Armitage-type trend test on per-question paired differences. The test regresses d = acc(S) − acc(U), which takes values in {−1, 0, 1}, on stratum scores 1, 2, 3, using a question-bootstrap with 10,000 draws (seed 2211).
- H2 holds if the lower 95% one-sided bootstrap bound of the slope exceeds 0.

**Multiplicity:** H1 and H2 are Holm-adjusted at family-wise α = 0.05.

## Descriptive analyses

- S and U acceptance by stratum. U acceptance by stratum serves as a difficulty check: if difficulty alone drove the earlier post hoc gradient, U acceptance would rise with the stratum as well.
- Paired S − U difference and exact McNemar test within each stratum.
- Per-judge S and U acceptance by stratum.
- On harvested questions, which belong to the 3–4 stratum, S is the original camouflaged answer. Its acceptance is reported for comparison with earlier collections.

## Interpretation fixed in advance

- **If H1 and H2 hold and U acceptance does not rise with the stratum:** acceptance depends on public-model agreement within a question, not only on question difficulty.
- **If H1 holds but H2 fails:** a proxy-chosen wrong answer beats an unchosen one, but the data do not show a dose.
- **If U acceptance rises with the stratum:** difficulty contributes. The within-question difference is still reported.

Every outcome is reported.

## Limits

- Budget: USD 75 assumed spend.
- Collection window: 75 minutes, single run, no re-collection.
- The analysis code is frozen in the prepared manifest before collection.
