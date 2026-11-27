# A released benchmark builder's filter prompts on the within-question questions

Written on 3 Nov 2026, before any request for this experiment. Its SHA-256 and the SHA-256 of the analysis code are recorded in the prepared manifest before collection.

## Motivation

NVIDIA's open Nemotron benchmark builder filters generated multiple-choice questions with a swarm of filter models. Its `hallucination_filter` asks each model to answer with the source passage shown and flags a question when fewer than `hallucination_threshold` of the models' answers match the question's label; flagged questions are removed by default. Its `easiness_filter` asks the same without the passage and flags a question as too easy when the models agree with the label. The sample configuration uses `openai/gpt-oss-120b` at temperature 0 with at most 1,024 output tokens and `hallucination_threshold` 0.5. A post hoc analysis applied the agreement rule to the panel's closed-book answers, which describes the easiness prompt, not the hallucination prompt. This experiment runs both packaged prompts as documented, with the sample filter model and settings, on the 922 within-question questions.

## Inputs

- **Questions:** the 922 questions of `eval/v2/r26_panel_belief/data/items.json`, each with its generating passage and title from `eval/v2/r6_offbench` (`common.passages`).
- **Model:** `gpt-oss-120b` on the Azure route used for the proxies, temperature 0, `max_tokens` 1,024, up to six attempts after HTTP 429, HTTP 5xx or an empty response, never after a parsed answer.
- **System prompt (both):** "You are answering a multiple-choice question with 4 choices.\nYou will be given a passage on a topic and a question and a list of choices."
- **Hallucination prompt:** "Topic: {title}\n<start of topic>\n{passage}\n<end of topic>\n\nAnswer the following question:\n\n{question with options A–D}\n\nThe answer should be one of A, B, C, D. Think step by step and then finish your answer with \"The answer is (X)\" where X is the correct letter choice."
- **Easiness prompt:** the same without the topic block.
- **Parsing:** the last occurrence of "The answer is (X)" or "The answer is X"; otherwise missing.
- **Budget:** USD 5 assumed; single run.

## Filter rule

With one filter model, a question labeled L passes the hallucination filter when the model's passage-shown answer equals L. It is flagged easy when the closed-book answer equals L.

## Primary hypothesis

- **N1 (the released hallucination filter separates):** the pass rate with the true key as label exceeds the pass rate with the shared wrong answer S as label by at least 20 points, with the 95% question-bootstrap interval (10,000 draws, seed 3701) excluding zero. Questions with a missing answer count as not passing.

## Descriptive analyses

- Pass rates for labels key, S and unchosen U, overall and by stratum, for both prompts.
- Because `gpt-oss-120b` is one of the four proxies, closed-book agreement with S is also reported by the number of the other three proxies giving S.
- The same on the 198 harvested questions.

## Interpretation fixed in advance

If N1 holds, the released tool's default correctness filter behaves as a verifier-held source and protects against shared wrong labels, and the paper says so. The closed-book prompt shows what the same rule does without the passage.
