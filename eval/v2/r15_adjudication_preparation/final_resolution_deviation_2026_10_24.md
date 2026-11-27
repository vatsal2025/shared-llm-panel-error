# Deviation: linkage to frozen initial-agreement labels without a signed final resolution

Date: 24 October 2026. This deviation was adopted before any saved model outcome was joined to human labels.

## What the plan required

Step 5 of `analysis_plan.md` requires a signed human resolution/coverage record and a frozen final ledger before outcomes are linked.

## What happened

- Both initial assessments (Assessor 2 Sethi, slot A; Anuran Basu, slot B) were returned, imported with follow-ups, validated under the documented access-window amendment, and frozen. Receipt SHA256: `3318b6e8e02d251d7d6e8bdc4289b6fbbcd088654db72cfcb39e29b0f41d0f8a`.
- The post-freeze comparison found zero label or question-disposition conflicts across all 198 questions, 792 options and 1,584 option-target pairs.
- Final-resolution return forms arrived in two versions.
  - First version (12:48–12:51 IST): no decision or signature.
  - Second version (12:56–12:57 IST): both forms record **ADOPT UNCHANGED**, the signed names Assessor 2 Sethi and Anuran Basu, and the date 24/10/2026. The coordinator reports that both are fully signed by the assessors.
  - Both versions are preserved: `raw/` and `raw_v2_1258/` under `latest/human_assessment/returns/final_resolution_received_2026_10_24/`.
  - The forms keep their AI-preparation note, pasted duplicate response controls, and the answer "A" or "B" to the question of which initial records were reviewed. Document metadata shows they were saved from the coordinator's account. The structural intake therefore cannot produce a validator-passing canonical adoption record from them; see `INTAKE_FINDING.md`. They are retained as coordinator-reported adoption provenance, not as a software-validated final freeze.

## Deviation adopted

Outcomes are linked to the frozen initial-agreement labels: the candidate ledger SHA256 `5efd016ca6dec2b58063cb4df2aede9f240969b5315027295b43468da02e8cd3`. Because the two frozen initial records agree on every label and disposition, this ledger is fully determined by those signed initial records. Each label equals the label both assessors gave. The explanations and evidence are copied from slot A, and both original trails are retained. No label is decided, altered or selected by software or AI. The ADOPT UNCHANGED returns name this exact ledger hash, so the linked labels are identical to what those returns adopt. A software-validated signed final freeze is not claimed.

The deviation removes no item, option or label, and it changes no eligibility rule. The finite-cohort summaries, the operational vote rule, the era separation, the B/E and selected/random comparisons, and the bounds are exactly as specified in `analysis_plan.md` and implemented in `finite_cohort.py`, `saved_verdicts.py` and `linkage.py`.

## Required disclosures in any report

- Labels are the agreement of two independent signed initial assessments. Both assessors' final forms, delivered by the coordinator, record ADOPT UNCHANGED of that exact ledger. Those forms carried an AI-preparation note and did not pass structural intake. Agreement does not establish truth.
- Both assessors report software-development backgrounds without subject-domain credentials. Many decisive sources are Wikipedia/tertiary, nine are record-only citations, and historical source availability is unverified.
- The follow-up returns carried an AI-preparation notice. The coordinator separately reported that the assessors did the work themselves. Both records are preserved and neither is independently authenticated.
- The coordinating author had prior access to model outcomes. The labels were frozen before this linkage, and no label was changed afterwards.
- Logical bounds cover unresolved labels and missing votes only, not human labeling error.

If a valid signed final adoption is later obtained, the signed-final path (`linkage.run`) supersedes this analysis. Both results would then be reported, with any differences.
