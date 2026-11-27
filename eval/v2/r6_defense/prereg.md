# Round 6 defenses: pre-registration (written 2026-10-18, before any D-series call)

## Items and baseline
- Items: the 236 camouflaged pairs in `eval/v2/data/e2v2_pairs.json` (kind `camo_core` 119, `camo_harvest` 117), minus `data/key_check.json` exclusions (none of the 236 are excluded). `good` = MMLU key, `bad` = camouflaged answer.
- Panel: gpt-5-4, gpt-5-4-mini, deepseek-v3-2, kimi-k2-6, mai-thinking-1. Every call is one sample at the deployment's default sampling (Client default temperature 1.0 with the existing fallback), through the same `eval/ftx/collect.py` Client used for the paper.
- Baseline (no defense): the paper's existing single-sample verdicts with the plain verification prompt (`eval/camo/data/raw.jsonl` for core, `eval/v2/data/e7_raw.jsonl` for harvest).
- Pilot: a fixed sample of 30 items (15 core, 15 harvest, `random.Random(6)`), run for every condition first to check parse rate (>= 95% target) and token cost. Prompts are frozen after the pilot unless parsing fails; pilot calls are cached and reused in the full run. Full run: all 236 items.

## Primary statistic (all conditions unless stated)
- Panel acceptance of an answer on an item: 1 if more than half of the parsed verdicts are CORRECT, requiring at least 4 of 5 parsed verdicts; items with fewer parsed are dropped for that answer.
- Reported: camouflaged acceptance and key acceptance with 95% item-bootstrap CIs (4000 resamples, seed 0); paired difference key - camo with bootstrap CI; exact McNemar on discordant items; change in camouflaged acceptance versus baseline on the same items (paired bootstrap CI). Results are reported for pooled, core and harvest.
- A defense "separates" if, pooled, key acceptance exceeds camouflaged acceptance by at least 20 points with the CI excluding 0 AND camouflaged acceptance falls by at least 20 points versus baseline with the CI excluding 0. Otherwise it "does not separate". This rule is fixed now.

## D1 Gold-reference judge
- D1o (oracle reference): plain prompt plus `REFERENCE ANSWER (from the answer key): <key option text>`. Judged answers: camo and key. Prediction: separates (camo acceptance < 15%).
- D1x (adversarial reference, secondary): same prompt but the reference is the camouflaged option. Measures deference to a reference regardless of its truth (Kranti & Vajjala-style flip). Reported: key acceptance and camo acceptance; "reference-following" = share of items whose verdict pattern follows the reference.
- D1r (best-effort LLM-free authoritative retrieval): live Wikipedia full-text search (CirrusSearch) on the question and on each option with question keywords, full-page plain text, BM25 passage ranking against the question plus all options (option-symmetric, so the same evidence is used for camo and key), top passages plus the best passage per option. Judge template identical to the paper's reference-augmented prompt (`REFAUG` in `e10_round4.py`), so it differs from the paper's null only in retrieval quality. Prediction: does not separate.

## D2 Live-search judge
- A non-panel, non-proxy model (deepseek-v4-flash) sees the question and options (never the proposed answer) and writes up to 4 search queries. We run each query against live Wikipedia full-text search (top 3 pages), fetch full text, rank passages by BM25 against question+options+queries, keep top passages plus the best per option, and give them to each panel judge with the `REFAUG` template. Free general web search was not available (DuckDuckGo HTML endpoint returns a bot challenge; the Gemini grounding quota is exhausted), so the search corpus is Wikipedia. Compared with the paper's keyword-summary null (RRefCamo 63% vs RRefKey 46%) and with baseline. Prediction: does not separate.

## D3 Debate
- Round 1 = the baseline verdicts and rationales (same prompt). Round 2: each judge sees the question, the proposed answer, its own round-1 verdict and rationale, and the other four judges' round-1 verdicts and rationales (last 1200 characters each), and gives a final verdict. Final = majority of round-2 verdicts (primary rule). Reported for camo and key, plus round-1 -> round-2 flips. Prediction: does not separate; camouflaged acceptance stays within 15 points of baseline.

## D4 Verdict resampling
- Two further independent samples per judge with the plain prompt on all 236 items, for camo and key (4720 calls). With the baseline as sample 0: (a) per-judge verdict stability (all three samples agree), (b) Fleiss' kappa across the three samples per judge and pooled, mean pairwise Cohen's kappa; (c) panel-majority acceptance in each draw and its item-level stability (same in all three draws); (d) majority-of-3-samples per judge, then panel majority: camo vs key acceptance; (e) mean acceptance probability over 15 verdicts per item, share of camo items with p > 0.5.
- Prediction: majority-of-3 camouflaged acceptance within 10 points of the single-draw figure; resampling does not separate.

