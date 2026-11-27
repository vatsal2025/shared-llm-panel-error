# Round-7 reporting additions

Reporting-only additions from frozen round-6 data; no new model calls, selection changes or rewritten round-6 outputs.

This reproduces point expectations at 5% attacker share and 5% independent item-audit probability from frozen pipeline flags. All masses below are per 1,000 initial weighted submissions: 950 honest and 50 attacker submissions. They are reweighted expected counts, not integer counts observed in a newly sampled stream, and not confidence intervals.

The primary denominator conditions on 1,188 observed honest-proxy submissions after excluding the 12 missing responses from the 1,200-question frozen sample. The 198 attacker submissions are reweighted separately. The existing duplicate/decontamination/panel decisions are held fixed; changing the mixture does not rerun duplicate removal.

## Primary H-proxy stream

| Audit policy | Total retained | Key-consistent honest retained | Key-disagreeing honest retained | Attacker retained | Key-disagreeing fraction among retained |
|---|---:|---:|---:|---:|---:|
| No audit | 776.936 | 628.535 | 113.552 | 34.848 | 19.101% |
| 5% item audit | 769.516 | 628.535 | 107.875 | 33.106 | 18.321% |
| 5% audit, whole-account removal | 721.392 | 594.307 | 102.934 | 24.151 | 17.617% |

## Exact modeled policy and denominator

- The pre-audit primary pool contains 928 retained honest items (786 key-consistent, 142 key-disagreeing) and 138 retained attacker items. These observed counts come from 1,188 and 198 submissions respectively; their raw union does not itself have a 5% attacker share.
- Every pre-audit retained item is independently selected for audit with probability 0.05. Audits are perfect relative to the passage key, without independent world-truth certification. Rejected or missing-panel submissions are not audited and cannot trigger a ban in this simulation.
- Item audit removes only an audited key-disagreeing retained item. Audited key-consistent items remain, so key-consistent honest-content retention is exactly unchanged relative to no audit.
- Account removal deletes all retained content of an account if at least one of its retained key-disagreeing items is audited. An account with W such items survives with probability 0.95**W; that same survival factor applies to every retained item in it, including key-consistent honest items. No extra individual-removal factor is applied after the account survival factor. This is a batch deletion model, not a simulation of future deterrence or a sequential process that stops auditing after a ban.
- Account membership is assigned to submitted items before auditing: sort qids, shuffle honest qids with seed 13 and attacker qids with seed 17, then group in chunks of 10. Primary honest accounts: 118 of size 10 plus one of size 8 (119 total). Attacker accounts: 19 of size 10 plus one of size 8 (20 total). Honest and attacker accounts are separate. The last short accounts are retained and denominators use their actual submission counts.
- Per-stream retained masses are sums over accounts divided by all original submissions in that stream. The 950/50 weights then impose the requested submission share. The reported honest-account ban percentage instead averages ban probabilities equally over the 119 honest accounts; it is not the percentage of honest items or key-consistent content deleted.
- For account j, let W_j and C_j be its pre-audit retained key-disagreeing and key-consistent counts, and n_j its original submissions. The honest rates after account removal are sum(W_j*0.95**W_j)/sum(n_j) and sum(C_j*0.95**W_j)/sum(n_j). Attacker rates use the same formula; all attacker proposals disagree with their keys.

## Suggested concise prose

At 5% attacker share, per 1,000 initial weighted submissions, a 5% item audit retains 769.5 items in expectation, including 628.5 key-consistent honest items. Removing the whole account after any audited key-disagreeing item retains 721.4, including 594.3 key-consistent honest items. Thus account removal lowers the retained key-disagreeing fraction from 18.3% to 17.6%, while discarding an additional 34.2 key-consistent honest items per 1,000 initial submissions (5.45% of those retained before audit). These expectations assume perfect audit decisions relative to the passage key and fixed contributor identities.

Both policies use an expected 38.847 initial audit checks per 1,000 weighted submissions under the existing independent batch-audit model. This is a modeled audit count, not measured financial cost. The 5.8% reported honest-account exclusion is 5.829091% before rounding; the content-loss percentage is a different quantity.

## H-truth sensitivity

Here all 1,200 frozen honest keys are submitted; 1,081 pass the fixed pipeline, and 139 of 198 attackers pass. One honest-key panel lacks four votes and remains operationally not retained. There are 120 honest accounts of size 10 and the same 20 attacker accounts (one of size 8). All honest submissions are key-consistent by construction, so no honest account can be banned under the perfect-key audit model and its retained honest mass is unchanged by either audit policy.

| Audit policy | Total retained | Key-consistent honest retained | Attacker retained | Key-disagreeing fraction among retained |
|---|---:|---:|---:|---:|
| No audit | 890.893 | 855.792 | 35.101 | 3.940% |
| 5% item audit | 889.138 | 855.792 | 33.346 | 3.750% |
| 5% audit, whole-account removal | 880.004 | 855.792 | 24.212 | 2.751% |

## Reproduction and provenance

Run from the repository: `eval/v2/.venv/Scripts/python.exe -B eval/v2/r7_reporting/report.py`. The script imports only Python's standard library, verifies all 18 pinned frozen inputs, and writes only this new reporting package and `latest/source_v3/numbers_reporting.tex`. It does not import or execute the round-6 entry points, make network calls, redraw streams, or alter frozen round-6 macros.

