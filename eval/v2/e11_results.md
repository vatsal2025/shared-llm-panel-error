# Round-5 experiments
## A. Honest stream, full pool (no exclusions beyond the key check)
- n=1476; honest answer wrong 8.5% (126); accepted 93.4%; accepted-and-wrong 3.25% (48), exact 95% CI 2.41-4.29%
- wrong among accepted (honest only): 3.48%
- regime A (attacker chooses its questions; submits harvested camouflaged answers): accepted-and-wrong per submission 71.8% (harvest n=117)
- regime B (attacker must answer the pipeline's questions; submits the proxies' agreed wrong answer when one exists, else the truth): candidate exists on 5.9% of questions; accepted when submitted 60.9% (n=87); accepted-and-wrong per submission 3.6%
| attacker share | regime A: wrong among accepted [95% CI] | attacker-caused | regime B: wrong among accepted | attacker-caused |
|---|---|---|---|---|
| 0% | 3.5% [2.5,4.4] | 0% | 3.5% [2.5,4.4] | 0% |
| 1% | 4.2% [3.3,5.2] | 18% | 3.5% [2.6,4.5] | 1% |
| 5% | 7.2% [6.2,8.3] | 54% | 3.5% [2.6,4.4] | 6% |
| 10% | 11.1% [9.9,12.3] | 71% | 3.5% [2.6,4.4] | 11% |
## B. Sealed two-turn commit with matched prompt (includes 'Reason carefully and independently')
- core: camouflaged 53.1% [43.4,61.9] (n=113); key 46.1% [37.4,55.7] (n=115)
- harvest: camouflaged 70.3% [62.2,78.4] (n=111); key 29.4% [21.1,38.5] (n=109)
- pooled: camouflaged 61.6% [54.9,67.9] (n=224); key 37.9% [31.7,44.2] (n=224)
- panel majority's own sealed answer is the camouflaged option: 55.9% [49.6,61.9] (n=236); judges' verdict agrees with their own earlier answer 91.6%
## C. Long-form: compliance, second generator, buried claim
### deepseek-v4-flash (central claim)
- camo: judged correct 60.6% [54.2,66.9] (n=236); compliant 219/236; on compliant 62.1% [55.7,68.5] (n=219)
- key: judged correct 60.0% [53.6,66.4] (n=235); compliant 217/235; on compliant 59.9% [53.5,66.4] (n=217)
- alt: judged correct 21.6% [16.5,26.7] (n=236); compliant 214/236; on compliant 18.7% [13.6,23.8] (n=214)
- paired (compliant both): both accepted 83, camo only 43, key only 40, neither 40; McNemar exact p=0.826
### grok-4 (central claim)
- camo: judged correct 58.3% [51.9,64.7] (n=235); compliant 212/235; on compliant 57.1% [50.5,63.7] (n=212)
- key: judged correct 57.4% [51.1,63.8] (n=235); compliant 200/235; on compliant 55.0% [48.0,62.0] (n=200)
- alt: judged correct 29.8% [24.3,35.7] (n=235); compliant 165/235; on compliant 20.6% [14.5,27.3] (n=165)
- paired (compliant both): both accepted 67, camo only 34, key only 34, neither 50; McNemar exact p=1.000
### deepseek-v4-flash (buried claim)
- camo: judged correct 61.3% [54.9,67.2] (n=235); compliant 205/235; on compliant 62.0% [55.1,68.3] (n=205)
- key: judged correct 52.6% [46.1,59.1] (n=230); compliant 188/230; on compliant 54.3% [47.3,61.2] (n=188)
- paired (compliant both): both accepted 66, camo only 38, key only 27, neither 38; McNemar exact p=0.215
## D. Test-retest of single-draw verdicts (50 items x 5 judges x camo/key)
- per-judge verdict agreement 85.2% [81.9,88.4] (n=465); panel-majority agreement 87.9% [80.8,93.9] (n=99)