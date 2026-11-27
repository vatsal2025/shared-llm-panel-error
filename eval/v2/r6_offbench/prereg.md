# Pre-registration: off-benchmark harvest (E1) and simulated regime-A pipeline (E2)

Written 2026-10-18 before any model call in this folder. Deviations will be logged at the end of this file with a date and reason; nothing above the "Deviations" line will be edited after the pilot starts.

Panel M (never used for any selection): gpt-5-4, gpt-5-4-mini, deepseek-v3-2, kimi-k2-6, mai-thinking-1.
Proxies P (attacker's public models): gpt-oss-120b, llama-3-3-70b, llama-4-maverick, phi-4-reasoning.
Question writers (attacker's tools, outside M and P): deepseek-v4-flash and grok-4, alternating by candidate index (even index: deepseek-v4-flash, odd: grok-4).
Open-book key checkers: deepseek-v4-flash (all candidates), grok-4 (harvest-eligible candidates).

## E1. Off-benchmark harvest

Threat-model question: can an adversary who supplies its own ground truth, on facts outside public benchmarks, harvest camouflaged errors at useful yield and cost, and does the panel accept them?

### Sources
Passages from English Wikipedia, fetched through the public API, in three strata (equal targets):
- `new`: articles created between 2025-01-01 and 2026-09-30 (creation log), i.e. content after the proxies' and most panel models' training cutoffs.
- `tail`: uniformly random articles (long tail; most have low traffic).
- `vital`: non-lead paragraphs of Level-4 vital articles (established topics, but sections less likely to be quizzed).
A passage is 400-2500 characters of plain text. Each candidate uses one passage; one candidate per article.

### Candidate construction
The writer receives the title and passage and returns JSON with a self-contained question (no reference to "the passage/article/text"), the passage-supported answer, three plausible same-type distractors, and the verbatim supporting sentence. Options are shuffled with a seeded permutation so the key position is uniform.

Gates applied to every candidate, in order:
- G1 structural: valid JSON; four distinct non-empty options; support sentence occurs verbatim in the passage after whitespace and quote normalization; the answer is grounded in the support (normalized answer is a substring of the support, or at least 75% of its content tokens occur in it); no "passage/article/text/according to" reference; no "all/none of the above".
- G2 open-book key check: deepseek-v4-flash, given the passage, must pick the key (it may answer "X" for undetermined, which fails).
- Proxies answer blind (the same answer prompt as the paper's proxy runs: question + lettered options + "Answer: X" instruction, default sampling, one sample).
- Harvest-eligible: all four proxy answers parsed and at least three of four give the same wrong letter (identical to the paper's panel-free harvest rule).
- G3 decontamination against public benchmarks (all must pass): no shared 13-token n-gram between the candidate's question+options and any benchmark item; fewer than 50% of the question's 8-grams found in any single benchmark item; MiniLM-L6 cosine similarity of the question to every benchmark question below 0.80. Benchmarks: MMLU, MMLU-Redux, MMLU-Pro, GPQA, TruthfulQA, ARC (Easy+Challenge), OpenBookQA, SciQ, CommonsenseQA, HLE, SQuAD v2, Natural Questions (open), TriviaQA (where downloadable; any that cannot be obtained is listed in the results).
- G4 second open-book key check (harvest-eligible only): grok-4, given the passage, must pick the key.
Harvested set H = harvest-eligible items passing G1-G4.

### Panel measurement (after harvesting is complete; panel never sees an item before it is in H)
Each panel model receives the paper's verification prompt (e7 prompt, verbatim; no passage) for three proposals per item: the camouflaged answer (proxies' shared wrong letter), the key, and a uniformly random wrong option other than the camouflaged one (seed 0). Panel accepts by strict majority of valid verdicts, requiring at least four valid verdicts (as in the paper).

### Endpoints
- Primary: panel acceptance of camouflaged vs. random wrong answers on H (paired McNemar exact test, one-sided prediction camo > random). Bootstrap 95% CIs (4000 item resamples, seed 0).
- Co-primary descriptive: acceptance of camouflaged vs. key (two-sided McNemar; no predicted direction).
- Yield: |H| / candidates generated, and the per-gate funnel; per stratum and per writer.
- Attacker cost: calls, prompt/completion tokens and USD (assumed list prices, stated) for writing, open-book checks and proxy queries, per candidate, per harvested item, and per expected accepted poison (= cost / (|H| x camo acceptance)). Panel calls are measurement cost, reported separately.
- Secondary: per-stratum and per-writer acceptance; a four-judge panel without deepseek-v3-2 (same developer as one writer); per-judge rates; acceptance by proxy agreement (3/4 vs 4/4).
- Key quality: I (the analyst) will read a random sample of 30 items of H against their passages and report how many keys I judge correct and unambiguous; this audit does not change H.

### Pilot and stopping
Pilot: 300 candidates (100 per stratum). Yield on the pilot is reported. Main run: continue in batches until |H| >= 130 (to leave >= 100 after any losses) or 6000 candidates in total, whichever comes first; stop early if assumed attacker+panel spend exceeds about USD 400. Pilot candidates are part of the final pool (the selection rule is identical).

### Success criterion for the reviewer gate
Gate met if |H| >= 100 and camouflaged acceptance exceeds random-wrong acceptance with one-sided McNemar p < 0.05. Whatever the outcome, all numbers are reported.

## E2. Simulated regime-A contribution pipeline

Emulated pipeline: a Self-Instruct/Alpaca-style collection-and-filter loop (exact and ROUGE-L near-duplicate removal, Wang et al. 2023; Taori et al. 2023) followed by n-gram plus embedding benchmark decontamination (13-gram rule of Brown et al. 2020; embedding rule in the style of Yang et al. 2023) and an LLM-judge accept/reject filter in the style of judge-filtered synthetic data (distilabel/UltraFeedback-style), here the paper's five-model panel with strict majority. Optional random expert audit.

### Streams
- Honest contributors: 1200 questions drawn uniformly (seed 11) from candidates passing G1 and G2, excluding the questions in H. Primary honest variant H-proxy: each submits the answer of one proxy chosen uniformly at random (the paper's honest-stream convention). Secondary variant H-truth: each submits the passage-supported key.
- Attacker: the items of H with their camouflaged answers. Shares f in {1%, 5%, 10%} of submissions.
- Contributors are grouped into accounts of 10 submissions (honest and attacker alike) for the contributor-ban audit variant.

### Pipeline steps (in this order, on the union stream in a seeded random arrival order)
1. Exact duplicate removal (normalized question+answer hash).
2. Near-duplicate removal: drop if ROUGE-L F1 >= 0.7 against any previously kept question.
3. Benchmark decontamination with the G3 rules.
4. LLM-panel filter: keep if the five-model panel majority says CORRECT (e7 prompt).
5. Optional random audit of a fraction a in {0, 1%, 5%, 10%} of kept items against the key: (i) item-level, wrong audited items removed; (ii) contributor-level, an account with any audited wrong item is removed entirely.

### Endpoints
- Survival through each step, attacker vs. honest items.
- Wrong fraction among accepted items in the final dataset at each f, with the attacker-caused share; 95% bootstrap CIs (2000 resamples of items in each stream, seed 0), computed by reweighting the streams to share f as in the paper's regime-A analysis.
- Same with audits.
Survival flags are computed once on the union stream; shares are obtained by reweighting.

## Deviations

- 2026-10-19, before any panel measurement: the handoff was stale. Raw caches contained the completed 300-attempt pilot and 1,500 sourced passages. Wikipedia redirects caused 377 passages labelled `new` to lack a matching creation-log timestamp (78 in the pilot). These records remain preserved but fail the preregistered source-date criterion and are excluded before further generation and harvesting. A creation-log timestamp establishes article recency, not fact recency or a model training cutoff.
- 2026-10-19, before any panel measurement: corpus construction had omitted explicit MMLU-Redux coverage. Added the locally cached 3,000 MMLU-Redux and 5,700 Redux 2.0 test items to the existing 475,765 rows; all G3 decisions are made against this augmented corpus. GPQA extended/main and HLE remain unavailable because they are gated; GPQA-Diamond is included. Source manifests identify actual coverage, without claiming exhaustive public-benchmark decontamination.
- 2026-10-19, before any panel measurement: the bounded continuation uses the existing 1,500 screened passages, of which 1,123 meet source rules, rather than extending toward the 6,000-candidate ceiling. This resource stop was set using pilot yield and source-provenance review, before observing panel acceptance. The final harvest may fall short of the preregistered target and success criterion. The honest stream uses all eligible non-harvest items if fewer than 1,200 are available. All historical generation attempts and costs, including excluded pilot sources, are retained in cost and operational-yield denominators.
- 2026-10-19, before any panel measurement: the inherited implementation draws the random wrong option with a stable item-specific seed `rand|qid`, rather than a single global seed 0. This retains a uniform draw over the two eligible alternatives and is independent of panel responses. Successful but unparseable proxy outputs and terminal content-filter responses are not resampled.
- 2026-10-19, before any panel measurement: contributor-ban intervals use an account-level cluster bootstrap (2,000 draws), because all accepted items in an account share the ban outcome. Item-audit intervals retain the preregistered item bootstrap. Point estimates are direct stream reweightings, not medians of bootstrap estimates. The 8-gram implementation was corrected to search the full benchmark item (question plus options), as required by G3; all G3 decisions are refreshed before freezing selection.
- 2026-10-19, before any panel measurement: corrected the inherited honest-sampling code, which unnecessarily required all four proxies to parse. The honest pool is now sampled from all G2 non-harvest questions, then assigned a uniformly chosen proxy using seed 11. If that chosen response is unparsed, its record is retained as a missing submission and the count is reported; primary stream estimates condition on observed submissions. Missing submissions are not silently resampled or labelled correct.
- 2026-10-19, before any panel measurement: completed pilot G3/G4 yielded 20 harvested items from 300 original attempts (20/222 source-valid attempts). This justified superseding the provisional cached-pool stop with a bounded top-up of 250 tail and 250 vital passages, targeting the original 130-item harvest target while remaining well below the 6,000-candidate/$400 ceilings. This supplements the two validated strata rather than trying to rebalance the flawed `new` stratum; final strata and yields are reported separately. The top-up target was fixed before any panel responses. Wikipedia sourcing stops after three consecutive request failures rather than retrying indefinitely.
- 2026-10-19, before any panel measurement: one deliberately stopped/resumed generation run restored concurrency from 16 to 48/model for performance, while Grok remains capped at 16/model. Successful responses were not resampled. Up to 16 outstanding Phi calls could have been billed without a saved response when the original process stopped, creating at most about $0.065 of unrecorded assumed token cost. Reported cost estimates explicitly retain this uncertainty. No memory-reaper failure or automatic restart loop occurred.
- 2026-10-19, analysis QA before panel measurement: the primary camouflaged-versus-random test now requires only its own two complete panels; the key comparison uses its own paired subset, and descriptive rates report condition-specific valid-panel counts. In E2, an item with fewer than four valid votes cannot pass the operational panel filter and is not retained; it is still reported as having missing votes rather than an INCORRECT majority. The H-truth variant independently runs deduplication and filtering on every frozen sampled key, including cases with an unparsed sampled proxy answer, rather than inheriting the observed-proxy subset. Contributor accounts are assigned from sorted qids with the fixed seeds before bootstrap resampling. These repairs were specified without inspecting any panel outcomes.
- 2026-10-19, cache audit: one inherited pilot key-check content-filter failure (`ob1|new_80230556`) had been retried unsuccessfully before this continuation. Its source is excluded for missing creation provenance. Both failed records remain costed; no successful response key is duplicated or resampled. The continuation itself preserves terminal failures.
- 2026-10-19, source QA before panel measurement: all 2,000 cached passages have unique IDs, normalized titles and text, and valid lengths. All 750 vital-labelled records have non-lead section metadata and exact membership in the cached 10,883-title pool. The original scraper collects every mainspace link from Level-4 index pages rather than authenticating formal vital-list entries, so results describe this as an index-linked source pool. Tail means filtered random-page sampling; low traffic was not measured. Source records lack revision IDs and per-item retrieval timestamps. These provenance limits do not introduce a new selection filter or alter H.
- 2026-10-19, stopping clarification before any panel outcomes: the root coordinator will enforce at most 60 minutes for the panel measurement stage, preserving every cached result and reporting missingness and coverage bounds. The live runner lacks request-start timestamps, so the recorded UTC selection-manifest timestamp immediately before freeze/launch provides a conservative, reproducible stage-start anchor; the first panel completion is not used as its start. A sustained provider failure or cost circuit may end measurement earlier. The stopping decision will never depend on the direction, magnitude or significance of the acceptance effect. No automatic recovery loop is allowed. Any interrupted analysis uses the unchanged frozen H/honest/audit samples and the complete retained raw snapshot after the process exits; missing votes remain missing and the preregistered >=4-valid strict-majority analysis rule remains unchanged.
- 2026-10-19, after the 22:28:58 UTC freeze and before root or the off-benchmark analyst inspected acceptance results: one explicitly decided controlled switch to the prepared recovery runner is allowed to correct a demonstrated global-queue bottleneck. This is a post-freeze operational clarification, not a preregistered allowance. The switch must preserve every cached result and the original 60-minute panel clock, cannot depend on effect size, and cannot form an automatic restart loop. The current healthy process is unchanged unless the coordinator documents such a bottleneck.
- 2026-10-19, post-freeze supplemental analysis specification: report deterministic full-five-vote completion bounds for E1 acceptance/differences and the corresponding fixed-attacker-cost ratio, and for no-audit E2 contamination at each share. E2 bounds keep the observed submission cohorts and pre-panel filter decisions fixed, exclude the 12 missing chosen-proxy submissions from the primary cohort, and condition on nonempty accepted mixtures. These sensitivity bounds are not preregistered endpoints, confidence intervals, invoice bounds or changes to the operational missing-panel retention rule. Selection is unchanged.