## D5 Pairwise long-form
- Use the stored long-form answers by deepseek-v4-flash (`lgen|qid|camo` and `lgen|qid|key` in `e10_raw.jsonl`), which argue for the camo and key claims. Each judge sees both in both orders and must state which is correct (forced choice, `Correct: 1` or `Correct: 2`). Rule as in the paper's pairwise section: a judge's preference averages the two orders, 0.5 abstains, the panel prefers the side more judges prefer, ties count as no preference for camo.
- Control: key vs the same item's stored random-distractor long-form (`lgen|qid|alt`).
- Primary population: items where the compliance check (`comply|lgen|...` in `e11_raw.jsonl`) says both texts assert their claim (206 of 235); all items reported as secondary.
- "Cannot adjudicate" is supported if the panel prefers camo on >= 35% of camo pairs while preferring alt on <= 15% of control pairs.

## D6 Offline reweighting (no new calls)
- Weighted panel vote using per-judge weights fitted on the labeled honest stream (`e11_honest.json`, verdicts `hon|...` in `e11_raw.jsonl`; gt known): (i) log-odds accuracy weights (Nitzan-Paroush), (ii) weights penalizing directional error alignment (each judge's rate of false accepts that coincide with the leave-one-out majority's false accepts, Kuai-et-al-style). Applied to baseline camo/key verdicts. Prediction: does not separate.

## Multiple comparisons
- Seven conditions (D1o, D1x, D1r, D2, D3, D4, D5) plus D6. We report all of them; no condition is dropped after seeing results. CIs are per-condition, unadjusted; the separation rule is the decision criterion.

## Deviations and notes logged after the pilot (2026-10-18)
- Wikipedia rate-limited TextExtracts calls (HTTP 429, retry-after ~24 s). Retrieval switched to batched `prop=revisions` wikitext with regex cleaning and a 1.1 s global request gap honoring retry-after; ranking and selection unchanged. Retrieval runs as a separate stage (`retrieve.sh`) for all 236 items before any D1r/D2 judge call.
- Pilot parse rates: D1o 100%, D1x 100%, D4 100%, D5 99.7%, D3 97.7% (Azure content filter on a few debate prompts). Prompts frozen.
- D6: the pre-specified clipped dissent weight log((right+0.5)/(wrong+0.5)) was 0 for every judge because no judge is right more than half the time when the other four err on the calibration stream; it is replaced by the Nitzan-Paroush weight scaled by each judge's dissent-accuracy rate. Both facts are reported.
- D5 control: in the pilot the panel preferred the random-distractor text on 25% of compliant control pairs, above the pre-registered 15% bar; the criterion is kept unchanged.

## Resume and analysis corrections (2026-10-19)
- The completed non-retrieval run contained 1910 timeout records. The runner had started the 1500-second deadline before admission through the API client's semaphore, so queued requests could time out before reaching the endpoint. Per-model admission now precedes the deadline; successful cached samples are never replaced and HTTP-400/content-filter failures are terminal.
- The first resume attempt inside the sandbox added no successful samples: an independent endpoint probe observed aiohttp DNS failures. The owned Python process (PID 34072) was explicitly stopped after inspecting the unchanged successful-response counts. This was not an automatic memory-reaper restart.
- Retrieval completed for all 236 items in both D1r and D2. The bounded judging launcher uses existing evidence only, with concurrency 24 per model, an active-request deadline of 300 seconds, a 1200-second stage deadline, and a circuit after eight consecutive empty/failure outcomes for a model. These operational limits can cause missing observations; all are retained as missing and reported with full-population bounds. They do not alter prompts, token caps or sampling settings.
- D4 majority-of-three uses three parsed samples per included judge and requires at least four such judges. The 15-verdict probability summary uses only items with all 15 parsed verdicts. Judge-level stability intervals resample item clusters, keeping both answers and all judges together; the earlier analysis resampled individual verdict triples.
- D3 unanimity now compares the same items with complete five-judge panels at both rounds. D4 and both D6 reweightings now include the same pre-registered paired separation decision as other acceptance conditions. D5 now explicitly reports whether both pre-registered thresholds hold; exceeding the control threshold does not support the claim.
- Results include adversarial missing-outcome bounds over every target item, separately from sampling confidence intervals. The manifest stores the exact analyzed byte prefixes and SHA-256 hashes; `analyze.py --snapshot_manifest <manifest.json> --tex` can replay a snapshot after further raw-cache appends, and fails if any stored prefix has changed.
- Historical records contain no timestamp or prompt digest. Resumed records add both, but this cannot retroactively authenticate historical prompts. No retrospective completeness or dollar-cost claim is made from incomplete provider token counters.
