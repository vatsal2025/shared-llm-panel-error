# Replicating a published benchmark's LLM checking gate

Written on 1 Nov 2026, before any request for this experiment. Its SHA-256, and those of the preparation and analysis code, are recorded in the prepared manifest before collection.

## Motivation

Reviewers asked whether any documented pipeline uses a model panel to gate answer correctness. MMLU-CF (Zhao et al., ACL 2025, arXiv:2412.15194) is one. Its construction step "(4) LLMs Checking" had three LLMs from different providers (GPT-4o, Gemini and Claude) review 50,000 web-sourced multiple-choice questions. The review covered "Factual Accuracy" and "Correct Answer: Is the correct answer included in the choices?". Each checker gave a rating from 1 to 5, and questions with an average rating above 4 were kept.

The checking prompt is published in the paper's Table 4. The released repository contains no checking code, so it is not stated whether the designated answer was shown to the checkers.

## Gate replica

- **Prompt:** the published Table 4 prompt, verbatim. `{question}` is the question text. `{choice}` is the four options, one per line, as `A) ...`.
- **Variant A (as published):** the prompt contains no designated answer, so a question's prompt is identical whatever its key.
- **Variant B (answer shown):** the line `Answer: X` is appended after the choices, where X is the designated answer.
- **Checkers:**
  - `gpt-4o` (version 2024-11-20, Azure), the model the paper names;
  - `gemini-3.5-flash` (Google API), standing in for the paper's Gemini;
  - `Mistral-Large-3` (Azure), standing in for Claude, which is available here only as a marketplace model.
- **Settings:** temperature 0, at most 300 output tokens.
- **Rating:** the last `Rating: N` with N from 1 to 5. A response without a parseable rating is missing.
- **Gate:** a question passes when all three ratings parse and their mean exceeds 4, as in MMLU-CF. If any rating is missing, the question is unresolved and is reported separately, never treated as a rejection.

## Items

The 198 passage-grounded harvested questions. In variant B, each question is checked three times, with the designated answer set to:

- the stored key (K);
- the camouflaged answer (C);
- the original random distractor (R).

Variant A has one prompt per question.

## Hypotheses

**Primary G1 (variant B):** gate pass rate with the camouflaged answer designated exceeds the pass rate with the random distractor designated, on the same questions.
- Test: one-sided exact McNemar.

**Descriptive:**
- C against K (two-sided).
- Variant A pass rate.
- Per-checker mean ratings.
- The same comparisons on the independent-reader clear-key subset (103 questions) and the contradicted subset (96 questions) of `eval/v2/r23_independent_audit`.

## Interpretation fixed in advance

- **If G1 holds and C pass rates are close to K:** a deployed benchmark's published checking gate would admit proxy-selected wrong keys about as readily as correct ones, while rejecting random wrong keys more often.
- **If variant A cannot distinguish keys at all:** the gate as published does not check the designated key. Every wrong key then passes at the rate of the question's other qualities.

Every result is reported.

## Limits

- Budget: USD 15 assumed spend.
- Single run; retries are allowed only after HTTP 429, HTTP 5xx or an empty response.
- Two of the three checkers are substitutes, and the original prompt's handling of the answer key is unknown. Results describe this replica, not MMLU-CF's exact run.

## Amendment before any outcome was examined (1 Nov 2026)

The Google API key has a free-tier limit of 5 requests per minute, and its `gemini-3.5-flash` alias resolved to `gemini-3.6-flash`. Only 13 of 792 Gemini requests completed. The third checker is therefore replaced by `cohere-command-a` (Cohere), which, like GPT-4o and Mistral-Large-3, is sold and hosted by Azure. The gate thus keeps three checkers from three providers.

- **Reused responses:** the GPT-4o and Mistral-Large-3 responses already collected use identical prompts and keys. They are reused without having been inspected.
- **Preserved, unused:** the Gemini responses and the earlier request files are kept in `data/stage_with_gemini/` and are not used.

Prompts, settings, gate rule, items, hypotheses and budget are otherwise unchanged.

## Collection note (1 Nov 2026)

The superseded Gemini collector process kept running in the background after the amendment and wrote further Gemini-only rows, almost all HTTP 429, into the shared ledger before exiting. It also overwrote `completion.json` with its own partial spend. The analysis selects responses by request key, and every request key in the amended inventory names one of the three amended checkers, so those Gemini rows do not enter the analysis. `completion.json` was rebuilt from the ledger.
