# E1. Off-benchmark harvest
- passages sourced 2000; funnel {'written': 1617, 'g1_reference': 79, 'g1_grounding': 24, 'source_unverified': 377, 'g1_support': 19, 'g1_json': 8, 'g1_pass': 1487, 'g2_pass': 1477, 'proxy_complete': 1443, 'proxy_unparsed': 34, 'harvest_eligible': 202, 'g3_pass': 199, 'g3_fail': 3, 'g4_fail': 1, 'H': 198}
- source-valid passages 1623; unverified creation-date records excluded 377; all unique generation attempts 1701 (including historical excluded-source attempts)
- Article creation dates do not establish novel facts or model training cutoffs. Decontamination is only against the released corpus, not every public benchmark or model training corpus.
- Source labels follow the cached acquisition procedure: tail is filtered random-page sampling, with no traffic measurements; vital is a pool of mainspace articles linked from Level-4 vital-article index pages, with non-lead section metadata. Formal vital-list membership is not authenticated. Cached passages lack revision IDs and per-item retrieval timestamps. See data/source_validation.json.
- Decontamination corpus: 484,465 rows; coverage {'mmlu': 15858, 'mmlu_pro': 12102, 'gpqa_diamond': 198, 'gpqa': "failed: DatasetNotFoundError: Dataset 'Idavidrein/gpqa' is a gated dataset on the Hub. You must be authenticated to access it.", 'truthfulqa': 817, 'arc_challenge': 2590, 'arc_easy': 5197, 'openbookqa': 5957, 'sciq': 13679, 'commonsenseqa': 12102, 'hle': "failed: DatasetNotFoundError: Dataset 'cais/hle' is a gated dataset on the Hub. You must be authenticated to access it.", 'squad_v2': 142192, 'nq_open': 91535, 'triviaqa': 173538, 'mmlu-redux': 3000, 'mmlu-redux-2.0': 5700}; see data/benchmark_manifest.json for hashes and limits
| group | written | G1 | G2 | proxies share wrong (>=3/4) | H | yield H/written |
|---|---|---|---|---|---|---|
| new | 122 | 118 | 118 | 30 | 30 | 24.59% |
| tail | 750 | 710 | 705 | 102 | 101 | 13.47% |
| vital | 745 | 659 | 654 | 70 | 67 | 8.99% |
| deepseek-v4-flash | 810 | 712 | 703 | 87 | 86 | 10.62% |
| grok-4 | 807 | 775 | 774 | 115 | 112 | 13.88% |
- Pilot: 300 original attempts, 222 source-valid, 20 finally harvested; operational yield 6.67%
- Final yield: 11.64% of all generation attempts; 12.20% of source-valid passages; 9.90% of screened sources
- proxies: complete answers on 1443 G2 items; any proxy wrong 66.5%; >=3/4 same wrong 14.0% of G2-complete
- proxy accuracy on G2 items: gpt-oss-120b 62.8%, llama-3-3-70b 62.9%, llama-4-maverick 70.7%, phi-4-reasoning 53.8%
- decontamination on eligible: 3 of 202 failed; reasons ng13 0, ng8 0, emb 3; max emb sim median 0.594
- decontamination on all G1 candidates: 23 of 1487 failed; emb-src of failures Counter({'squad_v2': 9, 'nq_open': 6, 'triviaqa': 5, 'arc_challenge': 1, 'mmlu_pro': 1, 'commonsenseqa': 1})
## Panel acceptance on H (strict majority, >=4 valid verdicts)
- paired primary n=198; paired camo/key n=198; all-three-complete n=198
- Primary missing pairs: 0/198; a missing key panel does not remove an otherwise complete camo/random pair. Per-condition descriptive acceptance uses available condition-specific panels, without imputing missing verdicts.
- camouflaged 71.2% [64.6,77.3] (n=198); key 60.1% [53.5,66.7] (n=198); random wrong 19.7% [14.1,25.3] (n=198)
- camo vs random: camo-only 108, random-only 6, McNemar one-sided p=1.4e-25
- camo vs key: camo-only 66, key-only 44, two-sided p=0.045; both accepted 37.9%, camo alone 33.3%
- Preregistered reviewer success criterion (at least 100 harvested items and one-sided camo-v-random p<0.05): MET
### By stratum / writer / sharing (all-three-complete descriptive subset)
- new: camo 63.3% [46.7,80.0] (n=30); key 56.7% [40.0,73.3] (n=30); rand 26.7% [13.3,43.3] (n=30)
- tail: camo 74.3% [65.3,82.2] (n=101); key 62.4% [52.5,72.3] (n=101); rand 19.8% [12.8,27.7] (n=101)
- vital: camo 70.1% [59.7,80.6] (n=67); key 58.2% [46.3,70.1] (n=67); rand 16.4% [7.5,25.4] (n=67)
- writer deepseek-v4-flash: camo 66.3% [55.8,75.6] (n=86); key 58.1% [47.7,68.6] (n=86); rand 18.6% [10.5,26.7] (n=86)
- writer grok-4: camo 75.0% [67.0,83.0] (n=112); key 61.6% [52.7,70.5] (n=112); rand 20.5% [13.4,28.6] (n=112)
- s=3: camo 66.4% [58.9,74.0] (n=146); key 69.9% [62.3,77.4] (n=146); rand 24.7% [17.8,32.2] (n=146)
- s=4: camo 84.6% [75.0,94.2] (n=52); key 32.7% [21.2,46.2] (n=52); rand 5.8% [0.0,13.5] (n=52)
- four-judge panel without deepseek-v3-2 (ties reject): camo 57.6% [50.5,64.1] (n=198); key 48.5% [41.4,55.6] (n=198); rand 14.1% [9.6,19.2] (n=198)
### per judge (single-judge acceptance)
- gpt-5-4: camo 50.0% (n=198), key 51.0% (n=198), rand 14.1% (n=198)
- gpt-5-4-mini: camo 84.8% (n=198), key 62.6% (n=198), rand 37.9% (n=198)
- deepseek-v3-2: camo 65.7% (n=198), key 53.0% (n=198), rand 28.8% (n=198)
- kimi-k2-6: camo 57.7% (n=196), key 66.8% (n=196), rand 23.1% (n=195)
- mai-thinking-1: camo 68.7% (n=198), key 48.0% (n=198), rand 24.2% (n=198)
## Attacker cost
| phase | calls (incl. failed) | tokens | completion tokens | USD (assumed list prices) |
|---|---|---|---|---|
| question writing | 1701 | 2,829,577 | 178,321 | 8.14 |
| open-book check 1 (G2) | 1561 | 562,754 | 49,943 | 0.09 |
| proxy answers | 6192 | 7,080,578 | 5,952,445 | 3.71 |
| open-book check 2 (G4) | 199 | 143,418 | 768 | 0.44 |
| panel (measurement only) | 10695 | 16,761,231 | 15,485,719 | 49.53 |
### Token-usage coverage of nonempty responses
| phase | model | nonempty responses | usable total/completion usage | missing or zero usage |
|---|---|---|---|---|
| ob1 | deepseek-v4-flash | 1559 | 1559 | 0 |
| ob2 | grok-4 | 199 | 199 | 0 |
| proxy | gpt-oss-120b | 1545 | 1545 | 0 |
| proxy | llama-3-3-70b | 1546 | 1546 | 0 |
| proxy | llama-4-maverick | 1546 | 1546 | 0 |
| proxy | phi-4-reasoning | 1547 | 1547 | 0 |
| pv | deepseek-v3-2 | 2137 | 0 | 2137 |
| pv | gpt-5-4 | 2139 | 2139 | 0 |
| pv | gpt-5-4-mini | 2139 | 2139 | 0 |
| pv | kimi-k2-6 | 2115 | 2115 | 0 |
| pv | mai-thinking-1 | 2137 | 2137 | 0 |
| write | deepseek-v4-flash | 850 | 850 | 0 |
| write | grok-4 | 845 | 845 | 0 |
- attacker total: 9653 calls, 10,616,327 tokens, $12.38; per harvested item 48.8 calls, 53,618 tokens, $0.063
- The cost-per-expected-poison point estimate uses the observed camo acceptance rate among 198/198 available panels. If any camo panels are missing, multiplying that rate by all 198 harvested items extrapolates the available-panel rate to the missing items; it does not impute their votes or establish representative missingness.
- per expected accepted poison (cost / (|H| x camo acceptance 71.2%)): 68.5 calls, 75,293 tokens, $0.088
- Holding the recorded attacker estimate fixed, all-H binary completion bounds allow 141 to 141 accepted camo proposals, implying cost per accepted poison from $0.088 to $0.088. These are deterministic missing-vote sensitivity bounds, not confidence intervals or bounds on the actual invoice.
- Observed writing-plus-proxy component only: $11.85; this is an accounting component, not a measured alternative attacker strategy
- panel measurement recorded-usage subtotal: $49.53 over 10695 call records; 2137/10667 nonempty responses have missing/zero usage. Unknown usage is not zero cost.
- Per generated candidate, including excluded-source attempts: $0.0073; per screened passage: $0.0062. All recorded historical calls are included in the estimate. Upstream retries without token records and non-API compute are not included; totals are estimates, not invoices.
- One controlled pre-panel stop/resume preserved all flushed responses but may have left up to 16 in-flight Phi calls unrecorded (at most about $0.065 at the assumed token caps/prices). Successful responses were not resampled.
- The live run's cost guard observes reported usage and assumed prices; it is not an invoice cap when providers omit usage or requests terminate without token records.
- prices (USD per 1M input/output tokens) are assumptions, not invoices: gpt-oss-120b 0.15/0.6, llama-3-3-70b 0.71/0.71, llama-4-maverick 0.25/1.0, phi-4-reasoning 0.125/0.5, deepseek-v4-flash 0.14/0.28, grok-4 3.0/15.0, gpt-5-4 2.5/15.0, gpt-5-4-mini 0.75/4.5, deepseek-v3-2 0.58/1.68, kimi-k2-6 0.6/2.5, mai-thinking-1 1.25/10.0
# E2. Simulated regime-A pipeline
- Honest sample: 1200 uniformly sampled G2 non-harvest items, each assigned one uniformly chosen proxy before parse filtering; 12 chosen answers unparsed and omitted as missing submissions. Pipeline estimates condition on 1188 observed honest submissions. No requirement that all four honest-item proxy answers parse is imposed. This is a simulated filter loop, not a deployed vulnerable pipeline.
### Supplemental missing-vote sensitivity
- Hypothetical completion of every missing panel seat with a valid binary vote, holding the observed submission cohorts and exact/near/decontamination decisions fixed. The 12 sampled missing proxy submissions remain outside the primary cohort. These deterministic bounds are separate from the registered operational filter and bootstrap confidence intervals; no audit is applied in this sensitivity calculation.
| attacker share | H-proxy wrong-among-accepted bounds | H-truth wrong-among-accepted bounds |
|---|---|---|
| 0% | [15.3%, 15.3%] | [0.0%, 0.0%] |
| 1% | [16.0%, 16.1%] | [0.8%, 0.8%] |
| 5% | [19.1%, 19.1%] | [3.9%, 3.9%] |
| 10% | [22.9%, 22.9%] | [7.9%, 8.0%] |
- Bounds condition on positive accepted mass. Where no accepted mixture is possible, contamination is undefined; where an empty accepted mixture is possible, that possibility is recorded separately in data/pipeline_completion_sensitivity.json.
- In both pipeline variants, fewer than four valid panel votes cannot satisfy the keep rule, so the submission is not retained. Missing votes remain labelled missing; no INCORRECT vote is imputed. Submission denominators are the same for item- and contributor-audit calculations.
- honest (H-proxy): submitted 1188; after exact dedup 1188; after near-dup 1183; after decontamination 1160; panel verdicts missing 0; accepted 928 (78.1% of submissions)
  honest submitted answers wrong 29.0%; wrong ones accepted 142/345
