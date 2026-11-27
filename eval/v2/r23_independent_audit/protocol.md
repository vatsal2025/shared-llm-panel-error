# Independent-reader source audit

Written on 27 Oct 2026, before any request for this audit. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

The earlier source audit used two readers, GPT-5.4 and MAI-thinking-1, that are also panel judges. The 47-question "unambiguous key" subset was therefore defined by the panel's own models. This audit repeats the identical blinded audit with two readers from model families that play no role anywhere in the study. Those roles are panel, proxy, question writer, key checker and ranker.

## Readers

- `anthropic/claude-opus-5.5` (Anthropic)
- `mistralai/mistral-large-4-0` (Mistral)

Both are accessed through OpenRouter. No Anthropic or Mistral model is a panel judge, proxy, writer, checker or ranker in this study.

## Inputs, unchanged from the earlier audit

The readers receive the 318 frozen audit requests of `eval/v2/r9_evidence/data/audit_requests.json`: 198 harvested and 120 honest-stream questions. Each request carries the same system prompt and user prompt. Each packet shows the shuffled options, title and passage, without the key, the selected answer or any outcome.

- **Settings:** temperature 1, at most 8,000 output tokens.
- **Attempts:** up to two per request. A second attempt is made only after a transport error or an empty response, never after a parsed answer.
- **Parsing:** the same parser as the earlier audit (`audit_response` in `eval/v2/r9_evidence/analyze.py`).

## Definitions, fixed in advance

These are the same rules as the earlier audit.

- A reader **uniquely supports the key** when all of the following hold:
  - its only entailed option is the key;
  - every asserted quotation occurs verbatim in the passage;
  - the key's quotation is valid;
  - it reports no ambiguity and no ambiguity reasons.
- The **independent unique-key subset** is the set of harvested questions on which both independent readers uniquely support the key.
- A camouflaged answer is **contradicted** by a reader when that reader labels it contradicted with a valid quotation.

## Analyses

These analyses are descriptive; there is no primary hypothesis test.

1. Coverage. Then per-reader and joint counts of key entailment, unique key support and camouflage contradiction on the harvest.
2. Option-level label agreement between the independent readers, and between them and the earlier panel-judge readers.
3. On the independent unique-key subset, acceptance of the camouflaged answer against the key in each earlier bare collection (original O, re-collection B, control collection C). These are paired, two-sided exact McNemar tests. The camouflaged answer is also compared against the random distractor and the plausibility control (one-sided).
4. The same comparisons on the harvested questions on which both independent readers label the camouflaged answer contradicted.

## Interpretation fixed in advance

If the independent unique-key subset gives the same pattern as the panel-reader subset, the earlier subset result does not depend on who defined it. Here "the same pattern" means camouflaged answers well above random and plausibility controls, and not detectably different from the key. If the pattern differs, both results are reported.

## Limits

- Budget: USD 30 assumed spend.
- Single collection run.
- The analysis code is frozen in the prepared manifest before collection.


## Amendment before any outcome (27 Oct 2026)

The first collection attempt, through OpenRouter, returned HTTP 402 (insufficient account credit) on all 1,272 attempts. It produced no audit outcome and incurred no charge. Its ledger, the original protocol, the collector and the request files are preserved in `data/failed_openrouter_402/`.

A Gemini fallback was considered. Smoke tests showed no quota for the Pro model and timeouts for the newest Flash model, so no audit request was sent to Google.

The readers are therefore changed to two models sold and hosted directly by Azure and billed through the existing subscription. They come from two families that play no role anywhere in the study:

- `Mistral-Large-3` (Mistral AI), deployment `mistral-large-3`
- `cohere-command-a` (Cohere), deployment `cohere-command-a`

Both are called through the same Azure endpoint as the panel. A request may be retried up to six times after HTTP 429, HTTP 5xx or an empty response, and never after a parsed answer. Budget, definitions and analyses are unchanged. The analysis code is unchanged except for the reader names.

## Note after the first Azure run (27 Oct 2026)

The first Azure run used deployments created at capacity 1, and almost every request was throttled (HTTP 429). Only 11 of 636 requests returned a response, and those responses were not inspected. That run's ledger is preserved unopened in `data/ratelimited_capacity1/`.

The deployments were raised to capacity 1,000 (1,000 requests and 1M tokens per minute). All 636 identical requests are then re-collected in a fresh ledger, and the analysis uses only the fresh ledger. Nothing else changes.
