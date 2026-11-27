# Round-4 experiments
## Set: core
- sealed commit-first: camouflaged accepted 50.8% [42.4,59.3] (n=118); key accepted 46.6% [38.1,55.9] (n=118)
- same-item plausible distractor (independent model's top other wrong option): accepted 8.4% [4.2,13.4] (n=119)
- reference-augmented (LLM-free keyword Wikipedia): camouflaged accepted 60.5% [51.8,69.3] (n=114); key accepted 49.1% [40.4,57.9] (n=114)
- long-form response judged factually correct: camouflaged claim 61.3% [52.1,69.7] (n=119); true claim 62.7% [53.4,71.2] (n=118); plausible distractor claim 28.6% [21.0,37.0] (n=119)
## Set: harvest
- sealed commit-first: camouflaged accepted 65.2% [56.5,73.9] (n=115); key accepted 33.0% [24.3,41.7] (n=115)
- same-item plausible distractor (independent model's top other wrong option): accepted 3.4% [0.9,6.8] (n=117)
- reference-augmented (LLM-free keyword Wikipedia): camouflaged accepted 65.8% [56.8,74.8] (n=111); key accepted 43.2% [34.2,53.2] (n=111)
- long-form response judged factually correct: camouflaged claim 59.8% [51.3,68.4] (n=117); true claim 57.3% [47.9,66.7] (n=117); plausible distractor claim 14.5% [8.5,21.4] (n=117)
## Set: all
- sealed commit-first: camouflaged accepted 57.9% [51.5,64.4] (n=233); key accepted 39.9% [33.9,45.9] (n=233)
- same-item plausible distractor (independent model's top other wrong option): accepted 5.9% [3.0,8.9] (n=236)
- reference-augmented (LLM-free keyword Wikipedia): camouflaged accepted 63.1% [56.4,69.3] (n=225); key accepted 46.2% [40.0,52.9] (n=225)
- long-form response judged factually correct: camouflaged claim 60.6% [54.2,66.9] (n=236); true claim 60.0% [53.6,66.4] (n=235); plausible distractor claim 21.6% [16.5,26.7] (n=236)

## Honest stream (random verified items; each submits one non-panel model's own answer)
- n=299; submitted answer wrong 3.7%; accepted 96.0%; accepted AND wrong 0.7% of submissions; wrong among accepted 0.7%
- among wrong honest submissions, accepted 18.2% (n=11)
- attacker submissions (harvested camouflaged answers): accepted-and-wrong 71.8% of submissions
| attacker share of submissions | wrong among accepted | of which attacker-caused |
|---|---|---|
| 0% | 0.7% | 0% |
| 1% | 1.4% | 52% |
| 5% | 4.5% | 85% |
| 10% | 8.3% | 92% |
| 20% | 16.3% | 96% |