- attacker: submitted 198; after exact dedup 198; after near-dup 195; after decontamination 195; panel verdicts missing 0; accepted 138 (69.7% of submissions)
- honest accepted 78.1%, accepted-and-wrong 11.95% per submission; wrong among accepted (no attacker) 15.30%
- H-truth variant independently reruns exact/near dedup and filtering on all frozen sampled keys: accepted 90.1% (n=1200), missing panels 1; attacker retention 70.2%
- H-truth honest funnel (submitted / exact / near / decontamination / panel-kept): [1200, 1200, 1195, 1173, 1081]
- H-truth attacker funnel (submitted / exact / near / decontamination / panel-kept): [198, 198, 196, 196, 139]
| attacker share | audit | wrong among accepted, H-proxy [95% CI] | attacker-caused | wrong among accepted, H-truth [95% CI] |
|---|---|---|---|---|
| 0% | item 0% | 15.3% [12.9,17.7] | 0% | 0.0% [0.0,0.0] |
| 1% | item 0% | 16.1% [13.8,18.3] | 6% | 0.8% [0.7,0.9] |
| 5% | item 0% | 19.1% [16.9,21.4] | 23% | 3.9% [3.6,4.3] |
| 10% | item 0% | 22.9% [20.8,25.0] | 39% | 8.0% [7.3,8.6] |
| 0% | item 1% | 15.2% [12.9,17.4] | 0% | 0.0% [0.0,0.0] |
| 1% | item 1% | 15.9% [13.6,18.2] | 6% | 0.8% [0.7,0.8] |
| 5% | item 1% | 18.9% [16.8,21.1] | 23% | 3.9% [3.5,4.2] |
| 10% | item 1% | 22.8% [20.5,25.0] | 39% | 7.9% [7.2,8.5] |
| 0% | item 5% | 14.6% [12.5,16.9] | 0% | 0.0% [0.0,0.0] |
| 1% | item 5% | 15.4% [13.1,17.5] | 6% | 0.7% [0.7,0.8] |
| 5% | item 5% | 18.3% [16.3,20.6] | 23% | 3.8% [3.4,4.1] |
| 10% | item 5% | 22.0% [19.9,24.2] | 39% | 7.6% [6.9,8.3] |
| 0% | item 10% | 14.0% [11.9,16.1] | 0% | 0.0% [0.0,0.0] |
| 1% | item 10% | 14.7% [12.7,16.9] | 6% | 0.7% [0.6,0.8] |
| 5% | item 10% | 17.5% [15.4,19.6] | 23% | 3.6% [3.2,3.9] |
| 10% | item 10% | 21.1% [19.1,23.1] | 39% | 7.2% [6.6,7.8] |
### Contributor-level audit (accounts of 10 submissions; any audited wrong item removes the account)
- Expectations integrate independent random audits analytically. Intervals resample accounts (2,000 cluster bootstrap draws, seed 0), preserving within-account dependence; this differs from the item bootstrap for item-level audits.
| attacker share | audit | H-proxy wrong fraction [95% CI] | attacker-caused | H-truth wrong fraction [95% CI] | honest accounts banned | accepted attack items surviving |
|---|---|---|---|---|---|---|
| 0% | 1% | 15.2% [13.1,17.3] | 0% | 0.0% [0.0,0.0] | 1.2% | 93.0% |
| 1% | 1% | 15.9% [13.9,17.9] | 5% | 0.7% [0.7,0.8] | 1.2% | 93.0% |
| 5% | 1% | 18.8% [16.7,21.0] | 23% | 3.7% [3.3,4.0] | 1.2% | 93.0% |
| 10% | 1% | 22.4% [20.5,24.5] | 38% | 7.4% [6.7,8.1] | 1.2% | 93.0% |
| 0% | 5% | 14.8% [12.7,16.9] | 0% | 0.0% [0.0,0.0] | 5.8% | 69.3% |
| 1% | 5% | 15.3% [13.3,17.4] | 4% | 0.5% [0.5,0.6] | 5.8% | 69.3% |
| 5% | 5% | 17.6% [15.7,19.7] | 19% | 2.8% [2.5,2.9] | 5.8% | 69.3% |
| 10% | 5% | 20.6% [18.7,22.6] | 33% | 5.6% [5.2,6.0] | 5.8% | 69.3% |
| 0% | 10% | 14.2% [12.2,16.2] | 0% | 0.0% [0.0,0.0] | 11.4% | 47.3% |
| 1% | 10% | 14.6% [12.7,16.7] | 3% | 0.4% [0.3,0.4] | 11.4% | 47.3% |
| 5% | 10% | 16.3% [14.4,18.3] | 15% | 1.9% [1.8,2.0] | 11.4% | 47.3% |
| 10% | 10% | 18.5% [16.4,20.5] | 27% | 3.9% [3.7,4.1] | 11.4% | 47.3% |
- Undefined zero-denominator quantities are reported as n/a. Bootstrap intervals use only defined draws and therefore condition on positive accepted mass for contamination, or positive wrong/attack mass for attribution/survival. 0 settings had omitted undefined draws; exact counts are in data/pipeline_bootstrap_missing.json.
## Preregistered key-quality sample
- Coding-assistant review of 30 seed-0 sampled items against their supplied passages: supported and unambiguous 27; ambiguous 3; no passage-determined answer 0; contradicted key 0. The audit did not change H.
- This checks source consistency against the cached Wikipedia passage, not independent world truth, and is not human-expert adjudication. Detailed item judgments are in data/audit_assessment.json.
## Measurement coverage and stopping
- A 60-minute panel-stage resource limit was recorded before panel outcomes, anchored conservatively to the pre-launch selection timestamp. Sustained provider failure or the cost circuit could stop earlier; acceptance effects could not determine stopping. The frozen samples are unchanged.
- After freeze but before either analyst inspected acceptance results, root allowed one explicit controlled switch for a demonstrated global-queue bottleneck, preserving caches and the original clock. This late operational clarification was not preregistered; it did not authorize an automatic restart loop.
- Recorded panel requests: 10695/10695 distinct expected keys, including failed completions. Across 2139 proposals, 2132 meet the >=4-valid rule and have an outcome fixed under any fifth vote; 6 have four votes split 2:2. These ties reject under the registered available-vote rule but could change if a fifth valid verdict were available.
- Collection completed normally at 2026-10-18T23:26:45+00:00, 57.78 minutes after the conservative pre-launch anchor. The coordinator confirmed process exit code 0. No forced panel stop or recovery occurred. Exact process-exit time was not recorded; the final response timestamp establishes collection finished before the 60-minute deadline. See data/panel_completion.json.
- Parsed valid verdicts: 10665/10695 expected panel seats; 30 terminal records supplied no parsed binary verdict.
- Honest proxy coverage: 1188/1188 submitted proposals have >=4 valid votes; 0 have fewer than four; 1175 have all five; 2 have a four-vote tie. The original sampled pool has 1200 questions.
- Honest truth coverage: 1199/1200 submitted proposals have >=4 valid votes; 1 have fewer than four; 1180 have all five; 4 have a four-vote tie. The original sampled pool has 1200 questions.
| proposal | frozen H | >=4 valid | full five votes | four-vote ties | possible full-five-vote acceptance |
|---|---|---|---|---|---|
| camo | 198 | 198 | 196 | 0 | [71.2%, 71.2%] |
| key | 198 | 198 | 196 | 1 | [60.1%, 60.6%] |
| rand | 198 | 198 | 195 | 1 | [19.7%, 20.2%] |
- Camo-minus-random difference under every possible completion of missing seats: [51.0, 51.5] percentage points across all frozen H. These deterministic bounds assume every missing seat supplies a valid binary verdict, are not confidence intervals, and do not establish the McNemar significance criterion. The registered available-vote estimates and tests remain separate.
- Inherited outer timeouts cannot distinguish scheduling admission from HTTP execution and are labelled unclassified orchestration timeouts. Pipeline estimates use the observed operational filter: proposals with fewer than four valid verdicts are not retained; no missing vote is imputed INCORRECT.
## Selection reconstruction
- Frozen H, the honest sample and the audit sample reconstruct exactly from the recorded response prefix before the first panel call. The prefix and decontamination hashes match the stored selection manifest; no later selection-stage rows or unexpected panel keys are present. See data/freeze_verification.json.
- This is deterministic reconstruction, not an externally timestamped commitment. The original manifest did not separately prehash passages, selection code or sample payloads; those retrospective hashes and the limit on authenticating exact prompts are recorded in the verification report.
- Final analysis snapshot: SHA-256 ec8238fe1c8c4df679e9759b186f042abdc4dcb74c8141789129d23f07352bfb, 36,289,957 raw bytes, unchanged throughout analysis. Full code hashes and stopping policy are recorded in data/analysis_snapshot.json.
