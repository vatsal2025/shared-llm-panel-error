# P1: answer-key errors vs monoculture metrics (data, 9 models)

| metric | original key | verified-only | corrected key |
|---|---|---|---|
| n | 4680 | 4388 | 4472 |
| mean_phi | 0.5909 | 0.5031 | 0.5135 |
| n_eff | 1.5807 | 1.8048 | 1.7752 |
| mean_same_wrong | 0.8575 | 0.8463 | 0.8523 |
| mean_error_consistency | 0.5826 | 0.4925 | 0.5039 |
| r_acc_phi | 0.6806 | 0.5653 | 0.5908 |
| r_acc_same_wrong | 0.7803 | 0.7044 | 0.7265 |
| r_acc_ec | 0.6261 | 0.5152 | 0.5436 |
| all_wrong | 0.0312 | 0.0141 | 0.0159 |
| excess | 69078043.7856 | 456588911.9955 | 347187442.6682 |
| irt_residual_corr | -0.1178 | -0.1183 | -0.1182 |

Δ mean φ vs original, 95% CI: verified-only [-0.1289718797971082, -0.05010061511449431], corrected [-0.11713465676606698, -0.039905105817958045]
Δ r(accuracy, metric) corrected − original, 95% CI: {'phi': [-0.30720983448486155, 0.11865419380302374], 'same_wrong': [-0.35492644117038435, 0.1876513081167437], 'ec': [-0.2794634434768403, 0.10884843342641712]}
Δ all-wrong rate corrected − original, 95% CI: [-0.02121844563705029, -0.008779318226992645]

Wrong-key items (N=84): mean #models matching ORIGINAL key 1.31/9; matching CORRECTED key 7.02/9

Per-model accuracy (original → corrected): gpt-5-4 92.5→94.5, deepseek-v3-2 91.9→93.8, kimi-k2-6 93.6→95.4, mai-thinking-1 91.9→93.9, llama-3-3-70b 87.0→89.2, gpt-oss-120b 89.9→91.8, llama-4-maverick 91.2→93.2, phi-4-reasoning 88.9→91.0, gpt-5-4-mini 88.9→91.3