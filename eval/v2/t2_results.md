# Proxy-only latent model predicting panel ACCEPTANCE
G fit on proxies only: 4774 verified items, counts of the modal wrong answer among 4 non-panel proxies {0: 3906, 1: 478, 2: 195, 3: 101, 4: 94}
acceptance items: 277 by s {4: 53, 3: 64, 1: 80, 2: 80}
delta calibrated on 30-item labeled probes: median 0.40 (range -0.40..1.10); 20 random probe/test splits
| s | predicted acceptance (k=5), median [min,max] | observed on held-out items, median [min,max] |
|---|---|---|
| 1 | 16.4 [6.2,28.2] | 13.9 [11.6,15.5] |
| 2 | 47.0 [21.0,69.4] | 42.5 [38.7,46.6] |
| 3 | 64.6 [35.6,84.8] | 61.5 [56.9,64.9] |
| 4 | 92.6 [84.3,97.3] | 82.6 [80.9,87.0] |
Mean absolute error of predicted k=5 acceptance over all s and splits (points):
- latent: 8.0
- logistic: 12.2
- stratum: 13.9
- logistic_majority: 9.1
Paired vs logistic fitted on majority outcome: latent better on 12/20 splits; mean MAE gain 1.1 points (sd 5.1)
Per-split error range (latent): -26 to +30 points
Floor (s in {3,4}), predicted vs observed, median over splits:
- k=1: predicted 74.4%, observed 69.7%
- k=3: predicted 77.1%, observed 72.0%
- k=5: predicted 78.6%, observed 72.0%