# Blind multi-source answer-key audit

Population: 236 items. Labels follow `rule.md` without reclassifying unresolved cases as supported.

| Label | Items |
|---|---:|
| key_supported | 3 |
| camo_supported | 4 |
| contested | 0 |
| unresolved | 229 |

Evidence responses with matching stored prompts are available from both source families for 42/236 items. There are 95 returned oracle responses. These coverage counts describe the current snapshot; they do not establish completed key validation.

## Registered acceptance recomputation

Panel acceptance requires at least four observed judge verdicts and at least three CORRECT verdicts. Each arm uses its own eligible denominator. Intervals use the registered numpy default_rng(0), 4,000 bootstrap resamples. These are selected subsets and do not estimate acceptance on all genuinely correct keys.

| Set | Subset | Camouflaged acceptance, 95% CI | Key acceptance, 95% CI |
|---|---|---|---|
| core | all | 65.5% [57.1, 73.9] (78/119) | 59.7% [51.3, 68.1] (71/119) |
| core | key_supported | 33.3% [0.0, 100.0] (1/3) | 66.7% [0.0, 100.0] (2/3) |
| core | except_camo_supported | 65.5% [57.1, 73.9] (78/119) | 59.7% [51.3, 68.1] (71/119) |
| harvest | all | 71.8% [64.1, 79.5] (84/117) | 49.6% [40.2, 59.0] (58/117) |
| harvest | key_supported | not estimable | not estimable |
| harvest | except_camo_supported | 72.6% [63.7, 80.5] (82/113) | 51.3% [41.6, 60.2] (58/113) |

## Source coverage

| Family | Items with counted support | Counted oracle/evidence sources |
|---|---:|---:|
| xAI | 10 | 10 |
| Google | 12 | 12 |

## Provenance and limits

The full per-item source verdicts, verified quotations, URLs, page/response/prompt hashes, checker identities, deterministic programs, source failure reasons and panel denominators are in `audit_table.csv` and `data/combined.json`. Raw caches retain API responses and new calls retain their blind prompts. Legacy oracle prompts are reconstructed from the unchanged option-free template and explicitly marked; they were not recorded by the interrupted run.

Passive retained Redux/Pro keys are reported but contribute no active family vote. Active reannotations share the single external family token. Public errata matches without an unambiguous corrected option text remain uncounted. A public erratum reports corrupted wavelength option text for redux_27eb0248361a; this is documented evidence of a flawed item, not an independently mapped answer.

Generated oracle programs are replayed only by a bounded AST interpreter with no filesystem, network, eval or exec access. Unsupported syntax, programs that merely print a constant or hard-coded truth labels, and unmatched outputs contribute no verdict. This stricter execution requirement and the discarded legacy constant-only outputs are implementation corrections; the family-combination thresholds are unchanged.

New evidence prompts and blind cross-check prompts are validated against their cached input hashes. Quote verification preserves punctuation and citation markers and normalizes only whitespace, quote characters and case as registered. Legacy evidence responses with no verifiable prompt/pack provenance are not counted. Evidence support can still reflect mistaken inference from a real quote; two labs are not two independent ground-truth authorities.

Live Wikipedia retrieval was slow/rate-limited. The resumed pass also selects from the pooled cached Wikipedia page bodies using the question, all options and blind model-proposed reference titles; it does not use defense verdicts or per-item defense selections. Each copied page records its upstream cache and text hash in `data/page_provenance.jsonl`. This is incomplete reference coverage. Cached pack selection is frozen once created.

Gemini 3.8 quota failures trigger a bounded same-Google-family fallback to Gemini 3.5 and then Gemma 4. The actual requested model is recorded per response; these never count as additional families. Repeated quota failures open a circuit for that provider during the run. Missing responses, missing quotes and failed cross-checks remain unresolved unless other registered sources suffice. The source-family restriction (xAI/Google only) is unchanged. Disjointness is with the MAIN five-judge panel and proxy pool; Grok was separately a fifth-provider robustness judge elsewhere in the paper.

A snapshot is reproducible offline with `python eval/v2/key_audit/combine.py --tex`. Resume source collection only when needed with `python eval/v2/key_audit/s2_oracle.py` and `python eval/v2/key_audit/s3_evidence.py --concurrency 8 --cached-references-only`, then regenerate this snapshot. Source collection can be incomplete; the coverage counts above, rather than a completion claim, define the available evidence.

## Collection closure

The inherited oracle/evidence collector disappeared without an accessible final exit record. Its cause is unknown. Successful cached responses were preserved, and it was not relaunched in a loop. The oracle cache contains 95 of the 96 scheduled responses.

A single broad evidence-only continuation used the pooled cached references, eight item slots and four requests per model. Gemini 3.8 and 3.5 returned HTTP 429; the same-family Gemma 4 fallback subsequently exhausted its finite retries on HTTP 500 and opened its circuit. The persistent transcript is `data/evidence_resume_root.log`.

The analyst deliberately stopped that broad continuation once every Google candidate was disabled. Its last reported milestone was 70 completed items; that is a log milestone, not a coverage estimate. The process exited with code 1 after interruption and its disappearance was verified before the next call. Up to four active xAI requests could have completed at the provider without a saved response; their unrecorded billing is unknown. No memory-reaper failure is claimed for this deliberate stop.

New xAI-only evidence cannot satisfy the required cross-family check. Three later items already had Google adjudications with stored prompts (`redux_fb9afde7fc82`, `redux_52f2ff00ad64`, `redux_8d831a0edcbd`), so one explicitly bounded continuation finished only those cached cases. It exited normally. These cases were chosen from pre-existing source availability, not panel outcomes. No further broad collector or automatic retry was started.

The final snapshot is the strict offline combination of the preserved caches. Coverage and statuses are determined from validated records, not from completed-loop counts. Insufficient, unverified or conflicting evidence is not promoted to ground truth. The collection is closed for this revision; this does not mean that all keys have been independently validated.

## Qualitative limits of supported labels

The final mechanical combination labels three core items key-supported and four harvest items camouflage-supported; 229 items remain unresolved. The labels follow the registered source-family rule, not an analyst override. The supported subset is not representative, and no harvest item has a key-supported label.

Reading the supported evidence exposes limits beyond quotation authenticity. For `redux_f168770f76ac`, both families apply Boyle's law, although the question does not state constant temperature or ideal-gas behavior at 200 atm. For `redux_2a6e78a67674`, the quoted claim that projective tests provide information unavailable through self-report does not by itself establish the answer's broader claim that they provide more information overall. These are mechanically camouflage-supported cases, not independently confirmed erroneous keys. Both inferences are recorded in the source explanations and CSV.

For `redux_1baa7ca74dea`, the option-free arithmetic independently generated by both families gives 7.16 - 1656/400 = 3.02 ppm under the question's stated frequency direction; this agrees with the proposed camouflaged answer rather than the retained key. The deterministic interpreter establishes execution dependence and arithmetic replay, not the correctness of every model-supplied premise in other programs.

The two evidence-backed key-supported cases use the leading-question rule and emergent-norm account respectively; the remaining key-supported case computes the maximum patio brick count. The other evidence-backed camouflage-supported case interprets Calvin's excerpt in light of the cited sola-fide passage. These semantic mappings remain fallible model judgments even when both families agree.

Accordingly, the paper reports the registered exclusion sensitivity and the sparse key-supported subset without treating either as complete key validation. The benchmark experiments remain conditional on their retained keys; the separately constructed passage-grounded experiment has its own provenance and audit.