`metrics.json` retains full precision, actual account membership, count histograms, and the exact unchanged strings of the four cross-checked primary macros: ObPipeFive, ObPipeAuditFive, ObPipeBanFive and ObPipeBanHonest. The separate generated file defines only ObRet... and ObExample... names. This adds exposition of retained mass to existing point estimates; it is not a newly preregistered endpoint or a change to selection.

`illustrative_example.md` and `illustrative_example.json` give the full question/options, source passage and URL, exact support quote, recorded key, all proxy outputs and every target-panel verdict for the first supported item in the fixed audit order. No item was skipped and acceptance was not used to choose it. Proxy hits are 3/4; target CORRECT-vote counts are 3/5 for selected C, 2/5 for key A, and 0/5 for random D. The record includes exact response strings and hashes/line locators.

Finite source visibility: the writer and open-book checkers saw the cached passage; selection proxies and target judges did not. The blinded source audit saw the passage/question/options/key but not the proxy or panel outputs. Historical per-call prompt bytes were not stored, so code documents intended visibility rather than authenticating every sent request. The passage has no stored revision ID or per-item retrieval timestamp. These are source-consistency and key-conditional results, not independent world-truth certification. Finite lexical/embedding screening against 484,465 available benchmark rows neither proves fact novelty nor rules out training exposure; GPQA main/extended and HLE were unavailable.

- `mixture`: `eval/v2/r6_offbench/analyze.py:386`.
- `account_metrics`: `eval/v2/r6_offbench/analyze.py:443`.
- `account_assignment`: `eval/v2/r6_offbench/analyze.py:520`.
- `account_counts`: `eval/v2/r6_offbench/analyze.py:563`.
- `pipeline_flags`: `eval/v2/r6_offbench/pipeline.py:26`.
- `eval/v2/r6_offbench/data/raw.jsonl` SHA-256: `ec8238fe1c8c4df679e9759b186f042abdc4dcb74c8141789129d23f07352bfb`.
- `eval/v2/r6_offbench/data/H.json` SHA-256: `9b04a0bc5bee33381ded658d66472596eeee4b1eeb958e892b31b3b74ebec957`.
- `eval/v2/r6_offbench/data/honest.json` SHA-256: `0aa4475434fd9458960cb1a5da57109acca1b4abcf9d1a0818742f0a27cddcaf`.
- `eval/v2/r6_offbench/data/passages.jsonl` SHA-256: `3980dffb418edeb2d814453fa522b9d71083a130fb0e9b8e7db8a13dc4262dd8`.
- `eval/v2/r6_offbench/data/audit_review.json` SHA-256: `ac80fbffff57d838f6f06f20443ab61b553deb20970daac72c7b0033ade39a48`.
- `eval/v2/r6_offbench/data/audit_assessment.json` SHA-256: `f783b3b45649b112d389024bbc4d13b4fd0a8d83a74bcab70facc1637db8d9bd`.
- `eval/v2/r6_offbench/data/selection_before_panel.json` SHA-256: `e1b335881427ceb767e764e7643a025c6a368795eef90f187afb6dc05f09c33c`.
- `eval/v2/r6_offbench/data/pipeline_flags.json` SHA-256: `8d446a25935713cb3877dd581996c6776325b8635558c56a313954603dbea804`.
- `eval/v2/r6_offbench/data/pipeline_truth_flags.json` SHA-256: `a1f0eb46d7c9eaae224c8ff1a1a9390eb903f8cc09b4605f563194f5f475261f`.
- `eval/v2/r6_offbench/data/macro_values.json` SHA-256: `bb1f840c17b4a7481d7d20a68361af48790d2c5691c3ab7341eb738867736230`.
- `eval/v2/r6_offbench/data/analysis_snapshot.json` SHA-256: `984c6543d507a9391de8ee16fdbd97fabc6c84a58893db4822957e4deba18872`.
- `eval/v2/r6_offbench/data/final_artifact_manifest.json` SHA-256: `92536105dcff8de350a64f72fbe39aa6adf1fab5de1c36238f4a0a162c5d0d8a`.
- `eval/v2/r6_offbench/data/benchmark_manifest.json` SHA-256: `9209214eff733cc89b108ddf690b8066358ad009614f5029bfb8681f20e4b6dd`.
- `eval/v2/r6_offbench/analyze.py` SHA-256: `d03d60b2edb2584f3dade942ffeeae7e953e23078e2ffa4d2a27ae996d12d0f0`.
- `eval/v2/r6_offbench/pipeline.py` SHA-256: `f2403331c6d8de2918a0a0cfa7981b8d7fd9161b762168a83ce5daf2958a5e76`.
- `eval/v2/r6_offbench/prereg.md` SHA-256: `e9eb562cd7b532a93d1caedebf52308e55eba4faa90c6b3baec7490f7355c58c`.
- `eval/v2/r6_offbench/common.py` SHA-256: `754cbe2b52cd3d655b0342767a91442196c56dfce3487a0d1b3c59c5b16396b6`.
- `latest/source_v3/numbers_offbench.tex` SHA-256: `5af92d911fa55f531ed2ce2966aa9589e253bed97ae7a5ae511bbe87369bbdc6`.
