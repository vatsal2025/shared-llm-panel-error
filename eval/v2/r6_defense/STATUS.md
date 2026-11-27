The defense analysis is frozen on 2026-10-19. The root coordinator's bounded D1r/D2 collector exited with code 0 after its 20-minute deadline; 116 pending requests were canceled, and no further collection is scheduled. The earlier DNS-failing sandbox process (PID 34072) was explicitly stopped after inspection and added no successful samples.

The final snapshot contains 4504 D1r/D2 response records. Every recorded retrieval-prompt hash matches its cached question, option and evidence bundle. D1r provides paired results for 226 items and D2 for 233. Their reductions in camouflaged acceptance are statistically detectable, but neither satisfies the registered separation criterion. D1o does satisfy it. D5 fails its registered control criterion even under the most favorable assignment of its missing item outcomes.

`results.md` contains answer-wise and paired estimates, intervals, item denominators and deterministic missing-outcome bounds. `item_results.csv` contains all 236 item rows. `snapshot_20261019.json` freezes input byte-prefix hashes and runtime versions; `analysis_manifest.json` describes the most recent replay. `latest/source_v3/numbers_defense.tex` contains the generated paper macros, including `DfRecoveryCanceledN`, `DfRecoveryMinutes` and `DfRetrievalPromptVerifiedN`.

From this directory, replay the frozen snapshot with:

```text
python analyze.py --snapshot_manifest snapshot_20261019.json --tex
```

Replay reproduced identical number macros. The item CSV agrees with every acceptance-summary count, mean and paired difference, and every stored input hash validates. The runner's failure circuit and cancellation deadline were also checked without network calls. Modified Python files compile, and the diff has no whitespace errors.

Historical non-retrieval records have no timestamp or prompt digest; their historical prompts cannot be authenticated from those caches alone. Response availability remains incomplete and is reported explicitly. D1r/D2 evidence is best-effort Wikipedia retrieval, not independently verified gold evidence. Provider token counters are incomplete, so no exact dollar-cost claim is supported.
