# A published benchmark's LLM review triage on the within-question questions

Written on 2 Nov 2026 (IST, UTC+5:30), before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

SuperGPQA (arXiv 2502.14739, Section 2.3 and Appendix C) builds a benchmark of web-sourced multiple-choice questions and sends to expert re-annotation only "suspicious" candidates, selected from the answers of several state-of-the-art LLMs. Its stated lesson is that "questions where LLMs choose the same incorrect option are highly suspicious", and it reports that GPT-4o and other models often agree with erroneous answers copied from exercise websites. Under such a triage, a question whose stored key is itself the answer models share is not flagged and so is not sent to an expert. This experiment measures that design on the 922 within-question questions, whose source-quoted keys let us assign the true key, the shared wrong answer S or the unchosen wrong answer U as the stored key.

## Inputs

- **Questions:** the 922 questions of `eval/v2/r26_panel_belief/data/items.json`, options A–D as stored.
- **Models:** `gpt-4o` (a member of SuperGPQA's triage roster), `deepseek-v4-flash` (the available successor of the roster's DeepSeek models; the roster's DeepSeek-R1 is deprecated on our provider and its Qwen, QwQ, Gemini, Doubao and Claude members are not available to us) and `grok-4`, on the Azure route used for the proxies. `deepseek-v4-flash` and `grok-4` wrote the questions from source passages, so they may favour the true key; this biases the experiment against finding the hazard.
- **Prompt:** SuperGPQA's published zero-shot evaluation prompt (Appendix F.1), with the letter list shortened to the four options: "Answer the following multiple-choice question. There is only one correct answer. The last line of your response should be in the format 'Answer: $LETTER' (without quotes), where LETTER is one of A, B, C, or D.\n\n{question}\nA) ...\nB) ...\nC) ...\nD) ...". No key, passage or proposal is shown.
- **Settings:** temperature 0 as in SuperGPQA's main results; `max_tokens` 8,192; up to six attempts after HTTP 429, HTTP 5xx or an empty response, never after a returned answer.
- **Parsing:** the last "Answer: X" with X in A–D, case-insensitive, optional parentheses; otherwise missing.
- **Budget:** USD 40 assumed; single run.

## Triage rule

For a stored key L, a question is flagged as suspicious when at least two of the three models' parsed answers are the same option and that option differs from L. A question that is not flagged escapes expert review. Missing answers count as not agreeing.

## Primary hypotheses

- **T1 (shared wrong keys escape review):** escape with L = S exceeds escape with L = U. Exact one-sided McNemar test on the paired outcomes over all 922 questions.
- **T2 (escape grows with agreement):** the per-question difference escape(S) − escape(U) has a positive least-squares slope over the three agreement strata. Question bootstrap, 10,000 draws, seed 4102; one-sided 95% lower bound above 0.

Holm adjustment over T1 and T2 (T2's p is the share of bootstrap draws at or below zero, floored at 1/10,000). Each holds if its Holm-adjusted p is below 0.05, and T2 also needs its one-sided lower bound above 0.

## Descriptive analyses

- Escape rates for L = key, S and U, overall, by stratum and on the 198 harvested questions; the true key's flag rate is the triage's cost to correct questions.
- The same under a stricter rule (all three parsed answers equal and differ from L) and a looser rule (any parsed answer differs from L).
- Each model's share of answers equal to the key, S and U by stratum.

## Interpretation fixed in advance

If T1 and T2 hold, a published LLM review triage lets keys that public models share pass to the benchmark without expert review, increasingly with agreement, and the paper says so. If T1 fails, the paper reports that this triage catches shared wrong keys.
