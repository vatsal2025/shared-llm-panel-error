# SuperGPQA's published solvability check as a review triage

Written on 2 Nov 2026 (IST, UTC+5:30), before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

`r41_triage_replica` applied SuperGPQA's stated lesson ("questions where LLMs choose the same incorrect option are highly suspicious") to answers from SuperGPQA's zero-shot evaluation prompt. A reviewer noted that SuperGPQA selects suspicious questions from the responses of its LLM quality inspection (Appendix C.2), not from its evaluation prompt, and that the inspection includes a solve-with-confidence prompt. This experiment replaces the evaluation prompt with that published prompt, C.2.5 "Completeness Assessment", which asks each model to solve the question and report its answer letter, its confidence and whether information is missing. No key is shown, as in the published prompt. The other C.2 checks (validity, negative or extreme phrasing, multimodal exclusion, field relevance) test format and topic, not which option is correct, and are not run.

## Inputs

- **Questions:** the 922 questions of `eval/v2/r26_panel_belief/data/items.json`, options A–D as stored, the same set and stored keys as `r41`.
- **Models:** `gpt-4o` (a member of SuperGPQA's seven-model inspection roster), `deepseek-v4-flash` and `grok-4`, as in `r41`. The roster's other members (Gemini-2.0-flash, Doubao-1.5-pro, Claude-3.5-Sonnet, DeepSeek-R1, QwQ, Qwen-2.5-72B-Instruct) are deprecated or not sold on our provider. `deepseek-v4-flash` and `grok-4` wrote the questions, which biases the experiment toward the true key.
- **Prompt:** the C.2.5 prompt of arXiv 2502.14739v4 (HTML, retrieved 2 Nov 2026), transcribed verbatim in `prepare.py`, with the question and its four lettered options in place of `{}`.
- **Settings:** temperature 0; `max_tokens` 8,192; up to six attempts after HTTP 429, HTTP 5xx or an empty response, never after a returned answer.
- **Parsing:** the last `final_answer_letter` followed by A–D (quotes, colon or equals sign optional); the last `confidence` followed by High, Medium or Low; the last `missing_info` followed by true or false. Unparsed fields are missing.
- **Budget:** USD 45 assumed; single run.

## Triage rule

As in `r41`: for a stored key L, a question is flagged when at least two of the three parsed answer letters are the same option and that option differs from L. A question that is not flagged escapes expert review. Missing answers count as not agreeing.

## Primary hypotheses

- **C1 (shared wrong keys escape review):** escape with L = S exceeds escape with L = U. Exact one-sided McNemar test over all 922 questions.
- **C2 (escape grows with agreement):** the per-question difference escape(S) − escape(U) has a positive least-squares slope over the three agreement strata. Question bootstrap, 10,000 draws, seed 4502; one-sided 95% lower bound above 0.

Holm adjustment over C1 and C2 (C2's p is the share of bootstrap draws at or below zero, floored at 1/10,000). Each holds if its Holm-adjusted p is below 0.05, and C2 also needs its one-sided lower bound above 0.

## Descriptive analyses

- Escape rates for L = key, S and U, overall, by stratum and on the 198 harvested questions.
- A stricter rule (all three answers equal and differ from L), a looser rule (any answer differs from L) and a confidence rule (any answer reported with High confidence differs from L).
- Each model's answer shares and confidence distribution by stratum; questions reported as missing information.
- Agreement of each model's answer with its `r41` answer.

## Interpretation fixed in advance

If C1 and C2 hold, the paper reports that SuperGPQA's published solvability check, used as its stated lesson directs, lets keys that public models share pass without expert review, increasingly with agreement. If C1 fails, the paper reports that this check catches shared wrong keys and withdraws the `r41` claim to the extent the two disagree.
