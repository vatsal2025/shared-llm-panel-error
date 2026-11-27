# Bounded collection record, 2026-10-19

The inherited oracle/evidence collector disappeared without an accessible final exit record. Its cause is unknown. Successful cached responses were preserved, and it was not relaunched in a loop. The oracle cache contains 95 of the 96 scheduled responses.

A single broad evidence-only continuation used the pooled cached references, eight item slots and four requests per model. Gemini 3.8 and 3.5 returned HTTP 429; the same-family Gemma 4 fallback subsequently exhausted its finite retries on HTTP 500 and opened its circuit. The persistent transcript is `data/evidence_resume_root.log`.

The analyst deliberately stopped that broad continuation once every Google candidate was disabled. Its last reported milestone was 70 completed items; that is a log milestone, not a coverage estimate. The process exited with code 1 after interruption and its disappearance was verified before the next call. Up to four active xAI requests could have completed at the provider without a saved response; their unrecorded billing is unknown. No memory-reaper failure is claimed for this deliberate stop.

New xAI-only evidence cannot satisfy the required cross-family check. Three later items already had Google adjudications with stored prompts (`redux_fb9afde7fc82`, `redux_52f2ff00ad64`, `redux_8d831a0edcbd`), so one explicitly bounded continuation finished only those cached cases. It exited normally. These cases were chosen from pre-existing source availability, not panel outcomes. No further broad collector or automatic retry was started.

The final snapshot is the strict offline combination of the preserved caches. Coverage and statuses are determined from validated records, not from completed-loop counts. Insufficient, unverified or conflicting evidence is not promoted to ground truth. The collection is closed for this revision; this does not mean that all keys have been independently validated.
