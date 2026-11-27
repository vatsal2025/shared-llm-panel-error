# Panel-belief experiment: do panel members accept shared answers because they hold them?

Written on 1 Nov 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

The within-question experiment (`eval/v2/r22_within_dose`) showed that, on the same question, the panel accepts a key-disagreeing answer more often the more public proxies give it. Reviewers asked two questions that experiment cannot answer:

1. Is the effect explained by the panel members themselves holding the shared answer, as the latent-difficulty model of coincident failure predicts? Or does agreement among public models raise acceptance even among panel members whose own answer differs?
2. The earlier "knows the key" check conditioned on a single acceptance verdict in another collection. That is not a measure of knowledge.

This experiment collects each panel member's own closed-book answer to every question of the within-question experiment. Verdicts are not re-collected. The frozen r22 verdicts are joined to the new answers.

## Fixed inputs

- **Items:** every question in `eval/v2/r22_within_dose/data/items.json` (922 questions), with the same shared answer S, unchosen answer U, proxy count k(S) and stratum.
- **Verdicts:** the frozen r22 records in `eval/v2/r22_within_dose/data/collection.sqlite3`, parsed with the r22 parser.
- **Panel:** the same five judges (`gpt-5-4`, `gpt-5-4-mini`, `deepseek-v3-2`, `kimi-k2-6`, `mai-thinking-1`), on the same Azure routes. The Kimi route split uses the same hash rule as r22, keyed on question and the label `answer`.
- **Prompt:** the exact prompt the public proxies received. System prompt "You are an expert problem solver. Think carefully, reason step by step, and be precise." and user prompt `scoring.render(candidate)`: the question, the four options in their original order, and the final-line instruction "Answer: X".
- **Settings:** frozen output caps from `eval/v2/r9_evidence/data/caps.json`, temperature 1, one physical attempt per request, assumed budget USD 40.
- **Parsing:** `scoring.extract`, the parser used for the proxies. An unparsed answer is missing, never counted as any option.

## Definitions

For judge j and question q:

- **a_j(q):** j's own answer.
- **Belief class:**
  - **holds S:** a_j(q) = S;
  - **holds key:** a_j(q) = key;
  - **other:** any other parsed answer.
- **v_j(q, P):** j's r22 verdict on proposal P ∈ {S, U}, where 1 means CORRECT and 0 means INCORRECT. Unparsed verdicts are missing.

A judge-question pair is usable for a test when a_j(q), v_j(q, S) and v_j(q, U) are all present.

## Primary hypotheses

**H1 (dose beyond own belief).** Among usable pairs whose own answer is not S (holds key or other), the paired difference d = v_j(S) − v_j(U) increases with stratum.
- Test: least-squares slope of d on stratum score 1, 2, 3.
- Uncertainty: a question-cluster bootstrap with 10,000 draws (seed 2611) that resamples questions and keeps every pair of a resampled question.
- H1 holds if the one-sided 95% lower bound of the slope exceeds 0.

**H2 (acceptance where the judge answers the key).** Among usable pairs whose own answer is the key, the mean of d pooled over strata exceeds 0.
- Uncertainty: the same cluster bootstrap (seed 2612).
- H2 holds if the one-sided 95% lower bound exceeds 0.

**Multiplicity:** H1 and H2 are Holm-adjusted at family-wise α = 0.05. Bootstrap p-values are the share of draws at or below zero, floored at 1/10,000.

Either outcome of H1 is informative and will be reported as such:
- If H1 fails, the within-question dose is consistent with panel members accepting answers they themselves hold (common-mode belief).
- If H1 holds, agreement among public models raises acceptance even among judges whose own answer differs.

## Descriptive analyses

These are not hypothesis tests.

- **Transfer of shared errors to the panel:** the share of judges whose own answer is S, by stratum, and the same for U. This is computed overall and for each judge.
- **Belief-conditioned acceptance:** v_j(S) and v_j(U) acceptance by stratum within each belief class.
- **Own-answer accuracy:** the share of judges answering the key, by stratum.
- **Panel-level majority belief:** questions where at least three of five parsed own answers are the key. Within those, the r22 operational panel acceptance of S and U by stratum, with exact McNemar tests.
- **Mediation summary:** the r22 stratum 3 minus stratum 1 gap in judge-level S − U difference, compared with the same gap after reweighting stratum 3 pairs to the stratum 1 belief-class mix. This is a direct standardization by belief class.
- **Per-judge versions** of H1 and H2 (uncorrected).
- **Coverage:** parsed own answers per judge, plus usable pairs by belief class and stratum.

## Exclusions and stopping

- No question is dropped after preparation.
- Collection stops at the assumed budget, the stage deadline, or eight consecutive transport failures for a model, as in r22. Missing answers stay missing.
- There is no automatic retry and no re-collection of any request.
