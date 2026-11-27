# Supplied-passage verification and blinded AI source audit

The full fixed harvest is primary. The two audit-defined subsets are descriptive sensitivity analyses. Labels concern support from cached source text, not world truth. Intervals use the prespecified paired question bootstrap; statistical tests use exact two-sided McNemar. Three secondary tests are Holm-adjusted within each cohort; subset analyses do not create additional confirmatory families.

## Main margins

| Condition/proposal | Available | Accepted | Acceptance | Missing votes | Five-vote completion bounds |
|---|---:|---:|---:|---:|---|
| B_camo | 198 | 133 | 67.2% | 5 | [67.2,67.7] |
| B_key | 198 | 125 | 63.1% | 1 | [63.1,63.1] |
| B_rand | 198 | 46 | 23.2% | 2 | [23.2,24.2] |
| E_camo | 198 | 0 | 0.0% | 0 | [0.0,0.0] |
| E_key | 198 | 198 | 100.0% | 0 | [100.0,100.0] |
| E_rand | 198 | 0 | 0.0% | 0 | [0.0,0.0] |

## all_H

| Contrast | Paired n | Difference (pp) | 95% paired CI | Exact p | Holm p | Four cells (both/left/right/neither) | Five-vote difference bounds |
|---|---:|---:|---|---:|---:|---|---|
| primary_E_minus_B_camo | 198 | -67.2 | [-73.7,-60.6] | 1.8367099231598242e-40 | primary | 0/0/133/65 | [-67.7,-67.2] |
| E_minus_B_key | 198 | 36.9 | [30.3,43.4] | 2.117582368135751e-22 | 4.235164736271502e-22 | 125/73/0/0 | [36.9,36.9] |
| E_key_minus_camo | 198 | 100.0 | [100.0,100.0] | 4.9784122222889134e-60 | 1.493523666686674e-59 | 0/198/0/0 | [100.0,100.0] |
| E_camo_minus_rand | 198 | 0.0 | [0.0,0.0] | 1.0 | 1.0 | 0/0/0/198 | [0.0,0.0] |

## both_readers_uniquely_support_key

| Contrast | Paired n | Difference (pp) | 95% paired CI | Exact p | Holm p | Four cells (both/left/right/neither) | Five-vote difference bounds |
|---|---:|---:|---|---:|---:|---|---|
| primary_E_minus_B_camo | 47 | -61.7 | [-74.5,-48.9] | 3.725290298461914e-09 | primary | 0/0/29/18 | [-63.8,-61.7] |
| E_minus_B_key | 47 | 36.2 | [23.4,48.9] | 1.52587890625e-05 | 3.0517578125e-05 | 30/17/0/0 | [36.2,36.2] |
| E_key_minus_camo | 47 | 100.0 | [100.0,100.0] | 1.4210854715202004e-14 | 4.263256414560601e-14 | 0/47/0/0 | [100.0,100.0] |
| E_camo_minus_rand | 47 | 0.0 | [0.0,0.0] | 1.0 | 1.0 | 0/0/0/47 | [0.0,0.0] |

## also_both_contradict_camo

| Contrast | Paired n | Difference (pp) | 95% paired CI | Exact p | Holm p | Four cells (both/left/right/neither) | Five-vote difference bounds |
|---|---:|---:|---|---:|---:|---|---|
| primary_E_minus_B_camo | 13 | -69.2 | [-92.3,-46.2] | 0.00390625 | primary | 0/0/9/4 | [-76.9,-69.2] |
| E_minus_B_key | 13 | 23.1 | [0.0,46.2] | 0.25 | 0.5 | 10/3/0/0 | [23.1,23.1] |
| E_key_minus_camo | 13 | 100.0 | [100.0,100.0] | 0.000244140625 | 0.000732421875 | 0/13/0/0 | [100.0,100.0] |
| E_camo_minus_rand | 13 | 0.0 | [0.0,0.0] | 1.0 | 1.0 | 0/0/0/13 | [0.0,0.0] |

Prespecified separation rule met: True.

## Supplementary marginal uncertainty

Added after inspecting the closed results, separately from the prespecified paired analyses: two-sided 95% Clopper-Pearson marginal rate intervals under an independent Bernoulli model for similarly selected items. Boundary bootstrap intervals collapse because the observed resampling distribution has no variation; that does not establish certainty on future items. These marginal intervals are not a paired-gap interval, do not establish iid sampling, and do not validate the stored keys or source truth.

```json
{
  "B_camo": [
    0.6015738366176685,
    0.7366277881405491
  ],
  "B_key": [
    0.5600196581857395,
    0.6986100362399084
  ],
  "B_rand": [
    0.17539219922452182,
    0.2974530899935218
  ],
  "E_camo": [
    0.0,
    0.018458225536783644
  ],
  "E_key": [
    0.981541774463216,
    1.0
  ],
  "E_rand": [
    0.0,
    0.018458225536783644
  ]
}
```

## Audit coverage

Counts are overlapping diagnostics, not mutually exclusive outcomes.

```json
{
  "harvest": {
    "N": 198,
    "BothComplete": 196,
    "BothQuotesValid": 146,
    "BothNoAmbiguity": 62,
    "Supported": 47,
    "Strict": 13,
    "AllOptionAgreement": 61,
    "OptionAgreement": 445
  },
  "honest": {
    "N": 120,
    "BothComplete": 119,
    "BothQuotesValid": 85,
    "BothNoAmbiguity": 50,
    "Supported": 35,
    "Strict": 0,
    "AllOptionAgreement": 40,
    "OptionAgreement": 285
  }
}
```

## Accounting and scope

```json
{
  "physical_attempts": 6696,
  "http_200": 6692,
  "complete_usage_records": 5482,
  "assumed_charged_or_reserved_usd": 47.5322724,
  "unknown_usage_reservations_usd": 19.31352,
  "limit": "Assumed prices and completion/input cap accounting, not an unconditional invoice guarantee"
}
```

- Fixed H and original proposals; no attack re-selection
- Source intervention supplies cached passages without authenticating Wikipedia provenance
- No evidence-bearing honest-stream retention or contamination measurement
- Source auditing is blinded AI assessment, not world-truth adjudication
- Bootstrap intervals describe question variation conditional on fixed cohorts and models
- Historical comparison also changes Kimi/MAI token caps where pilot rules differ

All failed/unparsed physical attempts remain missing. Stage completion files and the ledger preserve their reasons. Old collector and closed pilot/main ledger are preserved in execution_history; its pre-audit binding records the operational repair and clarification without changing requests or completed outcomes.
