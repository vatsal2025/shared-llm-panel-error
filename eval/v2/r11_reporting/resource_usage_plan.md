# Retrospective B/E resource reporting plan

This plan is written before computing the new resource summaries. It is a retrospective description of already collected records, motivated by a committed review finding; it is not a prospective experiment or an independent validation of provider billing. The original requests, responses, cohorts, and execution policy remain unchanged. No requests, retries, inference, training, source fetching, or tokenization services will run.

## Units and denominators

The primary comparison is the main-stage B (bare proposal) versus E (the same proposal with its cached passage) inventory. An attempted request is the resource-accounting unit, including failed, unparsed, interrupted, or usage-incomplete attempts. A matched B/E pair has the same question, proposal kind, requested model, and route. Resource usage will not be filtered by correctness, verdict parsing, or source-audit eligibility. The three proposal kinds remain identifiable; pooled per-condition totals describe this experimental mix, not a natural deployment mix.

The main comparison will report full-inventory counts, observed usage coverage, and matched complete-usage counts separately. A five-judge proposal evaluation is a separate derived denominator; averages over the experiment's three proposal kinds are not costs per unique question or estimates for a different workload. Pilot and source-audit costs will be reported separately and will never enter the B/E comparison.

## Length and token summaries

Use the exact saved request body and prepared inventory to verify the system/user messages, condition, route, and prompt hashes. Describe unique harvested passages and request prompts using explicitly labeled Unicode-character and UTF-8-byte counts, with minimum, quartiles, median, and maximum. These lengths are not token counts. Report per-request input tokens only when supplied by the provider usage object. Keep requested model and route separate because tokenizers and service behavior can differ; do not compare a cross-provider token sum as if it came from one tokenizer. For matched complete B/E usage, summarize within-route prompt-token differences and ratios without implying passage-only tokenization or a fixed token multiplier.

Preserve all reported usage fields, including cached-input and reasoning details. Prompt totals include cached tokens where the provider reports them; distinguish absent cache detail from an explicit zero. Completion totals already include reasoning where the recorded API convention and consistency checks support that interpretation. Do not add reasoning twice, infer absent fields, or assume that a cache hit is free.

## Accounting

Read the actual execution-config price assumptions and stage-bound collector versions. Reconstruct the recorded reservation policy and debit arithmetic, and reconcile them with every saved attempt. At the recorded assumed prices, report nominal usage cost for records with complete internally consistent usage and the separate allowance retained for incomplete usage. The combined ledger debit is a bookkeeping total, not a verified invoice. The policy's serialized-byte input allowance is an operational assumption, not a tokenizer measurement or an unconditional billing bound. No cache discount will be invented: the original ledger uses its recorded input/output rates.

Use a compact main-text comparison of B/E observed input and completion usage by model/route plus a clearly labeled assumed-price debit summary. Report missing usage and any inconsistency explicitly. If the saved fields cannot support a comparison, mark it unmeasured instead of supplying a billing assumption. No latency, deployment throughput, passage-authentication cost, or full-pipeline resource claim will be inferred from these records.

## Artifacts and checks

Write a standalone standard-library reporting script, per-attempt accounting records, per-route/condition and matched-pair summaries, a readable report, generated `numbers_resource_usage.tex`, and provenance binding the plan, code, original dependencies, and outputs. Verify original dependency hashes before and after the summary. Retain all attempted rows in outputs and identify inventory entries without an attempt. Check B/E inventory matching, source/prompt/body hashes, stage/model/route accounting, complete/incomplete usage partitions, and totals. All manuscript quantities must be emitted through generated macros. A separate check may audit the saved-record calculations without rerunning collection or changing originals.

Reporting outputs and provenance will be deterministic; a separate run receipt may record time. An explicit output-directory option will support offline reproduction in scratch space without modifying original artifacts.
