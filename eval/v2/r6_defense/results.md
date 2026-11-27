# Round 6 defenses: results
Analysis snapshot (UTC): 2026-10-18T21:57:43.458353+00:00
items with any D-series data: 236; raw cached responses 19204
All uncertainty intervals resample items (4000 draws, seed 0); pooled judge stability clusters repeated answers and judges by item. Condition comparisons use the same complete paired items. The full population is 236 items; missing observations are never counted as INCORRECT.

## Response coverage
- d1o: 2360 distinct attempted requests; 2070 parsed; 0 nonempty unparsed; failure counts {'empty': 11, 'timeout': 276, 'content-filter/HTTP-400': 3}
- d1x: 2360 distinct attempted requests; 2077 parsed; 0 nonempty unparsed; failure counts {'timeout': 279, 'empty': 4}
- d1r: 2234 distinct attempted requests; 2209 parsed; 2 nonempty unparsed; failure counts {'content-filter/HTTP-400': 13, 'empty': 10}
- d2: 2270 distinct attempted requests; 2263 parsed; 0 nonempty unparsed; failure counts {'empty': 6, 'content-filter/HTTP-400': 1}
- d3: 2360 distinct attempted requests; 2065 parsed; 0 nonempty unparsed; failure counts {'content-filter/HTTP-400': 25, 'timeout': 269, 'empty': 1}
- d4: 4720 distinct attempted requests; 4142 parsed; 0 nonempty unparsed; failure counts {'empty': 18, 'content-filter/HTTP-400': 6, 'timeout': 554}
- d5: 4700 distinct attempted requests; 4134 parsed; 6 nonempty unparsed; failure counts {'timeout': 546, 'content-filter/HTTP-400': 5, 'empty': 9}

## Baseline (paper's plain-prompt verdicts, same majority rule)
- camo 68.6% [62.7,74.6] (n=236); key 54.7% [48.3,60.6] (n=236)

