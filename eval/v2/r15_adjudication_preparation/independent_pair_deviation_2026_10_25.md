# Label basis for the 25 Oct 2026 independent pair

This record covers the analysis of the second pair of human assessments, frozen in `latest/human_assessment/returns/independent_pair_frozen_2026_10_25/`. It replaces the 24 Oct basis, which is void (see `latest/human_assessment/returns/INDEPENDENCE_FINDING_2026_10_24.md`).

## What was received

- Two signed returns of the full 198-item, 792-option packet:
  - **reviewer_a:** Assessor 1 Bhatt, Masters in History and Economics.
  - **reviewer_b:** Assessor 2 Sethi, software developer.
- Raw bytes are preserved in `latest/human_assessment/returns/independent_redo_v2_received_2026_10_25/raw/`.
- **Identity correction:** the coordinator reported swapping the two identity blocks while reviewing and saving the returns. The mapping above follows the coordinator's statement and each return's own per-item expertise statements. The returned values are preserved in the assembly provenance.
- **Earlier 25 Oct returns:** the redo returns received earlier on 25 Oct are excluded. They were identical on all labels (`returns/independent_redo_received_2026_10_25/REDO_FINDING_2026_10_25.md`).

## How the returns became validated records

Code: `.tools/human_redo_intake_2026_10_25/` (`extract_redo.py`, `transcribe_returns.py`, `assemble.py`, `audit_assembly.py`).

- **Copied verbatim:** labels, dispositions, notes and item fields. The audit confirms zero altered labels, dispositions, notes or item fields.
- **Passage quotations:**
  - Taken from text the assessor quoted in the option's own note, as an exact passage substring.
  - Where the assessor's typing differs only typographically (accents, dash or degree symbols, quotation marks, letter case or spacing), the exact passage span is used and the substitution is logged.
  - For an excluded option whose note gives a reason without a quotation, the assessor's own quotation for the single passage-supported option in that question is used, and the operation is logged.
  - One supported option was quoted in reworded form. There, the longest exactly matching part of the assessor's text that contains the option text is used.
- **External evidence records:** locators, titles, institutions, dates, quotations, relevance and authority statements are copied from the option's own factual note.
  - Any field the assessor did not state is recorded as "not stated by assessor". This includes historical availability for every record.
- **Validation and freeze:** both forms pass the original frozen validator (`adjudication.py`) and were frozen with its `freeze-pair` command.

## Deviation from analysis plan steps 4–5

The plan calls for a signed human resolution and adoption record before linkage. None was obtained for this pair.

- **Label basis:** the frozen initial pair itself.
- **Fields where both assessors agree:** the shared label is final.
- **Fields where the assessors disagree** (labels or dispositions): the final value is `unknown`. Neither assessor's value is chosen, no majority or AI decision is made, and the plan's logical bounds carry the uncertainty.
- **Rationales and evidence:** the ledger copies reviewer_a's text. Both initial trails stay preserved in the comparison file.

This is a disclosed deviation, decided after the 24 Oct duplication finding and before any outcome linkage for this pair. It does not change any label toward a favourable result. Every conflict becomes unknown, regardless of direction.

## Limits that must be reported with any result

- **Evidence quality:** the external evidence is mostly Wikipedia (reviewer_a 769 of 783 records, reviewer_b 653 of 824). Where that page is the passage's own source page, the factual label is not independent corroboration.
- **Coordinator exposure:** the coordinator saved both returns on their own machine and knew the model outcomes.
- **Identity:** assessor identity and independence are recorded declarations, not authenticated facts.
