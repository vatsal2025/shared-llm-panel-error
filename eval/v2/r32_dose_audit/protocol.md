# Independent key audit of the within-question dose questions

Written on 2 Nov 2026, before any request for this audit. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

The within-question dose experiment (`eval/v2/r22_within_dose`) uses 922 questions. Only its 198 harvested questions had the blinded out-of-family source audit (`eval/v2/r23_independent_audit`); the other 724 had only the writer-side key check. A reviewer noted that if key ambiguity rises with proxy agreement, part of the dose slope could reflect ambiguous keys rather than acceptance of shared wrong answers. This audit gives the 724 questions the identical blinded audit, so the dose can be tested on questions whose key both independent readers uniquely support.

## Readers, prompt and packets

- **Readers:** `mistral-large-3` and `cohere-command-a`, the r23 readers, on the same Azure endpoint, temperature 1, at most 8,000 output tokens, up to six attempts after HTTP 429, HTTP 5xx or an empty response, never after a parsed answer.
- **Packets:** built for each of the 724 non-harvest questions with the r9 audit construction: options shuffled with `random.Random("source-audit-475-" + qid)`, the question, title and generating passage, and no key, proposal or outcome.
- **Prompt and parser:** the r9 audit prompt and `audit_response` from `eval/v2/r9_evidence/analyze.py`, unchanged.
- **Harvest labels:** the 198 harvested questions keep their frozen r23 labels from the same readers and prompt; they are not re-collected.
- **Budget:** USD 20 assumed spend; single collection run.

## Definitions, fixed in advance (the r23 rules)

- A reader **uniquely supports the key** when its only entailed option is the key, every asserted quotation occurs verbatim in the passage, the key's quotation is valid, and it reports no ambiguity and no ambiguity reasons.
- **Clear-key question:** both readers uniquely support the key.
- **S contradicted:** both readers label the shared answer S contradicted with a valid quotation.

## Primary hypotheses

On clear-key questions, using the frozen r22 operational panel decisions on S and on U:

- **K1:** panel acceptance of S exceeds that of U (one-sided exact McNemar).
- **K2:** the paired difference acc(S) − acc(U) increases with stratum: least-squares slope on stratum scores 1, 2, 3, question bootstrap with 10,000 draws (seed 3201); holds if the one-sided 95% lower bound exceeds 0.

K1 and K2 are Holm-adjusted at family-wise α = 0.05 (K2's p-value is the share of bootstrap draws at or below zero, floored at 1/10,000).

## Descriptive analyses

- Share of clear-key questions by stratum, testing directly whether key ambiguity rises with agreement.
- K1 and K2 on S-contradicted questions.
- The all-question dose slope adjusted for a clear-key indicator.
- Coverage and per-reader counts.

## Interpretation fixed in advance

If K1 and K2 hold on clear-key questions, the dose is not explained by ambiguous keys. If they fail, the paper reports that the dose cannot be separated from key ambiguity.
