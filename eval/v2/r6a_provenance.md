# Provenance table draft (round 6)

Paths are under `eval/`. Every `\R*` macro is written by `v2/reproduce_all.py` to `latest/source_v3/numbers.tex`; DPO macros by `v2/fill_dpo.py` to `numbers_dpo.tex`. Environment: `v2/requirements.txt` (Python 3.13.4).

| Macro family | Script(s) that compute it | Data file(s) | Regenerated or parsed by reproduce_all |
|---|---|---|---|
| `NCore`, `NHarvest`, `Pro*` (key check) | `v2/reproduce_all.py` | `camo/data/items.json`, `v2/data/e7_items.json`, `v2/data/key_check.json` | computed |
| `Core*`, `Harv*` (acceptance by k, coverage, both/only) | `camo/run.py`, `v2/e7_harvest.py` (calls); `v2/reproduce_all.py` (stats) | `camo/data/raw.jsonl`, `v2/data/e7_raw.jsonl` | computed |
| `Yield*`, `Floor*`, `CoreChi*`, `CorePool` | `v2/reproduce_all.py` | `p1/data/items.jsonl`, `p1/data/raw/cot__*.jsonl` | computed |
| `Prov*` (fifth provider) | `mt_providers/run_rand.py` | `mt_providers/data/raw.jsonl` | computed |
| `Gpqa*` | `mt_gpqa/gpqa_all.py` | `mt_gpqa/data/items.json`, `mt_gpqa/data/raw.jsonl` | computed |
| `Inv*` (pairwise inversions) | `v2/e2_judge.py` | `v2/data/e2_raw.jsonl`, `v2/data/e2v2_pairs.json` | computed |
| `MTB`, `ALP` | `v2/e5v2_judges.py`, `v2/e5v2_analyze.py` | `v2/data/e5v2_raw.jsonl` -> `v2/e5v2_results.md` | parsed |
| `MTBCtl*`, `ALPCtl*`, `Low*`, `CtlCompliant`, `MTBCtlComp` | `v2/e9_round3.py`, `v2/e9_analyze.py` | `v2/data/e9_raw.jsonl`, `v2/data/e9_items.json` | re-run |
| `Det*` (panel rejection score) | `v2/reproduce_all.py` | core / harvest raw verdicts | computed |
| `Wb*` (white-box) | `v2/e4v2_natural.py` | `v2/data/e4v2_natural.jsonl` | parsed |
| `Ind*` (independent models) | `v2/e1_oracle_disjoint.py`, `mt_oracle/run.py` | `v2/data/e1_raw.jsonl`, `v2/data/e1_disjoint.json`, `mt_oracle/data/raw.jsonl` | computed |
| `Formal*` | `mt_formal/run.py` | `mt_formal/data/raw.jsonl`, `mt_formal/data/pot_exec.json` | computed |
| `SpAuc` | `mt_sp/run.py`, `mt_sp/analyze.py` | `mt_sp/data/results.md` | re-run, parsed |
| `Comp*` | `compose/analyze_ok.py` | compose data | re-run |
| `Math*` | `v2/math_clean/mt_exec_analyze.py`, `v2/math_clean/mt_rlaif_math_analyze.py` | `mt_exec/`, `mt_rlaif_math/` data | re-run |
| `Aud*` | `v2/e2_risk.py`, `v2/e8_audit.py` | `v2/data/e2v2_risk.json` -> `v2/e8v2_audit_results.md` | parsed |
| `Nli*` | `v2/e3v2_retrieve.py`, `v2/e3v2_nli.py` | `v2/data/e3v2_evidence.json`, `v2/data/e3v2_nli.json` -> `v2/e3v2_nli_results.md` | parsed |
| `Cto*`, `Evid*` (prompt variants) | `camo/run.py` (cto, evid arms) | `camo/data/raw_cto.jsonl`, `camo/data/raw_evid.jsonl` | computed |
| `Lpo*` | `v2/reproduce_all.py` | `v2/data/e7_raw.jsonl`, `v2/data/e9_raw.jsonl` | computed |
| `Two*` (proxy-only latent model) | `v2/t2_proxy_only.py` | p1 raw answers, core/harvest verdicts -> `v2/t2_results.md` | re-run |
| `LatentLog` / difficulty-only null | `v2/t1_latent.py subject <seed>` | `v2/t1_results_subject*.md` | re-run |
| `RefCamo`, `RefKey`, `RefN`, `AltAcc`, `AltN` (reference-augmented, same-item distractor) | `v2/e10_round4.py`, `v2/e10_distractor.py`, `v2/e10_analyze.py` | `v2/data/e10_raw.jsonl`, `v2/data/e10_distractors.json` | re-run |
| `Hf*`, `RegA*`, `RegB*` (honest stream, round-5 regimes) | `v2/e11_round5.py` (calls), `v2/e11_analyze.py` | `v2/data/e11_honest.json`, `v2/data/e11_raw.jsonl` | re-run |
| `Sm*` (matched sealed protocol), `Lf*` (long-form A/B/C), `Retest*` | `v2/e11_round5.py`, `v2/e11_analyze.py`; long-form A generations from `v2/e10_round4.py` | `v2/data/e11_raw.jsonl`, `v2/data/e10_raw.jsonl`, `v2/data/e11_retest.json` | re-run |
| `Td*` (round-5 symmetric-discount heuristic) | `v2/e12_truthdisc.py` | p1 raw answers -> `v2/e12_results.md` | re-run |
| `Care*` (gamma=1) | `v2/e13_care.py` (needs cvxpy) | core / harvest verdicts -> `v2/e13_results.md` | parsed |
| `Tdc*`, `Tdcl*`, `Tdho*`, `Tdp*`, `Tdpm*`, `Tdm*` (faithful ACCU-COPY and variants) | `v2/r6a_truthdisc.py` | p1 raw answers -> `v2/r6a_truthdisc_results.{md,json}` | re-run |
| `Pool*`, `HfBaseFull*`, `HfBaseIpw*`, `RegAFull*`, `RegAIpw*`, `RegBw*`, `RegBOldPer`, `RegBTrueAcc`, `Sq*`, `Audit*`, `Sybil*` | `v2/r6a_stream.py` | `v2/data/e11_honest.json`, `v2/data/e11_raw.jsonl`, core / harvest verdicts, `v2/e9_results.md` -> `v2/r6a_stream_results.{md,json}` | re-run |
| `*Diff`, `*DiffCI`, `*Tost`, `*PairN`, `Sm*Pair*`, `Sm*McN`, `Sm*CamoPt`/`KeyPt`, `Len*`, `RetestKappa*`, `RetestKimiMiss`, `EquivMargin` | `v2/r6a_stats.py` | `v2/data/e11_raw.jsonl`, `v2/data/e10_raw.jsonl`, core / harvest verdicts -> `v2/r6a_stats_results.{md,json}` | re-run |
| `CareRank`, `CareShare`, `CareAgree`, `CareEig`, `CareGthree*` | `v2/r6a_care.py` (needs cvxpy) | core / harvest verdicts -> `v2/r6a_care_results.{md,json}` | re-run |
| `Sup*` (superseded protocols, kept for disclosure) | `v2/e9_analyze.py` (`SupCfp*`), `v2/e10_analyze.py` (`SupSeal*`, `SupLong*`, `SupHon*`, `SupMix*`), `v2/reproduce_all.py` (`SupIndep*`) | e9 / e10 raw | re-run |
| DPO (`\D*`, `\P*`, `\X*` in `numbers_dpo.tex`) | `v2/e2v2_train.py`, `v2/e2v2_genlabel.py`, `v2/fill_dpo.py` | `v2/data/e2v2_results/`, `v2/data/e2v2_gen_labels.json` | separate script (`fill_dpo.py`) |
