# Additive-arrival replay sensitivity (post hoc)

Written on 1 Nov 2026, before any run of this sensitivity. This is post hoc: it was prompted by reviewers. It reuses the frozen common-population replay (`eval/v2/r12_ingestion`), including its prepared inputs, engine, recorded panel outcomes and seeds 475 to 574. No model is queried.

## Motivation

In the frozen replay, 1,000 arrivals are fixed. Each attacker arrival therefore replaces an honest arrival, and honest and attacker submissions share the 198 harvested questions. The small change at a 5% attacker share (median 1.48 points of wrong among accepted) mixes three causes:

1. **Displacement:** each attacker displaces an honest arrival that itself carries some wrong content.
2. **Collision:** an attacker answer is blocked as a duplicate of an honest submission of the same question and answer, or the attacker blocks the honest one.
3. **Panel behaviour on the attacker answers.**

This sensitivity separates them.

## Arms

All arms use the `recorded` outcome scenario, the r12 engine unchanged, and the r12 seed plan (orders, proxy choices and priorities) for each seed.

- **F (fixed budget):** the r12 design, 1,000 arrivals with 0 or 50 attackers. Re-executed to confirm byte-identical decisions with the frozen r12 runs.
- **A (additive):** 1,000 honest arrivals (134 harvested, 866 non-harvest, the r12 zero-attacker allocation), plus 0 or 50 attackers, for 1,000 or 1,050 arrivals.
- **N (additive, no honest harvest):** 1,000 honest non-harvest arrivals, plus 0 or 50 attackers. Here honest users never meet the attacker's questions.

Attackers are the first 50 of the seed's attack order, as in r12.

## Quantities

For each arm and seed, compare 50 attackers against 0:

- change in accepted key disagreements, as a count;
- change in key disagreements among accepted, in points;
- attacker submissions accepted;
- exact- and near-duplicate rejections by role;
- honest accepted key disagreements.

**Marginal wrong per attacker submission:** the change in accepted key disagreements divided by 50.

We report medians and 5th and 95th schedule percentiles. These describe this finite inventory and are not population intervals.

## Interpretation rule, fixed in advance

- **A minus F** measures displacement under the fixed budget.
- **N minus A** measures how much honest users meeting the same questions absorb the attack.
- If N's marginal wrong per attacker submission is close to the attacker acceptance rate, the panel is the only barrier, and the small r12 change comes from displacement and honest overlap.
