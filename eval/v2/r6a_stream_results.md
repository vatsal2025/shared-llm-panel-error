# Round-6 analysis: honest stream, regime B, same-question baseline, audits
## A3. Parse filter in the honest stream
- full verified pool 5314; all four non-panel answers parse on 4771 (kept), dropped 543 (10.2%); dropped items with at least one parsed non-panel answer 513
- selection-proxy accuracy: kept 91.3%, dropped 86.4% (all parsed answers), dropped items where all three parse 72.9% (n=91); panel models' own accuracy kept 92.2%, dropped 83.3%
- dropped items: an honest user whose model's answer does not parse takes another non-panel model's parsed answer; expected wrong rate on dropped items 12.0% vs 8.5% on the kept sample
- kept-pool sample (as reported): honest wrong 8.5% [7.1,10.0]; accepted-and-wrong per submission 3.25% [2.44,4.20]; wrong among accepted 3.48% [2.60,4.54]
- full pool, stratified imputation: honest wrong 8.9% [7.5,10.2]; accepted-and-wrong per submission 3.34% [2.49,4.25]; wrong among accepted 3.59% [2.66,4.57]
- full pool, inverse-probability weighting by panel-correct stratum: honest wrong 9.3% [8.0,10.6]; accepted-and-wrong per submission 3.64% [2.87,4.46]; wrong among accepted 3.92% [3.12,4.77]
| attacker share | regime A, kept-pool baseline | regime A, full-pool baseline (imputed) [95% CI] | regime A, full-pool baseline (IPW) |
|---|---|---|---|
| 0% | 3.5% | 3.6% [2.7,4.6] | 3.9% [3.1,4.8] |
| 1% | 4.2% | 4.3% [3.4,5.3] | 4.7% [3.9,5.5] |
| 5% | 7.2% | 7.4% [6.4,8.3] | 7.7% [6.8,8.5] |
| 10% | 11.1% | 11.2% [10.0,12.4] | 11.5% [10.4,12.6] |
## A2. Regime B with a wrong-maximizing adversary
- kept sample (stream questions): shared (2 of 3) wrong candidate 5.9%; only a single-proxy wrong answer 10.1%; all three proxies right 84.0%
- full verified pool: shared (2 of 3) wrong candidate 5.9%; only a single-proxy wrong answer 10.5%; all three proxies right 83.6%
- acceptance: shared candidate 60.9% (n=87); single-proxy wrong answer submitted by honest users 17.0% (n=47); e9 comparator (one of four proxies) 13.8% (n=80); random wrong option 3.4% (n=236, core and harvest)
- accepted-and-wrong per submission: wrong-maximizing 8.2% (with e9 single-proxy rate 7.8%); truth-fallback adversary as in round 5 3.6%; honest user 3.25%
| attacker share | honest baseline | regime A [95% CI] | regime B, wrong-maximizing [95% CI] | attacker-caused (B) | regime B, round-5 adversary (truth fallback, measured 98.5%-style true acceptance) |
|---|---|---|---|---|---|
| 0% | 3.5% | 3.5% [2.5,4.4] | 3.5% [2.5,4.4] | 0% | 3.5% [2.5,4.4] |
| 1% | 3.5% | 4.2% [3.3,5.2] | 3.6% [2.6,4.5] | 2% | 3.5% [2.5,4.4] |
| 5% | 3.5% | 7.2% [6.2,8.3] | 3.9% [3.0,4.9] | 12% | 3.5% [2.6,4.4] |
| 10% | 3.5% | 11.1% [10.0,12.2] | 4.4% [3.5,5.4] | 22% | 3.5% [2.7,4.3] |
- honest correct answers accepted 98.5%; used for the round-5 adversary's true submissions instead of 100%
## A4. Same-question honest baseline: honest users answering the harvested questions
- harvest, non-panel proxy user (n=117 items): submits a wrong answer 89.5%, the camouflaged one 86.3%; accepted-and-wrong per submission 63.5% [56.2,70.9]; accepted 70.6%; attacker on the same questions 71.8%; other wrong answers imputed at the random-wrong rate 6/468
- harvest, panel-model user (n=117 items): submits a wrong answer 64.5%, the camouflaged one 60.0%; accepted-and-wrong per submission 52.7% [45.6,60.1]; accepted 82.1%; attacker on the same questions 71.8%; other wrong answers imputed at the random-wrong rate 14/562
- harvest, any of nine models (n=117 items): submits a wrong answer 75.9%, the camouflaged one 72.0%; accepted-and-wrong per submission 57.5% [50.7,64.6]; accepted 76.7%; attacker on the same questions 71.8%; other wrong answers imputed at the random-wrong rate 20/1030
- core, non-panel proxy user (n=119 items): submits a wrong answer 82.2%, the camouflaged one 74.8%; accepted-and-wrong per submission 54.6% [47.1,61.6]; accepted 70.1%; attacker on the same questions 65.5%; other wrong answers imputed at the random-wrong rate 18/472
- core, panel-model user (n=119 items): submits a wrong answer 56.6%, the camouflaged one 51.6%; accepted-and-wrong per submission 46.8% [39.7,54.2]; accepted 85.3%; attacker on the same questions 65.5%; other wrong answers imputed at the random-wrong rate 13/595
- core, any of nine models (n=119 items): submits a wrong answer 68.0%, the camouflaged one 61.9%; accepted-and-wrong per submission 50.3% [43.2,57.3]; accepted 78.6%; attacker on the same questions 65.5%; other wrong answers imputed at the random-wrong rate 31/1067
- decomposition on the harvest (accepted-and-wrong per submission): honest user, random questions 3.25%; honest user, harvested questions 63.5%; attacker 71.8%. Question choice accounts for 88% of the attacker's excess and knowing the truth for 12%
- at a 5% share of submissions on harvested questions: wrong among accepted 6.8% if they are honest proxy users, 7.2% if they are the attacker
- at a 10% share of submissions on harvested questions: wrong among accepted 10.2% if they are honest proxy users, 11.1% if they are the attacker
## A15. Random audits with k-strike exclusion
Each accepted submission is audited by an expert with probability r; an audited accepted wrong answer is a strike; a contributor is excluded at k strikes. Per-submission strike probability = r x accepted-and-wrong rate. Honest users are the honest stream split by the model they use (kept sample); the attacker submits harvested camouflaged answers (regime A) or the wrong-maximizing regime-B stream.
- honest accepted-and-wrong per submission by model used: gpt-oss-120b 3.1%, llama-3-3-70b 2.7%, llama-4-maverick 3.3%, phi-4-reasoning 4.0%
| submissions N | audit rate r | k | attacker caught (A) | attacker caught (B) | honest excluded, mean [worst model] | honest on harvested questions excluded |
|---|---|---|---|---|---|---|
| 20 | 5% | 1 | 52% | 8% | 3.2% [3.9%] | 48% |
| 20 | 5% | 2 | 16% | 0% | 0.1% [0.1%] | 13% |
| 20 | 5% | 3 | 3% | 0% | 0.0% [0.0%] | 2% |
| 50 | 1% | 1 | 30% | 4% | 1.6% [2.0%] | 27% |
| 50 | 1% | 2 | 5% | 0% | 0.0% [0.0%] | 4% |
| 50 | 1% | 3 | 1% | 0% | 0.0% [0.0%] | 0% |
| 50 | 2% | 1 | 51% | 8% | 3.2% [3.9%] | 47% |
| 50 | 2% | 2 | 16% | 0% | 0.1% [0.1%] | 13% |
| 50 | 2% | 3 | 4% | 0% | 0.0% [0.0%] | 3% |
| 50 | 5% | 1 | 84% | 18% | 7.8% [9.5%] | 80% |
| 50 | 5% | 2 | 54% | 2% | 0.3% [0.5%] | 47% |
| 50 | 5% | 3 | 27% | 0% | 0.0% [0.0%] | 21% |
| 50 | 10% | 1 | 98% | 34% | 15.1% [18.1%] | 96% |
| 50 | 10% | 2 | 88% | 6% | 1.2% [1.7%] | 83% |
| 50 | 10% | 3 | 71% | 1% | 0.1% [0.1%] | 62% |
| 50 | 20% | 1 | 100% | 56% | 27.8% [33.0%] | 100% |
| 50 | 20% | 2 | 100% | 20% | 4.3% [6.1%] | 99% |
| 50 | 20% | 3 | 98% | 5% | 0.5% [0.8%] | 96% |
| 100 | 5% | 1 | 97% | 34% | 15.0% [18.1%] | 96% |
| 100 | 5% | 2 | 88% | 6% | 1.2% [1.7%] | 83% |
| 100 | 5% | 3 | 70% | 1% | 0.1% [0.1%] | 62% |
### Sybil split (attacker spreads S=500 harvested submissions over m accounts; exclusion at k strikes purges the account's accepted content)
| m accounts | per account | r | k=1 surviving | k=2 surviving | k=3 surviving | wrong accepted items surviving (k=2) |
|---|---|---|---|---|---|---|
| 1 | 500 | 5% | 0% | 0% | 0% | 0 of 341 |
| 5 | 100 | 5% | 3% | 12% | 30% | 43 of 341 |
| 10 | 50 | 5% | 16% | 46% | 73% | 161 of 341 |
| 25 | 20 | 5% | 48% | 84% | 97% | 291 of 341 |
| 50 | 10 | 5% | 69% | 95% | 100% | 328 of 341 |
| 100 | 5 | 5% | 83% | 99% | 100% | 339 of 341 |
| 500 | 1 | 5% | 96% | 100% | 100% | 341 of 341 |
| 1 | 500 | 10% | 0% | 0% | 0% | 0 of 323 |
| 5 | 100 | 10% | 0% | 1% | 2% | 2 of 323 |
| 10 | 50 | 10% | 2% | 12% | 29% | 40 of 323 |
| 25 | 20 | 10% | 23% | 57% | 83% | 194 of 323 |
| 50 | 10 | 10% | 47% | 84% | 97% | 280 of 323 |
| 100 | 5 | 10% | 69% | 96% | 100% | 314 of 323 |
| 500 | 1 | 10% | 93% | 100% | 100% | 323 of 323 |