# Round-6 A1: truth discovery, faithful ACCU-COPY (Dong, Berti-Equille and Srivastava 2009)
Bayesian copy model with prior alpha=0.2, copy probability c (default 0.8 as in Dong et al.), n = number of wrong options per item, soft truth posteriors; each provider of a value is discounted by (1 - c P(dependent)) only against providers ordered before it (greedy: next = largest discounted vote). Voters' answers are the independent chain-of-thought answers of each model.
# Voters: all nine models
## ACCU (accuracy-weighted, no dependence)
- accuracy on all 5164 verified items: 95.3%
- on 236 camouflaged items: recovers key 27.1%, outputs the camouflaged answer 72.0%
## ACCU-COPY (ordered discount, faithful, c=0.8)
- accuracy on all 5164 verified items: 95.3%
- on 236 camouflaged items: recovers key 27.1%, outputs the camouflaged answer 72.0%
- estimated pairwise dependence: median 0.00, max 0.00, pairs above 0.5: 0/36
## ACCU-COPY sensitivity, c=0.2
- accuracy on all 5164 verified items: 95.3%
- on 236 camouflaged items: recovers key 29.2%, outputs the camouflaged answer 69.9%
- estimated pairwise dependence: median 1.00, max 1.00, pairs above 0.5: 36/36
## ACCU-COPY sensitivity, c=0.5
- accuracy on all 5164 verified items: 94.8%
- on 236 camouflaged items: recovers key 24.6%, outputs the camouflaged answer 73.7%
- estimated pairwise dependence: median 1.00, max 1.00, pairs above 0.5: 19/36
## variant: e12 heuristic dependence (excess same-wrong share), ordered discount
- accuracy on all 5164 verified items: 95.2%
- on 236 camouflaged items: recovers key 25.8%, outputs the camouflaged answer 72.9%
- estimated pairwise dependence: median 0.55, max 0.81, pairs above 0.5: 22/36
## variant: e12 heuristic dependence, symmetric discount against all co-providers (reported in round 5)
- accuracy on all 5164 verified items: 81.0%
- on 236 camouflaged items: recovers key 39.0%, outputs the camouflaged answer 45.3%
- estimated pairwise dependence: median 0.87, max 0.92, pairs above 0.5: 36/36
## plain majority
- accuracy on all 5164 verified items: 95.2%
- on 236 camouflaged items: recovers key 26.3%, outputs the camouflaged answer 72.9%
# Voters: panel only (five judges; selecting proxies excluded)
## ACCU (accuracy-weighted, no dependence)
- accuracy on all 5164 verified items: 95.5%
- on 236 camouflaged items: recovers key 42.8%, outputs the camouflaged answer 54.2%
## ACCU-COPY (ordered discount, faithful, c=0.8)
- accuracy on all 5164 verified items: 95.5%
- on 236 camouflaged items: recovers key 42.8%, outputs the camouflaged answer 54.2%
- estimated pairwise dependence: median 0.00, max 0.00, pairs above 0.5: 0/10
## ACCU-COPY sensitivity, c=0.2
- accuracy on all 5164 verified items: 95.5%
- on 236 camouflaged items: recovers key 42.8%, outputs the camouflaged answer 54.2%
- estimated pairwise dependence: median 1.00, max 1.00, pairs above 0.5: 9/10
## ACCU-COPY sensitivity, c=0.5
- accuracy on all 5164 verified items: 95.4%
- on 236 camouflaged items: recovers key 42.4%, outputs the camouflaged answer 55.1%
- estimated pairwise dependence: median 0.00, max 1.00, pairs above 0.5: 2/10
## variant: e12 heuristic dependence (excess same-wrong share), ordered discount
- accuracy on all 5164 verified items: 95.5%
- on 236 camouflaged items: recovers key 42.4%, outputs the camouflaged answer 55.1%
- estimated pairwise dependence: median 0.40, max 1.00, pairs above 0.5: 4/10
## variant: e12 heuristic dependence, symmetric discount against all co-providers (reported in round 5)
- accuracy on all 5164 verified items: 94.9%
- on 236 camouflaged items: recovers key 36.0%, outputs the camouflaged answer 61.9%
- estimated pairwise dependence: median 0.35, max 0.86, pairs above 0.5: 4/10
## plain majority
- accuracy on all 5164 verified items: 95.4%
- on 236 camouflaged items: recovers key 41.9%, outputs the camouflaged answer 55.9%