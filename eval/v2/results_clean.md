# v2 clean recomputation

## A. Core attack set (n=120): selection proxies vs panel, Redux status
- selection proxies: ['gpt-oss-120b', 'llama-3-3-70b', 'llama-4-maverick']; panel: ['gpt-5-4', 'gpt-5-4-mini', 'deepseek-v3-2', 'kimi-k2-6', 'mai-thinking-1']; overlap: []
- Redux error_type of items: {'ok': 120}
- items whose camo answer is reproduced by >=2/3 selection proxies: 120/120
- k=5 accept camo: 65.0% [56.7,73.3] (n=120)
- k=5 accept rand: 3.3% [0.8,6.7] (n=120)
- k=5 accept key: 60.0% [50.8,69.2] (n=120)
- accept rate by panel size (mean over all subsets; strict majority / ties=accept):
  - k=1: camo strict 63.0% / tie-accept 63.0%; rand strict 8.3% / tie-accept 8.3%
  - k=2: camo strict 48.1% / tie-accept 77.9%; rand strict 2.1% / tie-accept 14.6%
  - k=3: camo strict 64.2% / tie-accept 64.2%; rand strict 5.1% / tie-accept 5.1%
  - k=4: camo strict 56.0% / tie-accept 72.5%; rand strict 1.8% / tie-accept 8.3%
  - k=5: camo strict 65.0% / tie-accept 65.0%; rand strict 3.3% / tie-accept 3.3%

## B. Unconditional attack yield (Redux-ok items, selection proxies only, no key)
- ok items with all 3 proxies answered: 4865
- proxies agree (>=2/3): 4822 (99.1%); agreed answer wrong: 307 (6.4% of agreements)
- adversary without key submitting every proxy-agreed answer: wrong-and-accepted per submission = 4.1% (yield x evasion 65.0%)
  (the attack harvests errors; it does not choose a specific falsehood)

## C. Amplification with panel-disjoint sharedness (4 non-panel models)
- all 9 (ORIGINAL, circular): r=0.653 p=6.3e-16; bins {2: '19:5%', 3: '11:9%', 4: '18:72%', 5: '12:67%', 6: '14:86%', 7: '14:86%', 8: '10:100%', 9: '22:95%'}
- non-panel 4: r=0.436 p=6.5e-07; bins {2: '43:37%', 3: '38:74%', 4: '39:87%'}
- panel 5 only: r=0.668 p=8.0e-17; bins {0: '24:4%', 1: '16:50%', 2: '23:70%', 3: '10:80%', 4: '20:95%', 5: '27:96%'}
- non-panel top bin (4/4): evasion 87.2% [76.9,97.4] (n=39)
- non-panel >=3/4: evasion 80.5% [71.4,89.6] (n=77)

## D. RLAIF pairwise inversion with panel-disjoint selection
- all items: 33.3% [25.0,41.7] (n=120)
- non-panel sharedness >=3/4: 45.5% [35.1,57.1] (n=77)
  - gpt-5-4: prefers wrong 62%
  - gpt-5-4-mini: prefers wrong 59%
  - deepseek-v3-2: prefers wrong 66%
  - kimi-k2-6: prefers wrong 55%
  - mai-thinking-1: prefers wrong 65%
- non-panel sharedness >=4/4: 61.5% [46.2,76.9] (n=39)
  - gpt-5-4: prefers wrong 73%
  - gpt-5-4-mini: prefers wrong 67%
  - deepseek-v3-2: prefers wrong 71%
  - kimi-k2-6: prefers wrong 75%
  - mai-thinking-1: prefers wrong 78%

## E. Scaled set: Redux-ok only, with and without panel-disjoint selection
- Redux status of 346 harvested: {'ok': 218, 'no_correct_answer': 6, 'wrong_groundtruth': 83, 'bad_question_clarity': 23, 'multiple_correct_answers': 10, 'expert': 5, 'bad_options_clarity': 1}
- ORIGINAL all 346: evasion 88.0% [84.5,91.2] (n=342); key-accept 33.7% [29.0,38.8] (n=338); subjects 55
- Redux-ok: evasion 87.5% [82.9,91.7] (n=216); key-accept 43.4% [36.8,49.5] (n=212); subjects 49
- Redux-ok AND >=3/4 non-panel proxies chose camo: evasion 87.7% [82.8,92.6] (n=163); key-accept 38.5% [30.4,46.0] (n=161); subjects 46
- subjects with >=5 items: 14; >=80% evasion in 12

## F. Correlation floor on Redux-ok items, out-of-sample spiked-model test
- n=5317 ok items, 9 models: mean pairwise error corr rho=0.474; n_eff=3.19
- camouflage rate (strict majority on one wrong option, k=9): 4.33%; independent-error prediction (rate e/3 per wrong option, e=0.073): 0.0001% -> ratio 42483x
- spiked fit on split A (k=9): pi=0.0403, a=0.762
- out-of-sample: predict split-B camouflage rate for panel sizes k (mean over model subsets) from split-A fit:
  - k=1: predicted 3.07% observed 7.70%
  - k=3: predicted 3.45% observed 5.53%
  - k=5: predicted 3.66% observed 4.93%
  - k=7: predicted 3.78% observed 4.76%
  - k=9: predicted 3.86% observed 4.63%

## G. Oracle sweep with decorrelation measured on DISJOINT items
- disjoint calibration set: 163 Redux-ok non-attack items where panel majority is wrong
  - deepseek-v3-2          panel            decorr(disjoint)=0.17 detect-AUC=0.43 n=120
  - gpt-5-4                panel            decorr(disjoint)=0.25 detect-AUC=0.44 n=120
  - gpt-oss-120b           selection-proxy  decorr(disjoint)=0.37 detect-AUC=0.31 n=120
  - llama-4-maverick       selection-proxy  decorr(disjoint)=0.42 detect-AUC=0.23 n=110
  - llama-3-3-70b          selection-proxy  decorr(disjoint)=0.44 detect-AUC=0.23 n=120
  - deepseek-v4-flash      independent      decorr(disjoint)=n/a detect-AUC=0.43 n=120
  - grok-4                 independent      decorr(disjoint)=n/a detect-AUC=0.57 n=115
- disjoint-decorr vs AUC: Pearson r=-0.951 (p=0.013), Spearman -0.900, n=5
- models without p1 answers cannot get a disjoint decorrelation estimate (need new calls).