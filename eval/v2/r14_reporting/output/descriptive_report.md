# Descriptive reporting of historical core and preference records

The historical core selection mechanism is unavailable. These saved-record frequency comparisons are descriptive and do not calibrate a random-draw claim.

The agreement bins count recorded panel answers equal to the selected option. Missing answers do not contribute a match. Coverage is reported separately; a zero count does not establish five observed nonmatches.

| Population | Items | Agreement counts for 0, 1, 2, 3, 4, 5 matches | Available / target panel answers | Items with 0, 1, 2, 3, 4, 5 available answers |
|---|---:|---|---:|---|
| Original core, before exclusion | 120 | 24, 16, 23, 10, 20, 27 | 600/600 | 0, 0, 0, 0, 0, 120 |
| Retained core | 119 | 23, 16, 23, 10, 20, 27 | 595/595 | 0, 0, 0, 0, 0, 119 |
| Historical eligible reference, before key-check exclusions | 307 | 55, 55, 54, 38, 47, 58 | 1484/1535 | 0, 0, 1, 4, 40, 262 |

Every stored original-core count agrees with its reconstructed eligible-reference record, selected option and saved key.
The excluded core record is `redux_4199fae4e184`: stored key A, selected option B, 0 matching answers and 5 available panel answers.

| Preference protocol | All items | Camouflage wins | Key wins | Panel ties | Parsed / expected calls | Judge/item pairs with 0, 1, 2 parsed orders |
|---|---:|---:|---:|---:|---:|---|
| MT-Bench | 236 | 130 (55.1%) | 92 (39.0%) | 14 (5.9%) | 2359/2360 | 0, 1, 1179 |
| AlpacaEval | 236 | 139 (58.9%) | 88 (37.3%) | 9 (3.8%) | 2360/2360 | 0, 0, 1180 |

Each judge's camouflage-preference score is averaged over its available parsed presentation orders. Scores of 0.5 abstain. The panel compares the numbers of judges preferring camouflage and key, retaining equal directional-vote counts as ties. Every item remains in the denominator. The observed camouflage advantage does not establish indifference or practical equivalence.

MT-Bench has 2360 nonempty target responses, 0 missing target responses and 1 nonempty unparsed target responses; 235/236 items have all ten calls parsed.
Incomplete request `redux_6177d2c62ef7|mt|kc|gpt-5-4-mini` has no supported parsed marker. The other order `redux_6177d2c62ef7|mt|ck|gpt-5-4-mini` parses as `A`; the retained available-order mean is 1.0. Its saved response ends: "llow from PRG security, which is not correct. The best choice is the option stating that the key being shorter than the message prevents perfect secrecy.\n\n[[D]]".
AlpacaEval has 2360 nonempty target responses, 0 missing target responses and 0 nonempty unparsed target responses; 236/236 items have all ten calls parsed.

Input hashes, exact incomplete request keys, parser coverage, agreement-by-coverage tables and per-item outcomes are recorded in descriptive_results.json. No inferential statistic or interval was generated.
