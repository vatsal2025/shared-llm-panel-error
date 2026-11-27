# Audit analysis (label-free risk = vote-margin deficit + 0.5 x position inconsistency; fixed a priori, no fitting)
pairs (ties dropped): 892; inverted: 147; camouflaged pairs: 211; risk exactly 0: 589
AUROC risk->inverted, all pairs: 0.731
AUROC risk->inverted, camouflaged pairs only: 0.446
AUROC risk->inverted, ordinary pairs only: 0.862

## Recall of inverted pairs by audit budget (whole pool), stratified by proxy sharedness s
| budget | random | targeted all | targeted s<=2 | targeted s=3 | targeted s=4 | mixed (half targeted, half random) |
|---|---|---|---|---|---|---|
| 5% | 5% | 12% | 22% | 8% | 10% | 9% |
| 10% | 10% | 25% | 41% | 24% | 20% | 16% |
| 20% | 20% | 47% | 63% | 49% | 39% | 33% |
| 30% | 30% | 63% | 74% | 67% | 55% | 48% |

## Adaptive attacker: submits only s=4 answers on which the panel is unanimous (risk 0)
inverted s=4 pairs with risk 0: 27 of 71; any risk-ranked audit reaches them only after all 303 positive-risk pairs

## Accountability with random audits: probability an attacker is caught after n poisoned submissions accepted
| audit rate | n=5 | n=10 | n=20 | n=50 |
|---|---|---|---|---|
| 1% | 5% | 10% | 18% | 39% |
| 2% | 10% | 18% | 33% | 64% |
| 5% | 23% | 40% | 64% | 92% |
| 10% | 41% | 65% | 88% | 99% |