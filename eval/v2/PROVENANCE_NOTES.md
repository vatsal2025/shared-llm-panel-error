# Provenance notes

## Protocol date headers in released_filter/ and plausibility_matched/

The protocols of `r37_released_filter` and `r38_plausibility_matched` say "Written on 3 Nov 2026". The correct date is 2 Nov 2026 (IST, UTC+5:30). The protocols are hash-bound in their prepared manifests, so the header is left unchanged. Ordering can be checked from the files themselves:

| Experiment | Prepared manifest written (UTC) | First request (UTC) |
|---|---|---|
| r37_released_filter | 2026-11-02 06:29:26 | 2026-11-02 06:29:33 |
| r38_plausibility_matched | 2026-11-02 06:40:58 | 2026-11-02 06:41:00 |

The manifest records the protocol and analysis-code hashes, and it was written before the first request in both cases. Request start times are the `started` column of each `collection.sqlite3`.

## Collection dates

Model calls for the paper ran between 10 October and 2 November 2026 (IST).

## Interrupted collection in triage_replica/

The host stopped the `r41_triage_replica` collector on 2 Nov 2026 while it was idle-waiting on model responses, after 922 `gpt-4o`, 922 `deepseek-v4-flash` and 537 `grok-4` requests had returned. The same unmodified `collect.py` was restarted the same day. It skips request ids already stored in `collection.sqlite3`, keeps the frozen budget and prompt, and the `started` column of each row shows both sessions. No stored response was changed and no returned answer was requested again; requests that had failed continued their protocol retries (up to six attempts) as new rows.

## Interrupted collection in checklist_replica/

The host stopped the `r45_checklist_replica` collector on 2 Nov 2026 (memory pressure on the host, not a collector error) after 922 `deepseek-v4-flash`, 922 `gpt-4o` and 789 `grok-4` requests had returned, at a cost of $39.77. The same unmodified `collect.py` was restarted the same day. It skips request ids already stored in `collection.sqlite3` and keeps the frozen prompt and the $45 budget; the `started` column of each row shows both sessions. No stored response was changed or requested again. All 2,766 requests were sent and returned. The collector checks the budget before each send, so requests already in flight when it was reached finished at a total of $45.78, $0.78 above the assumed $45. The post hoc `posthoc_position.py` was written after the frozen analysis, when the answer-letter distribution showed `deepseek-v4-flash` repeating the prompt's example letter A.

## Report denominator changes in retrieval_honest/ and verifier_retrieval/

`r28_retrieval_honest/report.py` was changed on 3 Nov 2026 so the four marginal acceptance rates exclude the one question whose panel was unresolved, matching the methods and the paired tests (299 questions). The frozen `analysis.json` is unchanged; only the macro file and `report_receipt.json` were regenerated. Key acceptance under retrieval moved from 65.0% to 65.2%, and shared-answer acceptance without retrieval from 34.3% to 34.4%.

The same change was made on 3 Nov 2026 to `r24_verifier_retrieval/report.py`: its three acceptance rates now exclude the one unresolved panel (197 questions instead of 198). Key acceptance under retrieval moved from 57.1% to 57.4%; the camouflaged and random rates are unchanged at one decimal.
