# Exact-content sensitivity for secondary paired comparisons

These are post-collection, deterministic cluster sandwich sensitivities for the original record-weighted paired differences. Original IDs, exclusions, response parsing, compliance gates, paired cells and point estimates are retained. Student-t reference degrees of freedom equal the number of exact-content groups minus one. Intervals and unadjusted p-values are approximate conditional summaries; they do not establish population representativeness, independent truth, operational equivalence or independence across semantically related contents.

| Comparison | IDs | Exact contents | Difference, pp | 95% interval, pp | Two-sided p | Illustrative TOST p |
|---|---:|---:|---:|---|---|---|
| Central claim, deepseek-v4-flash | 206 | 204 | 1.456 | [-7.284, 10.197] | =0.7429 | =0.0277 |
| Central claim, grok-4 | 185 | 183 | 0.000 | [-8.819, 8.819] | =1.0000 | =0.0132 |
| Buried claim, deepseek-v4-flash | 169 | 168 | 6.509 | [-2.739, 15.757] | =0.1665 | =0.2286 |
| Sealed, core | 113 | 113 | 6.195 | [-10.566, 22.956] | =0.4655 | not applied |
| Sealed, harvest | 109 | 108 | 41.284 | [24.899, 57.669] | <0.0001 | not applied |
| Sealed, pooled | 222 | 220 | 23.423 | [11.488, 35.358] | =0.0001 | not applied |
| Long form minus plain, key | 217 | 215 | 4.608 | [-2.995, 12.211] | =0.2335 | not applied |
| Long form minus plain, camouflage | 219 | 217 | -7.306 | [-14.690, 0.078] | =0.0524 | not applied |
| Long form minus plain, alternative | 214 | 212 | 13.084 | [7.513, 18.655] | <0.0001 | not applied |
| Long form minus sealed, key | 207 | 205 | 22.705 | [14.412, 30.999] | <0.0001 | not applied |
| Long form minus sealed, camouflage | 207 | 205 | -0.483 | [-8.529, 7.563] | =0.9059 | not applied |

The illustrative +/-10 percentage-point TOST margin was chosen after the original outcomes were known. It has no workflow-specific cost justification. TOST is applied only to the three original long-form camouflage-versus-key comparisons; no familywise claim is made. Missing decisions and noncompliant pairs retain their original exclusion roles. All omitted IDs and reasons, paired records and duplicate groups are in the JSON ledger.

The existing retest inventory has 50 IDs and 50 exact contents. No kappa calculation or bootstrap was rerun.

Exact content uses the unchanged question string and options serialized as canonical JSON. Content clustering permits within-content dependence under the stated reference approximation; it does not handle all semantic, source, category, selection or model dependence. Original inferential outputs remain historical and unchanged.

The Student-t reference assumes sufficiently independent/exchangeable exact-content groups. Grouping identical content does not establish that assumption. A zero empirical cluster variance is a degenerate sensitivity of the observed records, not evidence of population equivalence; boundary TOST cases retain their explicit one-sided p-value conventions.

The sensitivity does not address semantic duplicates, common source or category effects, uncertainty in keys, shared model errors, historical selection, API transport, or independent truth.