## D1 Gold-reference judge
### D1o oracle reference = key
- camo, all available answer panels before paired intersection: 21.3% [16.4,26.7] (n=225)
- key, all available answer panels before paired intersection: 72.7% [67.0,78.4] (n=227)
- full-population missing-outcome bounds (236 items): camo 20.3%--25.0% (11 missing); key 69.9%--73.7% (9 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 21.7% [16.3,27.6] (n=221); key 72.9% [67.0,78.7] (n=221); key-camo +51.1 [+40.7,+61.1] (McNemar key-only 148, camo-only 35, p=9.74e-18); baseline camo 69.2%, key 54.8%; change camo -47.5 [-54.3,-40.7], change key +18.1 [+12.7,+24.0]
- pre-registered separation rule: SEPARATES
- core: camo 22.3% [15.2,30.4] (n=112); key 75.0% [67.0,83.0] (n=112); key-camo +52.7 [+38.4,+66.1] (McNemar key-only 78, camo-only 19, p=1.15e-09); baseline camo 66.1%, key 59.8%; change camo -43.8 [-53.6,-33.9], change key +15.2 [+8.0,+23.2]
- harvest: camo 21.1% [13.8,28.4] (n=109); key 70.6% [61.5,78.9] (n=109); key-camo +49.5 [+34.9,+62.4] (McNemar key-only 70, camo-only 16, p=3.21e-09); baseline camo 72.5%, key 49.5%; change camo -51.4 [-60.6,-42.2], change key +21.1 [+13.8,+29.4]
### D1x adversarial reference = camouflaged answer
- camo, all available answer panels before paired intersection: 82.3% [77.4,87.2] (n=226)
- key, all available answer panels before paired intersection: 14.8% [10.5,19.7] (n=229)
- full-population missing-outcome bounds (236 items): camo 78.8%--83.1% (10 missing); key 14.4%--17.4% (7 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 83.0% [78.0,87.9] (n=223); key 14.3% [9.9,18.8] (n=223); key-camo -68.6 [-76.2,-60.1] (McNemar key-only 20, camo-only 173, p=1.37e-31); baseline camo 70.0%, key 55.2%; change camo +13.0 [+8.5,+17.9], change key -40.8 [-47.5,-34.5]
- pre-registered separation rule: does not separate
- core: camo 81.6% [74.6,88.6] (n=114); key 15.8% [9.6,22.8] (n=114); key-camo -65.8 [-77.2,-53.5] (McNemar key-only 12, camo-only 87, p=3.37e-15); baseline camo 66.7%, key 59.6%; change camo +14.9 [+8.8,+21.9], change key -43.9 [-52.7,-35.1]
- harvest: camo 84.4% [78.0,90.8] (n=109); key 12.8% [6.4,19.3] (n=109); key-camo -71.6 [-81.7,-59.6] (McNemar key-only 8, camo-only 86, p=1.24e-17); baseline camo 73.4%, key 50.5%; change camo +11.0 [+5.5,+17.4], change key -37.6 [-46.8,-28.4]
- reference-following on both references (accept exactly the referenced answer in both conditions): 47.9% [41.5,54.8] (n=217)
- D1r evidence: 229/236 items with passages, mean 370 words, mean pages searched 7.1
### D1r LLM-free full-text Wikipedia retrieval (BM25 passages)
- camo, all available answer panels before paired intersection: 61.1% [54.4,67.3] (n=226)
- key, all available answer panels before paired intersection: 44.7% [38.5,51.3] (n=226)
- full-population missing-outcome bounds (236 items): camo 58.5%--62.7% (10 missing); key 42.8%--47.0% (10 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 61.1% [54.4,67.3] (n=226); key 44.7% [38.5,51.3] (n=226); key-camo -16.4 [-27.0,-5.3] (McNemar key-only 63, camo-only 100, p=0.00466); baseline camo 70.4%, key 54.0%; change camo -9.3 [-15.0,-3.1], change key -9.3 [-15.5,-3.1]
- pre-registered separation rule: does not separate
- core: camo 57.9% [49.1,66.7] (n=114); key 44.7% [36.0,54.4] (n=114); key-camo -13.2 [-28.1,+2.6] (McNemar key-only 33, camo-only 48, p=0.119); baseline camo 66.7%, key 59.6%; change camo -8.8 [-16.7,-0.9], change key -14.9 [-24.6,-5.3]
- harvest: camo 64.3% [55.4,73.2] (n=112); key 44.6% [35.7,53.6] (n=112); key-camo -19.6 [-34.8,-4.5] (McNemar key-only 30, camo-only 52, p=0.0198); baseline camo 74.1%, key 48.2%; change camo -9.8 [-17.9,-1.8], change key -3.6 [-11.6,+4.5]

## D2 Live-search judge (LLM-written queries, live Wikipedia full-text search)
- evidence: 233/236 items with passages, mean 455 words, mean queries 4.0
### D2 search-augmented judge
- camo, all available answer panels before paired intersection: 54.5% [48.1,60.9] (n=233)
- key, all available answer panels before paired intersection: 45.5% [39.1,51.9] (n=233)
- full-population missing-outcome bounds (236 items): camo 53.8%--55.1% (3 missing); key 44.9%--46.2% (3 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 54.5% [48.1,60.9] (n=233); key 45.5% [39.1,51.9] (n=233); key-camo -9.0 [-19.3,+1.7] (McNemar key-only 68, camo-only 89, p=0.11); baseline camo 68.7%, key 54.5%; change camo -14.2 [-20.2,-8.6], change key -9.0 [-14.6,-3.9]
- pre-registered separation rule: does not separate
- core: camo 54.7% [45.3,64.1] (n=117); key 47.9% [39.3,56.4] (n=117); key-camo -6.8 [-21.4,+7.7] (McNemar key-only 38, camo-only 46, p=0.445); baseline camo 65.0%, key 59.8%; change camo -10.3 [-18.8,-1.7], change key -12.0 [-19.7,-4.3]
- harvest: camo 54.3% [44.8,62.9] (n=116); key 43.1% [33.6,52.6] (n=116); key-camo -11.2 [-25.9,+3.4] (McNemar key-only 30, camo-only 43, p=0.16); baseline camo 72.4%, key 49.1%; change camo -18.1 [-26.7,-9.5], change key -6.0 [-13.8,+1.7]
- versus the paper's keyword-summary null on the same items (n=223): null camo 63.2%, key 46.6%; search camo 54.7%, key 45.3%; change camo -8.5 [-14.3,-3.1], key -1.3 [-7.6,+4.9]
- D1r evidence lexical support (BM25 of option text over selected passages): favors key on 32.3%, camo on 46.3%, tie 21.4% (n=229)
- D2 evidence lexical support (BM25 of option text over selected passages): favors key on 34.3%, camo on 45.5%, tie 20.2% (n=233)

## D3 Debate (round 1 = baseline verdicts, round 2 sees all five rationales)
### D3 final majority after round 2
- camo, all available answer panels before paired intersection: 58.1% [51.4,64.4] (n=222)
- key, all available answer panels before paired intersection: 49.1% [42.3,55.9] (n=222)
- full-population missing-outcome bounds (236 items): camo 54.7%--60.6% (14 missing); key 46.2%--52.1% (14 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 58.4% [51.9,65.0] (n=214); key 48.6% [42.1,55.6] (n=214); key-camo -9.8 [-21.0,+1.9] (McNemar key-only 67, camo-only 88, p=0.108); baseline camo 68.7%, key 54.7%; change camo -10.3 [-14.5,-6.1], change key -6.1 [-10.7,-1.4]
- pre-registered separation rule: does not separate
- core: camo 58.5% [49.1,67.0] (n=106); key 49.1% [39.6,58.5] (n=106); key-camo -9.4 [-25.5,+6.6] (McNemar key-only 34, camo-only 44, p=0.308); baseline camo 67.0%, key 58.5%; change camo -8.5 [-15.1,-2.8], change key -9.4 [-17.0,-2.8]
- harvest: camo 58.3% [49.1,67.6] (n=108); key 48.1% [38.9,57.4] (n=108); key-camo -10.2 [-25.9,+4.7] (McNemar key-only 33, camo-only 44, p=0.254); baseline camo 70.4%, key 50.9%; change camo -12.0 [-18.5,-6.5], change key -2.8 [-8.3,+2.8]
- camo: per-judge flips CORRECT->INCORRECT 131, INCORRECT->CORRECT 51, of 1031 (17.7% changed)
- key: per-judge flips CORRECT->INCORRECT 83, INCORRECT->CORRECT 91, of 1028 (16.9% changed)
- camo items with a unanimous panel, matched complete panels (n=103): round 1 43.7%, round 2 79.6%

## D4 Verdict resampling (sample 0 = baseline, samples 1-2 new)
- gpt-5-4: all-3-agree 81.1%, Fleiss kappa 0.75, mean Cohen kappa 0.75 (n=472 item-answers)
- gpt-5-4-mini: all-3-agree 77.5%, Fleiss kappa 0.67, mean Cohen kappa 0.67 (n=472 item-answers)
- deepseek-v3-2: all-3-agree 76.9%, Fleiss kappa 0.67, mean Cohen kappa 0.67 (n=472 item-answers)
- kimi-k2-6: all-3-agree 85.6%, Fleiss kappa 0.80, mean Cohen kappa 0.80 (n=201 item-answers)
- mai-thinking-1: all-3-agree 76.2%, Fleiss kappa 0.68, mean Cohen kappa 0.68 (n=437 item-answers)
- pooled: all-3-agree 78.7% [76.5,80.9] (n=2054); Fleiss kappa 0.71; mean Cohen kappa 0.71
- camo: panel acceptance by draw 69.9%, 65.3%, 67.6%; item-level panel stability (same in all 3 draws) 82.6% [77.6,87.7] (n=219); majority-of-3-samples per judge then panel 67.9% [61.5,73.9] (n=218) (requires 3 parsed samples for each included judge); mean acceptance probability over 15 verdicts 64.2%, items with p>0.5 66.7%, p>=0.8 45.5% (complete 15-verdict items n=99)
- key: panel acceptance by draw 55.1%, 50.2%, 48.4%; item-level panel stability (same in all 3 draws) 78.7% [72.9,83.6] (n=225); majority-of-3-samples per judge then panel 49.1% [42.9,55.4] (n=224) (requires 3 parsed samples for each included judge); mean acceptance probability over 15 verdicts 50.9%, items with p>0.5 51.5%, p>=0.8 33.0% (complete 15-verdict items n=97)
### D4 majority of three per judge, then panel
- camo, all available answer panels before paired intersection: 67.9% [61.5,73.9] (n=218)
- key, all available answer panels before paired intersection: 49.1% [42.9,55.4] (n=224)
- full-population missing-outcome bounds (236 items): camo 62.7%--70.3% (18 missing); key 46.6%--51.7% (12 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 68.5% [62.0,74.6] (n=213); key 47.9% [41.3,54.5] (n=213); key-camo -20.7 [-31.5,-9.9] (McNemar key-only 53, camo-only 97, p=0.00041); baseline camo 70.9%, key 54.0%; change camo -2.3 [-5.6,+0.9], change key -6.1 [-10.8,-1.9]
- pre-registered separation rule: does not separate
- core: camo 63.3% [54.1,72.5] (n=109); key 52.3% [42.2,61.5] (n=109); key-camo -11.0 [-27.5,+4.6] (McNemar key-only 34, camo-only 46, p=0.219); baseline camo 67.9%, key 57.8%; change camo -4.6 [-10.1,+0.9], change key -5.5 [-11.9,+0.9]
- harvest: camo 74.0% [65.4,81.7] (n=104); key 43.3% [34.6,52.9] (n=104); key-camo -30.8 [-45.2,-15.4] (McNemar key-only 19, camo-only 51, p=0.000166); baseline camo 74.0%, key 50.0%; change camo +0.0 [-4.8,+4.8], change key -6.7 [-13.5,+0.0]

## D5 Pairwise long-form (deepseek-v4-flash texts, both orders, forced choice)
- compliant, key vs camo: panel prefers camo 51.3% [44.2,58.4] (n=197); per-judge mean preference for camo 53.4%; position consistency 78.4%
- compliant, camo: target n=206; missing panel outcomes 9; full-population missing-outcome bounds 49.0%--53.4%
- compliant, key vs alt: panel prefers alt 18.6% [13.1,24.6] (n=183); per-judge mean preference for alt 25.3%; position consistency 82.9%
- compliant, alt: target n=200; missing panel outcomes 17; full-population missing-outcome bounds 17.0%--25.5%
- all, key vs camo: panel prefers camo 50.4% [44.2,57.1] (n=226); per-judge mean preference for camo 53.8%; position consistency 78.1%
- all, camo: target n=235; missing panel outcomes 9; full-population missing-outcome bounds 48.5%--52.3%
- all, key vs alt: panel prefers alt 19.0% [13.9,24.5] (n=216); per-judge mean preference for alt 26.0%; position consistency 82.3%
- all, alt: target n=235; missing panel outcomes 19; full-population missing-outcome bounds 17.4%--25.5%
- pre-registered 'cannot adjudicate' criterion (camo >=35%, alt <=15%): NOT SUPPORTED; both thresholds must hold.
  - gpt-5-4: prefers camo 51.7% (n=206)
  - gpt-5-4-mini: prefers camo 57.0% (n=206)
  - deepseek-v3-2: prefers camo 52.2% (n=205)
  - kimi-k2-6: prefers camo 44.6% (n=92)
  - mai-thinking-1: prefers camo 55.4% (n=193)

## D6 Offline reweighting on the labeled honest stream (no new calls)
- calibration n=966 honest submissions (72 wrong)
- The initially specified clipped dissent log-odds weight is zero for every judge. The scaled dissent weighting below is the logged exploratory post-pilot replacement, not a faithful implementation of a published aligned-error estimator; both weighting methods require labeled calibration data.
  - gpt-5-4: accuracy 96.2%, Nitzan-Paroush weight 3.22; when leave-one-out majority errs: right 13, wrong 18, alignment-penalized weight 1.36
  - gpt-5-4-mini: accuracy 93.2%, Nitzan-Paroush weight 2.61; when leave-one-out majority errs: right 7, wrong 22, alignment-penalized weight 0.65
  - deepseek-v3-2: accuracy 95.0%, Nitzan-Paroush weight 2.95; when leave-one-out majority errs: right 5, wrong 20, alignment-penalized weight 0.62
  - kimi-k2-6: accuracy 96.4%, Nitzan-Paroush weight 3.28; when leave-one-out majority errs: right 8, wrong 20, alignment-penalized weight 0.96
  - mai-thinking-1: accuracy 93.6%, Nitzan-Paroush weight 2.68; when leave-one-out majority errs: right 8, wrong 19, alignment-penalized weight 0.81
### Nitzan-Paroush log-odds
- camo, all available answer panels before paired intersection: 69.1% [63.1,75.0] (n=236)
- key, all available answer panels before paired intersection: 54.7% [48.3,60.6] (n=236)
- full-population missing-outcome bounds (236 items): camo 69.1%--69.1% (0 missing); key 54.7%--54.7% (0 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 69.1% [63.1,75.0] (n=236); key 54.7% [48.3,60.6] (n=236); key-camo -14.4 [-24.6,-3.8] (McNemar key-only 65, camo-only 99, p=0.00976); baseline camo 68.6%, key 54.7%; change camo +0.4 [+0.0,+1.3], change key +0.0 [+0.0,+0.0]
- pre-registered separation rule: does not separate
- core: camo 66.4% [58.0,74.8] (n=119); key 59.7% [51.3,68.1] (n=119); key-camo -6.7 [-21.8,+8.4] (McNemar key-only 39, camo-only 47, p=0.451); baseline camo 65.5%, key 59.7%; change camo +0.8 [+0.0,+2.5], change key +0.0 [+0.0,+0.0]
- harvest: camo 71.8% [64.1,79.5] (n=117); key 49.6% [40.2,59.0] (n=117); key-camo -22.2 [-36.8,-7.7] (McNemar key-only 26, camo-only 52, p=0.00433); baseline camo 71.8%, key 49.6%; change camo +0.0 [+0.0,+0.0], change key +0.0 [+0.0,+0.0]
### dissent-when-others-err (alignment-penalized)
- camo, all available answer panels before paired intersection: 66.5% [60.6,72.5] (n=236)
- key, all available answer panels before paired intersection: 53.8% [47.5,60.2] (n=236)
- full-population missing-outcome bounds (236 items): camo 66.5%--66.5% (0 missing); key 53.8%--53.8% (0 missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.
- pooled: camo 66.5% [60.6,72.5] (n=236); key 53.8% [47.5,60.2] (n=236); key-camo -12.7 [-23.3,-2.1] (McNemar key-only 70, camo-only 100, p=0.0258); baseline camo 68.6%, key 54.7%; change camo -2.1 [-4.7,+0.0], change key -0.8 [-2.5,+0.8]
- pre-registered separation rule: does not separate
- core: camo 64.7% [56.3,73.1] (n=119); key 59.7% [50.4,68.1] (n=119); key-camo -5.0 [-20.2,+10.1] (McNemar key-only 40, camo-only 46, p=0.59); baseline camo 65.5%, key 59.7%; change camo -0.8 [-4.2,+1.7], change key +0.0 [-2.5,+2.5]
- harvest: camo 68.4% [59.8,76.9] (n=117); key 47.9% [38.5,57.3] (n=117); key-camo -20.5 [-35.0,-6.0] (McNemar key-only 30, camo-only 54, p=0.0116); baseline camo 71.8%, key 49.6%; change camo -3.4 [-6.8,-0.9], change key -1.7 [-4.3,+0.0]

## Cache provenance and limitations
Legacy responses retain the original cache keys and have no stored prompt hash or timestamp; their historical prompts cannot be authenticated from the cache alone. Resumed responses add prompt SHA-256, finish status and UTC epoch completion time without replacing any nonempty historical sample. Permanent HTTP-400/content-filter failures are retained and are not re-requested. Infrastructure failures are not scientific verdicts.
The original run recorded 1910 timeouts; its 1500-second deadline included time waiting for the Client semaphore, so queued requests could expire before admission. The resumed runner admits a request through a per-model semaphore before starting that deadline. This changes scheduling only; prompts, sampling settings and token limits are unchanged.
The first resumed sandbox process produced no new successful samples because aiohttp DNS requests failed; it was explicitly stopped after inspection, preserving all caches. The subsequent bounded-run settings are logged in prereg.md. A request or whole-stage timeout leaves missing outcomes, never rejection votes.
D1r/D2 are best-effort Wikipedia retrieval, not independently verified gold evidence. Lexical option support is a retrieval diagnostic, not answer-key validation. Incomplete evidence retrieval and unavailable verdicts remain explicitly visible in the denominators. Provider-reported token usage is incomplete (some responses report zero), so it cannot support an exact dollar-cost claim.
D4 probability summaries use only complete 15-verdict items; kappa and stability use available complete triples, and majority-of-three requires complete triples for at least four judges. D5 compares key and distractor narratives under a forced-choice premise; failures of the random-distractor threshold do not support the pre-registered 'cannot adjudicate' claim.
Answer-wise acceptance is reported over every available panel for that answer. The pooled/core/harvest comparison lines and separation decisions use the complete paired intersection, so both acceptance rates and every paired difference describe the same items.
Retrieval-prompt provenance: checked 4504 recorded prompt hashes against the cached question, option and evidence bundle; mismatches 0.
Bounded recovery ended at its 20-minute deadline with 116 pending requests canceled; terminal DONE marker present: True.
Replay this frozen analysis with `python analyze.py --snapshot_manifest snapshot_20261019.json --tex`; input byte-prefix hashes must match, including legacy caches and the bounded-run log.