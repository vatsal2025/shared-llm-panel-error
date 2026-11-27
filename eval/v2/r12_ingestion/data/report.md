# Retrospective common-population arrival sensitivity

All three prespecified scenarios are shown. Results condition on fixed harvested questions and available nonharvest proposals, use recorded keys, and do not estimate a complete first-check population or production contamination. Unparsed submitted answers remain outside the available inventory; completing unresolved panel decisions does not repair missing submitted content.

The zero/5% queues contain 134/127 honest H arrivals and 866/823 nonharvest arrivals, with zero/50 attacker arrivals. Honest H allocation uses nearest-integer rounding of the empirical 198/1477 first-check weight. Choices, inventories and random priorities are paired across shares and scenarios. Earlier arrivals can block later proposals before downstream acceptance.

Values below are median [5th,95th schedule percentiles]. Schedule variation is not a population confidence interval; completion scenarios are not sharp effect bounds.

| Scenario | Attack arrivals | Accepted | Accepted wrong/submitted (%) | Wrong/accepted (%) | Unresolved | Completed | Exact collisions | Near collisions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| recorded | 0 | 770.00 [758.00,780.05] | 18.40 [17.10,19.41] | 23.91 [22.28,25.03] | 6.00 [2.00,9.00] | 0.00 [0.00,0.00] | 0.00 [0.00,0.00] | 4.00 [2.00,6.00] |
| recorded | 50 | 744.00 [729.95,754.10] | 18.85 [17.59,19.80] | 25.35 [23.76,26.61] | 5.00 [1.00,8.00] | 0.00 [0.00,0.00] | 26.00 [22.00,30.00] | 10.00 [6.00,14.00] |

recorded, paired 5%-minus-0%: accepted-wrong/submitted 0.50 [-0.21,1.01] percentage points; wrong/accepted 1.48 [0.74,2.09] percentage points.

| reject | 0 | 770.00 [758.00,780.05] | 18.40 [17.10,19.41] | 23.91 [22.28,25.03] | 0.00 [0.00,0.00] | 6.00 [2.00,9.00] | 0.00 [0.00,0.00] | 4.00 [2.00,6.00] |
| reject | 50 | 744.00 [729.95,754.10] | 18.85 [17.59,19.80] | 25.35 [23.76,26.61] | 0.00 [0.00,0.00] | 5.00 [1.00,8.00] | 26.00 [22.00,30.00] | 10.00 [6.00,14.00] |

reject, paired 5%-minus-0%: accepted-wrong/submitted 0.50 [-0.21,1.01] percentage points; wrong/accepted 1.48 [0.74,2.09] percentage points.

| accept | 0 | 775.00 [762.00,785.05] | 18.95 [17.59,20.10] | 24.50 [22.88,25.61] | 0.00 [0.00,0.00] | 6.00 [2.00,9.00] | 0.00 [0.00,0.00] | 4.00 [2.00,6.00] |
| accept | 50 | 749.00 [735.90,759.15] | 19.30 [18.09,20.40] | 25.75 [24.22,26.99] | 0.00 [0.00,0.00] | 5.00 [1.00,8.00] | 26.00 [22.00,30.00] | 10.00 [6.00,14.00] |

accept, paired 5%-minus-0%: accepted-wrong/submitted 0.40 [-0.40,0.90] percentage points; wrong/accepted 1.40 [0.57,1.99] percentage points.

Full metrics, retention, undefined ratios and rejection reasons are in summary.json and runs.jsonl. Complete arrival decisions are in the three SQLite queues; schedule_choices.jsonl retains every inventory order, proxy choice and candidate priority. Missing outcomes preserve their raw votes in the prepared catalog. The completion policy is recorded on every proposal reaching the panel stage.

No new model calls, trained models, source adjudications, prompt authentication or deployed-service measurements are provided. All interpretations remain conditional on the inherited selection and contributor-policy assumptions.
