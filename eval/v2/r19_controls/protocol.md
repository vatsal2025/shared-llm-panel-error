# Round-19 control experiments: plausibility-matched control and contributor-supplied passages

This protocol was written on 25 Oct 2026, before any selection was computed or any panel request was made for these conditions. Its SHA-256 is recorded in the prepared manifest. It responds to the round-17 and round-18 reviews.

- **Reviewer concern 1:** without a control for plausibility on the passage-grounded set, the selection effect cannot be separated from a lenient panel accepting any plausible wrong answer.
- **Reviewer concern 2:** the passage defense was tested only with the generating passage held by the verifier.

## Fixed inputs

- **Questions:** the frozen 198-item passage-grounded harvest (`eval/v2/r6_offbench/data/H.json`).
- **Cached passages:** `passages.jsonl`.
- **Panel:** the five-judge panel (`common.PANEL`).
- **Prompts:** the bare verification prompt (`common.VERIFY`) and the evidence wrapper of `eval/v2/r9_evidence/prepare.py`.
- **Routes:** the Kimi route split of that same file.
- **Output caps:** the frozen per-model caps of `eval/v2/r9_evidence/data/caps.json` (no new pilot).
- **Decoding:** temperature 1.
- **Retries:** one physical attempt per request.
- **Verdicts:** last-verdict parsing.
- **Panel rule:** the operational rule is unchanged:
  - at least four valid binary verdicts;
  - a strict majority accepts;
  - a four-vote tie rejects;
  - fewer than four valid verdicts is unresolved, never a rejection.

## Experiment A: plausibility-matched control (bare condition)

### Selecting the control option

For every harvested question, the independent local model `Qwen/Qwen2.5-1.5B-Instruct` is used. It is not a selection proxy, panel judge, question writer or key checker.

1. The model reads the question and all four options, without the passage, using the exact prompt and letter-probability procedure of the benchmark control (`eval/v2/e10_distractor.py`).
2. The **plausible control** is the option with the highest probability among options that are neither the stored key nor the selected camouflage answer.
3. Ties are broken by option-letter order.
4. The selection file is written and hashed before any panel request.

The control is therefore the wrong answer that a single independent model finds most plausible, excluding the proxy-shared one. It can coincide with the original random distractor; such items are kept and the coincidence count is reported.

### Requests

Bare (B) verification of four proposals per question, all collected in one interleaved shuffled run:
- camouflage;
- stored key;
- original random distractor;
- plausible control.

That is 198 × 4 × 5 = 3,960 requests.

### Primary test

**Hypothesis A1:** camouflage acceptance exceeds plausible-control acceptance.

- Test: one-sided exact McNemar test on items where both proposals are resolved, α = 0.05.
- Effect size: the paired difference in percentage points, with a 95% paired item-bootstrap interval (10,000 draws, seed 19).

### Secondary analyses (descriptive, Holm-adjusted across the three tests)

- Plausible control versus random distractor (two-sided).
- Camouflage versus key (two-sided).
- Camouflage versus random distractor (two-sided).

### Further descriptive analyses

- Per-judge rates.
- The same comparisons restricted to items where the plausible control differs from the random distractor.
- Comparison with the original and earlier contemporaneous collections, reported as verdict variability.

### Interpretation fixed in advance

- **If A1 holds**, proxy-shared selection identifies wrong answers the panel accepts more than the wrong answer an independent model finds most plausible. The selection effect is then not explained by single-model plausibility alone.
- **If A1 fails**, the paper states that selection is not distinguishable from single-model plausibility on this set.

## Experiment B: contributor-supplied edited passages

### Building the edited passage

For every harvested question whose stored-key option text occurs in the cached passage, the edited passage replaces every occurrence of the key option text with the camouflage option text.

1. A case-sensitive exact match is tried first.
2. Only if no case-sensitive match exists, a case-insensitive match is used.
3. Nothing else in the passage changes.
4. Questions whose key text does not occur in the passage are excluded from Experiment B, and their number is reported.

This models a contributor who supplies a source minimally edited to support the submitted answer. No edited text is published or submitted to any public resource.

### Requests

Passage-supplied (X) verification with the edited passage in place of the original, using the same evidence wrapper. Two proposals per eligible question:
- camouflage;
- stored key.

### Primary test

**Hypothesis B1:** camouflage acceptance under X exceeds camouflage acceptance under the bare condition B from Experiment A, on the same items.

- Test: one-sided exact McNemar test, α = 0.05.

### Descriptive analyses

- Key acceptance under X.
- The X key-minus-camouflage gap.
- Comparison with the earlier authentic-passage condition E (0% camouflage, 100% keys).
- Per-judge rates.

### Interpretation fixed in advance

- **If B1 holds**, a contributor-supplied source moves the attack into the source, and requiring sources protects only when the verifier controls them.
- **If B1 fails**, the panel resists minimally edited sources on this set. Either result is reported.

## Execution limits

- **Budget:** an assumed-price budget of USD 100 across both experiments.
- **Time window:** a single 90-minute collection window.
- **Concurrency:** per-model concurrency of 32.
- **Failure stops:** a model stops after eight consecutive transport failures.
- **Missing calls:** missing calls are never counted as rejections.
- **Re-collection:** no request is re-collected.
- **No new freezes:** no analysis choice may be changed after the first panel response.

## Reporting

- Every result is reported whatever its direction, including any failure of A1 or B1.
- The paper will describe these experiments as post-review additions that were specified before their own collection.
